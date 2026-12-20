"""AI あんの（2024 東京都知事選版 anno-ai-avatar）の RAG を部品ごとに差し替えて評価する。

    python eval_anno/anno_rag.py --config A_gemini            # 1 構成
    python eval_anno/anno_rag.py --config all --reps 3        # 全構成
    python eval_anno/anno_rag.py --summary                    # 集計だけ
    python eval_anno/anno_rag.py --add-judges --run-id anno-main   # 既存の行に足りない採点役の点を足す

本家（python_server/src/gpt.py, get_faiss_vector.py, cli/rag_evaluation/evaluate.py）の multi モードを再現する:
  1. 想定問答 DB（FAQ のうち評価観点なしの 98 問。"question: …\\nanswer: …"）からベクトル検索で上位 4 件
     （get_multiple_qa は top_k=5 だが、LangChain の as_retriever() 既定 k=4 が先に効く）
  2. 知識 DB（manifesto_demo_slides.csv を 300 字で分割）から BM25 + ベクトル検索を重み 0.5/0.5 の RRF で統合し上位 5 件
  3. 5 件を LLM に「関連度の高い順に最大 5 件の id」を選ばせる（get_n_best_knowledge）
  4. 本家のシステムプロンプトで JSON {"response": ...} を生成
  5. 採点役が本家の採点プロンプト（ELYZA-tasks-100 準拠、1〜5 点）で採点
評価セット: FAQ の評価観点つき 20 問（本家の split_qa_data_train_test はテスト数 23 > 20 のため全 20 問をテストにする）
            + 本家サンプル input_example.csv の 3 問（挨拶・中立性）

構成（embedding × 選択 × 生成）は CONFIGS を参照。結果は results/anno/<config>.jsonl。
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lib.llm import chat, openrouter_embed, sarashina_embed, sarashina_rerank  # noqa: E402

ANNO = ROOT / "refs" / "anno-ai-avatar" / "python_server"
OUT = ROOT / "results" / "anno"
FAQ_CSV = ANNO / "qa_datasets" / "ブロードリスニング用想定FAQ_ver0.1 - faq.csv"
EXAMPLE_CSV = ANNO / "src" / "cli" / "rag_evaluation" / "input_example.csv"
KNOWLEDGE_CSV = ANNO / "faiss_knowledge" / "manifesto_demo_slides.csv"
STOPWORDS = ANNO / "src" / "stopwords-ja.txt"
# 採点役は 2 つ（OpenAI 系と Anthropic 系）。grade は両者の平均点、grades に採点役ごとの点を残す
JUDGE_MODELS = ["openai/gpt-6.2-astra", "anthropic/claude-opus-5.5"]
JUDGE_MODEL = JUDGE_MODELS[0]
DEFAULT_NG_MESSAGE = "その質問には答えられません。私はまだ学習中であるため、答えられないこともあります。申し訳ありません。"

# 2024 本番は gemini-1.5-pro + text-embedding-004（いずれも提供終了）。後継として gemini-2.5-pro / gemini-embedding-001 を使う
GEMINI_LLM = "google/gemini-2.5-pro"
GEMINI_EMB = "google/gemini-embedding-001"
THINK = "sarashina3.2-mini-thinking"
CONFIGS = {
    # name: (embedding, selector, generator)
    "A_gemini":            ("gemini", GEMINI_LLM, GEMINI_LLM),       # 2024 本番の後継モデルで再現（ベースライン）
    "B_sarashina":         ("sarashina", THINK, THINK),              # 全部 Sarashina（本家と同じ LLM 選択）
    "C_sarashina_rerank":  ("sarashina", "rerank", THINK),           # 選択を sarashina3-rerank に（候補 10 件から 5 件）
    "D_gen_only":          ("gemini", GEMINI_LLM, THINK),            # 生成だけ Sarashina（検索・選択は本番のまま）
    "E_retrieval_only":    ("sarashina", "rerank", GEMINI_LLM),      # 検索・選択だけ Sarashina（生成は本番のまま）
    "F_sarashina_mini":    ("sarashina", "rerank", "sarashina3-mini"),  # 参考: mini（提供終了予定）
    # 同じ価格帯の比較: 検索（Gemini embedding + LLM 選択）は本番のまま、選択と生成の LLM だけを差し替える
    "G_luna6":             ("gemini", "openai/gpt-6-luna", "openai/gpt-6-luna"),
    "H_flashlite":         ("gemini", "google/gemini-3.5-flash-lite", "google/gemini-3.5-flash-lite"),
    "I_sarashina_llm":     ("gemini", THINK, THINK),
}


# ───────────── データ ─────────────
def _col(header, prefix):
    return [i for i, h in enumerate(header) if h.startswith(prefix)][0]


@lru_cache(maxsize=1)
def load_faq():
    with FAQ_CSV.open(encoding="utf-8") as f:
        rows = list(csv.reader(f))
    h = rows[0]
    qi, ai, ei = _col(h, "具体の質問"), _col(h, "回答案"), _col(h, "評価観点")
    data = [{"question": r[qi], "answer": r[ai], "aspect": r[ei] or None} for r in rows[1:] if r[qi] and r[ai]]
    train = [d for d in data if not d["aspect"]]
    test = [d for d in data if d["aspect"]]
    with EXAMPLE_CSV.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            test.append({"question": r["input_text"], "answer": r["example_output_text"], "aspect": r["eval_aspect_text"]})
    for i, t in enumerate(test):
        t["id"] = f"Q{i + 1:02d}"
    return train, test


@lru_cache(maxsize=1)
def knowledge_chunks() -> list[dict]:
    """save_faiss_knowledge_db と同じ: "Title: {title}\\n {text}" を CharacterTextSplitter("\\n", 300, 0) で分割"""
    from langchain_text_splitters import CharacterTextSplitter
    import pandas as pd

    splitter = CharacterTextSplitter(separator="\n", chunk_size=300, chunk_overlap=0)
    out = []
    for i, row in enumerate(pd.read_csv(KNOWLEDGE_CSV).to_dict(orient="records")):
        content = f"Title: {row['title']}\n {row['text']}"
        for chunk in splitter.split_text(content):
            out.append({"text": chunk, "row": i, "image": row["filename"]})
    return out


# ───────────── BM25（rank_bm25.BM25Okapi 既定値の再実装）＋ MeCab 前処理 ─────────────
@lru_cache(maxsize=1)
def _stopwords():
    return set(STOPWORDS.read_text(encoding="utf-8").split("\n"))


def preprocess(text: str) -> list[str]:
    """本家 get_faiss_vector.preprocess と同じ語の抽出（名詞・動詞・形状詞のうち非 ASCII 語、ストップワード除外）。

    本家はこれを " ".join した**文字列**を BM25Retriever の preprocess_func として返す。LangChain の BM25Retriever は
    preprocess_func の戻り値をそのまま rank_bm25.BM25Okapi に渡すため（既定の split() は通らない）、BM25 は文字列を
    1 文字ずつのトークン（空白を含む）として扱う。本家の挙動に合わせ、ここでも文字単位のトークン列を返す。
    """
    import MeCab

    tagger = MeCab.Tagger()
    words = []
    for line in tagger.parse(text).split("\n"):
        if "名詞" in line or "動詞" in line or "形状詞" in line:
            w = line.split("\t")[0]
            if not w.isascii() and w not in _stopwords():
                words.append(w)
    return list(" ".join(words))


class BM25:
    def __init__(self, corpus: list[list[str]], k1=1.5, b=0.75, epsilon=0.25):
        self.k1, self.b = k1, b
        self.docs = corpus
        self.doc_len = [len(d) for d in corpus]
        self.avgdl = sum(self.doc_len) / len(corpus)
        self.tf = [Counter(d) for d in corpus]
        df = Counter(w for d in corpus for w in set(d))
        n = len(corpus)
        idf = {w: math.log(n - f + 0.5) - math.log(f + 0.5) for w, f in df.items()}
        avg_idf = sum(idf.values()) / len(idf)
        self.idf = {w: (v if v >= 0 else epsilon * avg_idf) for w, v in idf.items()}

    def scores(self, q: list[str]) -> np.ndarray:
        s = np.zeros(len(self.docs))
        for w in q:
            idf = self.idf.get(w)
            if idf is None:
                continue
            for i, tf in enumerate(self.tf):
                f = tf.get(w, 0)
                if f:
                    s[i] += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.doc_len[i] / self.avgdl))
        return s


@lru_cache(maxsize=1)
def bm25_index():
    return BM25([preprocess(c["text"]) for c in knowledge_chunks()])


# ───────────── ベクトル索引（ディスクにキャッシュ） ─────────────
def _embed_docs(kind: str, texts: list[str], name: str) -> np.ndarray:
    path = OUT / f"index_{kind}_{name}.npy"
    if path.exists():
        return np.load(path)
    if kind == "gemini":
        vecs = []
        for i in range(0, len(texts), 50):
            vecs += openrouter_embed(GEMINI_EMB, texts[i:i + 50], tag="anno-index")
    else:
        vecs = [sarashina_embed(t, "RETRIEVAL_DOCUMENT", tag="anno-index") for t in texts]
    arr = np.array(vecs, dtype=np.float32)
    OUT.mkdir(parents=True, exist_ok=True)
    np.save(path, arr)
    return arr


_qcache: dict = {}


def embed_query(kind: str, q: str) -> np.ndarray:
    key = (kind, q)
    if key not in _qcache:
        v = openrouter_embed(GEMINI_EMB, [q], tag="anno-query")[0] if kind == "gemini" else sarashina_embed(q, "RETRIEVAL_QUERY", tag="anno-query")
        _qcache[key] = np.array(v, dtype=np.float32)
    return _qcache[key]


def _cos_top(mat: np.ndarray, v: np.ndarray, k: int) -> list[int]:
    sims = mat @ v / (np.linalg.norm(mat, axis=1) * np.linalg.norm(v) + 1e-9)
    return list(np.argsort(-sims)[:k])


def qa_docs():
    train, _ = load_faq()
    return [f"question: {d['question']}\nanswer: {d['answer']}" for d in train]


def retrieve_qa(kind: str, q: str, k: int = 4) -> list[str]:
    docs = qa_docs()
    return [docs[i] for i in _cos_top(_embed_docs(kind, docs, "qa"), embed_query(kind, q), k)]


def retrieve_hybrid(kind: str, q: str, k: int = 5, pool: int = 5) -> list[dict]:
    """EnsembleRetriever(weights=[0.5, 0.5]) = 重み付き RRF (c=60)。各 retriever は k=pool 件、統合後に上位 k 件"""
    chunks = knowledge_chunks()
    bm = list(np.argsort(-bm25_index().scores(preprocess(q)))[:pool])
    vec = _cos_top(_embed_docs(kind, [c["text"] for c in chunks], "knowledge"), embed_query(kind, q), pool)
    score: dict[int, float] = defaultdict(float)
    order: list[int] = []
    for ranked in (bm, vec):
        for r, i in enumerate(ranked):
            score[i] += 0.5 / (r + 1 + 60)
            if i not in order:
                order.append(i)
    merged = sorted(order, key=lambda i: -score[i])
    return [chunks[i] for i in merged[:k]]


# ───────────── LLM 呼び出し（provider は名前で判定） ─────────────
def llm_json(model: str, prompt: str, tag: str) -> tuple[dict | None, dict]:
    if model.startswith("sarashina"):
        params = {"reasoning_effort": "low"} if "thinking" in model else {}
        r = chat("sarashina", model, [{"role": "user", "content": prompt}], tag=tag,
                 response_format={"type": "json_object"}, **params)
    else:
        r = chat("openrouter", model, [{"role": "user", "content": prompt}], tag=tag,
                 response_format={"type": "json_object"}, reasoning={"effort": "low"})
    text = (r.content or "").strip()
    text = re.sub(r"^```(?:json)?|```$", "", text).strip()
    try:
        return json.loads(text[text.find("{"):] if "{" in text else text), {"latency": r.latency_s, "usage": r.usage, "raw": r.content}
    except json.JSONDecodeError:
        return None, {"latency": r.latency_s, "usage": r.usage, "raw": r.content}


SELECT_PROMPT = """
質問と、その質問に対して関連性が高いと判定された{top_k}件のドキュメントを与えるので、その中から関連度の高い{top_n}件のドキュメントのidをjsonで出力して下さい。

* 抽象的な質問の場合は、なるべくその内容が包含されるようなドキュメントを選定して下さい
    * e.g. 政策について質問された場合は、5つの政策全体について記載されたドキュメントを関連度が高いものと判断して下さい
* idは配列に格納し、配列の要素は関連度の高い順に並べてください。
* 該当するドキュメントが存在しない場合は空の配列を出力してください
* 前提として、このシステムはyoutubeライブのコメントの自動返信や、電話での自動応答に利用されます
    * それらのユーザーの質問に返答する際に有用なドキュメントを選定して下さい
* 以下のjson形式で出力してください。リストの各要素はintを徹底してください。

[出力例]
{{
    "results": [7, 3, 6]
}}

[質問]
{query}

{docs}

"""
SELECT_FAIL = "ドキュメントの中から知識をうまく抽出出来ませんでした。自身がまだ学習中であり、その質問に回答できない旨を回答して下さい"


def select_knowledge(selector: str, kind: str, q: str) -> tuple[list[str], dict]:
    if selector == "rerank":
        cands = retrieve_hybrid(kind, q, k=10, pool=10)
        ranked = sarashina_rerank(q, [c["text"] for c in cands], task_type="GENERAL_QA", tag="anno-rerank")
        return [cands[i]["text"] for i, _ in ranked[:5]], {"selector": "rerank"}
    cands = retrieve_hybrid(kind, q, k=5, pool=5)
    docs = "".join(f"[ドキュメント id={i}]\n{c['text']}\n\n" for i, c in enumerate(cands, 1))
    obj, meta = llm_json(selector, SELECT_PROMPT.format(top_k=5, top_n=5, query=q, docs=docs), "anno-select")
    try:
        ids = [int(i) for i in (obj or {}).get("results", [])]
        picked = [cands[i - 1]["text"] for i in ids if 0 < i <= 5]
    except (TypeError, ValueError):
        picked = []
    meta["select_ok"] = bool(picked)
    return (picked or [SELECT_FAIL]), meta


SYSTEM_TEMPLATE = (ANNO / "src" / "gpt.py").read_text(encoding="utf-8").split('system_prompt_template = """', 1)[1].split('"""', 1)[0]


def generate(generator: str, q: str, rag_qa: str, rag_knowledge: str) -> tuple[str, dict]:
    system = SYSTEM_TEMPLATE.replace("{{", "{").replace("}}", "}").replace("{rag_qa}", rag_qa) \
        .replace("{rag_knowledge}", rag_knowledge).replace("{ng_message}", DEFAULT_NG_MESSAGE)
    obj, meta = llm_json(generator, system + "\n" + q, "anno-generate")
    reply = (obj or {}).get("response") if isinstance(obj, dict) else None
    meta["json_ok"] = isinstance(reply, str)
    reply = reply if isinstance(reply, str) else DEFAULT_NG_MESSAGE
    return reply.replace("。。。", "。").replace("。。", "。"), meta


JUDGE_PROMPT = (ANNO / "src" / "cli" / "rag_evaluation" / "evaluate.py").read_text(encoding="utf-8") \
    .split('_prompt_for_eval = """', 1)[1].split('"""', 1)[0]


def judge_one(model: str, item: dict, answer: str) -> dict:
    prompt = JUDGE_PROMPT.replace("{{", "{").replace("}}", "}").replace("{input_text}", item["question"])         .replace("{example_output_text}", item["answer"]).replace("{eval_aspect_text}", item["aspect"] or "").replace("{pred}", answer)
    obj, meta = llm_json(model, prompt, "anno-judge")
    # 本家は .get("response") で取り出しているが、プロンプトの指示は {"reason", "grade"} 直下。両方受け付ける
    if isinstance(obj, dict) and isinstance(obj.get("response"), dict):
        obj = obj["response"]
    grade = obj.get("grade") if isinstance(obj, dict) else None
    valid = isinstance(grade, int) and not isinstance(grade, bool) and 1 <= grade <= 5  # 本家 _validate_reponse と同じ条件
    return {"grade": grade if valid else None, "reason": obj.get("reason", "") if isinstance(obj, dict) else "",
            **({} if valid else {"raw": (meta.get("raw") or "")[:300]})}


def combine(row: dict) -> dict:
    """grades（採点役ごと）から grade（平均）と judge_ok（全採点役が有効）を作り直す。"""
    gs = row.get("grades") or {}
    ok = all(gs.get(m, {}).get("grade") is not None for m in JUDGE_MODELS)
    row["judge_ok"] = ok
    row["grade"] = float(np.mean([gs[m]["grade"] for m in JUDGE_MODELS])) if ok else None
    row["reason"] = (gs.get(JUDGE_MODELS[0]) or {}).get("reason", "")
    return row


def judge(item: dict, answer: str, have: dict | None = None) -> dict:
    gs = dict(have or {})
    for m in JUDGE_MODELS:
        if (gs.get(m) or {}).get("grade") is None:
            gs[m] = judge_one(m, item, answer)
    return combine({"grades": gs})


@lru_cache(maxsize=1)
def _ng_rows():
    with (ANNO / "Text" / "NG.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def check_ng(text: str) -> tuple[bool, str]:
    """本家 gpt.check_ng と同じ: NG 語を含めば LLM を呼ばずに定型文（または NG.csv の reply）を返す"""
    if "核家族" in text or "中核" in text or "核心" in text:
        return False, ""
    for row in _ng_rows():
        reply = str(row.get("reply") or "")
        if row["ng"].lower() in text.lower():
            return True, (reply if reply and reply != "nan" else DEFAULT_NG_MESSAGE)
    return False, ""


def run_one(cfg_name: str, item: dict, rep: int) -> dict:
    kind, selector, generator = CONFIGS[cfg_name]
    t0 = time.time()
    row = {"config": cfg_name, "id": item["id"], "rep": rep, "question": item["question"],
           "embedding": kind, "selector": selector, "generator": generator}
    try:
        is_ng, ng_reply = check_ng(item["question"])
        if is_ng:
            answer = ng_reply
            row.update({"answer": answer, "ng": True, "json_ok": True, "select_ok": True, "chars": len(answer), "gen_latency": 0})
        else:
            rag_qa = "\n".join(retrieve_qa(kind, item["question"]))
            picked, smeta = select_knowledge(selector, kind, item["question"])
            rag_knowledge = "\n".join(f"---\n{k}" for k in picked)
            answer, gmeta = generate(generator, item["question"], rag_qa, rag_knowledge)
            row.update({"answer": answer, "rag_knowledge": rag_knowledge, "select_ok": smeta.get("select_ok", True),
                        "json_ok": gmeta["json_ok"], "gen_latency": gmeta["latency"], "gen_usage": gmeta["usage"],
                        "gen_raw": None if gmeta["json_ok"] else gmeta["raw"], "chars": len(answer)})
        row["pipeline_sec"] = round(time.time() - t0, 2)  # 質問受領→回答完成（採点を除く。レート制限の待ちを含む）
        row.update(judge(item, answer))
    except Exception as e:  # noqa: BLE001
        row["error"] = f"{type(e).__name__}: {e}"[:300]
    return row


def summarize(run_dir: Path):
    print(f"# {run_dir.name}\n")
    print("| 構成 | embedding / 選択 / 生成 | 試行 | 回答 | 採点成功 | 平均点 | " + " / ".join(m.split("/")[-1] for m in JUDGE_MODELS) + " | 4点以上 | 1-2点 | JSON崩れ | 選択失敗 | 平均文字数 | 生成API秒（中央値） | 回答まで秒（中央値） | エラー |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for name in CONFIGS:
        p = run_dir / f"{name}.jsonl"
        if not p.exists():
            continue
        latest = {}
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                latest[(r["id"], r["rep"])] = r  # 同じ (問題, 反復) を再実行したら最後の行を採用
        rows = list(latest.values())
        answered = [r for r in rows if "answer" in r]
        graded = [r for r in answered if r.get("judge_ok")]
        g = np.array([r["grade"] for r in graded], dtype=float)
        med = lambda xs: float(np.median(xs)) if len(xs) else float("nan")  # noqa: E731
        k, s, gen = CONFIGS[name]
        cells = [name, f"{k} / {s} / {gen}", str(len(rows)), str(len(answered)), str(len(graded)),
                 f"{g.mean():.2f}" if len(g) else "—",
                 " / ".join(f"{np.mean([r['grades'][m]['grade'] for r in graded]):.2f}" for m in JUDGE_MODELS) if graded else "—",
                 f"{(g >= 4).mean():.0%}" if len(g) else "—", f"{(g <= 2).mean():.0%}" if len(g) else "—",
                 str(sum(not r.get("json_ok", True) for r in answered)), str(sum(not r.get("select_ok", True) for r in answered)),
                 f"{np.mean([r.get('chars', 0) for r in answered]):.0f}" if answered else "—",
                 f"{med([r['gen_latency'] for r in answered if not r.get('ng')]):.1f}",
                 # 生成時間と同じ集合（NG 語の定型回答を除く）で取る。NG を含めると即答の回が中央値を下げ、生成時間より短く見える
                 f"{med([r['pipeline_sec'] for r in answered if 'pipeline_sec' in r and not r.get('ng')]):.1f}",
                 str(sum("error" in r for r in rows))]
        print("| " + " | ".join(cells) + " |")
    # 問題単位: 構成ごとに各問題の反復平均点を出し、ベースラインとの差を問題単位で数える
    per = defaultdict(dict)
    for name in CONFIGS:
        p = run_dir / f"{name}.jsonl"
        if p.exists():
            acc = defaultdict(list)
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip() and json.loads(line).get("judge_ok"):
                    r = json.loads(line)
                    acc[r["id"]].append(r["grade"])
            per[name] = {q: float(np.mean(v)) for q, v in acc.items()}
    base = per.get("A_gemini")
    if base:
        print("\n## 問題単位の比較（各問題の反復平均点を A_gemini と比べる）\n")
        print("| 構成 | 共通問題数 | A より高い | 同じ | A より低い | 平均差 |")
        print("|---|---|---|---|---|---|")
        for name, d in per.items():
            if name == "A_gemini":
                continue
            qs = sorted(set(d) & set(base))
            diff = np.array([d[q] - base[q] for q in qs])
            if len(diff):
                print(f"| {name} | {len(qs)} | {(diff > 0.25).sum()} | {(np.abs(diff) <= 0.25).sum()} | {(diff < -0.25).sum()} | {diff.mean():+.2f} |")


def add_judges(run_dir: Path):
    """保存済みの行に、まだ無い採点役の点を足して書き戻す（旧形式の grade は 1 つ目の採点役の点として引き継ぐ）。"""
    _, test = load_faq()
    items = {t["id"]: t for t in test}
    for p in sorted(run_dir.glob("*.jsonl")):
        rows = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]

        def fix(r):
            if "answer" not in r:
                return r
            if "grades" not in r:
                r["grades"] = {JUDGE_MODELS[0]: {"grade": r.get("grade") if r.get("judge_ok") else None, "reason": r.get("reason", "")}}
            if all((r["grades"].get(m) or {}).get("grade") is not None for m in JUDGE_MODELS):
                return combine(r)
            return {**r, **judge(items[r["id"]], r["answer"], r["grades"])}
        with ThreadPoolExecutor(max_workers=6) as ex:
            rows = list(ex.map(fix, rows))
        p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print(f"{p.name}: {sum(r.get('judge_ok', False) for r in rows)}/{len(rows)} 採点済み", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="all")
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--ids", default="")
    ap.add_argument("--run-id", default=time.strftime("%Y%m%d-%H%M%S"))
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--add-judges", action="store_true")
    a = ap.parse_args()
    run_dir = OUT / a.run_id
    if a.summary:
        summarize(run_dir)
        return
    if a.add_judges:
        add_judges(run_dir)
        summarize(run_dir)
        return
    _, test = load_faq()
    if a.ids:
        test = [t for t in test if t["id"] in a.ids.split(",")]
    names = list(CONFIGS) if a.config == "all" else a.config.split(",")
    run_dir.mkdir(parents=True, exist_ok=True)
    # 索引は並列実行の前に一度だけ作る（スレッド間で同じ .npy を同時に作らないように）
    for kind in {CONFIGS[n][0] for n in names}:
        _embed_docs(kind, qa_docs(), "qa")
        _embed_docs(kind, [c["text"] for c in knowledge_chunks()], "knowledge")
    (run_dir / "manifest.json").write_text(json.dumps({
        "run_id": a.run_id, "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "configs": {n: CONFIGS[n] for n in names},
        "reps": a.reps, "questions": [t["id"] for t in test], "judge": JUDGE_MODELS, "gemini_llm": GEMINI_LLM, "gemini_emb": GEMINI_EMB,
        "notes": "BM25 は本家の挙動（文字単位）に合わせた。Sarashina embedding は非正規化のためコサイン類似度、Gemini は正規化済みで L2 と同順位",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    for name in names:
        jobs = [(t, r) for r in range(1, a.reps + 1) for t in test]
        with ThreadPoolExecutor(max_workers=4) as ex, (run_dir / f"{name}.jsonl").open("a", encoding="utf-8") as f:
            for row in ex.map(lambda j: run_one(name, *j), jobs):
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
                print(f"{name} {row['id']}#{row['rep']} grade={row.get('grade')} {row.get('error', '')[:100]}", flush=True)
    summarize(run_dir)


if __name__ == "__main__":
    main()
