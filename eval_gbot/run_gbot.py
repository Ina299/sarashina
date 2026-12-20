"""MIRAI G Bot（mirai-gbot）付属ベンチに、本番構成と比較用のターゲットを足して実行する。

    python eval_gbot/run_gbot.py eval_gbot/configs/prod.json                 # 先に回す（固定資料のもとになる検索結果を保存）
    python eval_gbot/run_gbot.py eval_gbot/configs/sarashina_thinking_agentic.json
    python eval_gbot/run_gbot.py <config> --questions questions/about_bot.jsonl --name <name>   # run.py の引数はそのまま渡せる

ベンチ本体（refs/mirai-gbot/bench の run.py / judge.py / 集計）は改変せず、TARGETS に次を登録する。比較は 4 段:

  prod_openrouter … 【本番そのもの】本番 /api/chat と同じ呼び方（gpt-6-luna, reasoning low, max_tokens 4000,
                    provider.data_collection=deny, web プラグインを go.jp / lg.jp に限定し、質問文で 1 回検索）。
                    プラグインが返した検索結果を eval_gbot/search_cache.jsonl に質問ごとに保存する（固定資料のもと）
  agentic         … 【検索の使い方】web_search ツールを渡し、検索するか・検索語・回数（最大 4 回）をモデルに任せる。
                    ツールの中身は本番と同じ検索基盤（OpenRouter web プラグイン, go.jp / lg.jp, 上位 5 件）。luna と Sarashina に同じツール
  frozen          … 【生成だけ】prod が保存した検索結果を、luna と Sarashina の両方に同じ書式でユーザーメッセージに埋め込む（プラグインなし）
  nosearch        … 【知識だけ】検索なし。本番で検索を切ったときのプロンプト

採点役（ベンチ既定の claude-opus-5.5）に渡す citations は、prod では本番画面と同じく検索結果すべて、
それ以外では「回答本文が実際に示した出典（URL または [n] 参照）」だけにする（与えた資料を出典として水増ししない）。
与えた資料・発行した検索語は results の行ではなく eval_gbot/trace/<config名>.jsonl に別に残す。
"""
import json
import re
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "refs" / "mirai-gbot" / "bench"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(BENCH))

import run as bench_run  # noqa: E402
import targets as bench_targets  # noqa: E402
from lib.llm import _post, chat  # noqa: E402

SEARCH_CACHE = ROOT / "eval_gbot" / "search_cache.jsonl"
TRACE_DIR = ROOT / "eval_gbot" / "trace"
INCLUDE_DOMAINS = ["go.jp", "*.go.jp", "lg.jp", "*.lg.jp"]
MAX_SEARCHES = 4
_lock = threading.Lock()
_trace_name = "run"

WEB_SEARCH_TOOL = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": "日本の政府・自治体の公式サイト（go.jp / lg.jp ドメイン）を検索し、上位5件のタイトル・URL・本文抜粋を返す。"
                       "最新の制度・金額・期限・手続きを確認するときに使う。検索語は具体的に（制度名・省庁名・年度など）。",
        "parameters": {"type": "object", "properties": {"query": {"type": "string", "description": "検索語"}}, "required": ["query"]},
    },
}


# ───────────── 検索（本番と同じ OpenRouter web プラグイン） ─────────────
def _plugin_docs(msg: dict) -> list:
    return [{"url": a["url_citation"].get("url"), "title": a["url_citation"].get("title"),
             "content": a["url_citation"].get("content") or ""}
            for a in msg.get("annotations") or [] if a.get("type") == "url_citation"]


def web_search(query: str) -> tuple[list, float]:
    """検索だけを行う（回答は 16 トークンに絞る）。(docs, cost)"""
    body = {"model": "openai/gpt-6-luna", "messages": [{"role": "system", "content": "「OK」とだけ返してください。"}, {"role": "user", "content": query}],
            "plugins": [{"id": "web", "include_domains": INCLUDE_DOMAINS, "max_results": 5}], "max_tokens": 16,
            "provider": {"data_collection": "deny"}, "usage": {"include": True}}
    data, _ = _post("openrouter", "/chat/completions", body, tag="gbot-search")
    return _plugin_docs(data["choices"][0]["message"]), (data.get("usage") or {}).get("cost") or 0.0


def _load_cache() -> dict:
    cache = {}
    if SEARCH_CACHE.exists():
        for line in SEARCH_CACHE.read_text(encoding="utf-8").splitlines():
            if line.strip():
                d = json.loads(line)
                cache.setdefault(d["question"], d["docs"])  # 最初に保存した検索結果を正とする
    return cache


def _save_docs(question: str, docs: list) -> None:
    with _lock:
        if question in _load_cache():
            return
        with SEARCH_CACHE.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"question": question, "docs": docs}, ensure_ascii=False) + "\n")


def _trace(entry: dict) -> None:
    TRACE_DIR.mkdir(parents=True, exist_ok=True)
    with _lock, (TRACE_DIR / f"{_trace_name}.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def cited(answer: str, docs: list) -> list:
    """回答本文が実際に示した出典だけを返す（URL がそのまま、またはマークダウンリンクで書かれたもの、[n] 参照）"""
    urls = set(re.findall(r"https?://[^\s)\]>」』、。]+", answer))
    out, seen = [], set()
    for i, d in enumerate(docs, 1):
        if d["url"] in urls or re.search(rf"\[{i}\](?!\()", answer):
            out.append({"url": d["url"], "title": d["title"]})
            seen.add(d["url"])
    out += [{"url": u, "title": None} for u in sorted(urls - seen)]  # 資料に無い URL も出典として採点役に見せる（創作 URL の検出のため）
    return out


# ───────────── LLM 呼び出し（provider はモデル名で判定） ─────────────
def _llm(model: str, messages: list, *, tools=None, max_tokens=4000):
    params = {"max_tokens": max_tokens}
    if tools:
        params.update(tools=tools, tool_choice="auto")
    if model.startswith("sarashina"):
        if "thinking" in model:
            params["reasoning_effort"] = "low"
        return chat("sarashina", model, messages, tag="gbot-gen", **params)
    return chat("openrouter", model, messages, tag="gbot-gen", reasoning={"effort": "low"},
                provider={"data_collection": "deny"}, usage={"include": True}, **params)


def _docs_message(question: str, docs: list) -> str:
    # 書式はベンチ既存の tavily 型（targets._format_docs）と同じ
    return (f"以下は Web 検索結果です。必要に応じて参照し、出典を示して回答してください。\n\n"
            f"{bench_targets._format_docs(docs)}\n\n---\n質問: {question}")


# ───────────── ターゲット ─────────────
def answer_prod(question: str, target: dict) -> dict:
    system = bench_targets._load_prompt(target)
    body = {"model": target["model"], "messages": [{"role": "system", "content": system}, {"role": "user", "content": question}],
            "max_tokens": target.get("max_tokens", 4000), "reasoning": {"effort": "low"}, "provider": {"data_collection": "deny"},
            "plugins": [{"id": "web", "include_domains": INCLUDE_DOMAINS}], "usage": {"include": True}}
    t0 = time.time()
    data, api = _post("openrouter", "/chat/completions", body, tag="gbot-prod")
    msg = data["choices"][0]["message"]
    docs = _plugin_docs(msg)
    _save_docs(question, docs)
    _trace({"question": question, "mode": "prod", "docs": docs, "api_sec": api, "total_sec": time.time() - t0})
    usage = data.get("usage") or {}
    return {"answer": msg.get("content") or "", "citations": [{"url": d["url"], "title": d["title"]} for d in docs],
            "cost": usage.get("cost") or 0.0, "usage": usage}


def answer_compare(question: str, target: dict) -> dict:
    system = bench_targets._load_prompt(target)
    mode = target["mode"]
    model = target["model"]
    t0 = time.time()
    cost, api, docs_seen, queries = 0.0, 0.0, [], []
    messages = [{"role": "system", "content": system}]
    if mode == "frozen":
        docs = _load_cache().get(question)
        if docs is None:
            raise RuntimeError("固定資料がありません。先に prod 構成を回してください")
        docs_seen = docs
        messages.append({"role": "user", "content": _docs_message(question, docs)})
        r = _llm(model, messages)
        answer, api = r.content or "", r.latency_s
        cost += float(r.usage.get("cost") or 0)
    elif mode == "nosearch":
        messages.append({"role": "user", "content": question})
        r = _llm(model, messages)
        answer, api = r.content or "", r.latency_s
        cost += float(r.usage.get("cost") or 0)
    elif mode == "agentic":
        messages.append({"role": "user", "content": question})
        answer = ""
        for _ in range(MAX_SEARCHES + 2):
            r = _llm(model, messages, tools=[WEB_SEARCH_TOOL])
            api += r.latency_s
            cost += float(r.usage.get("cost") or 0)
            if not r.tool_calls:
                answer = r.content or ""
                break
            messages.append(r.message)  # thinking の reasoning も含めてそのまま積む
            for tc in r.tool_calls:
                try:
                    q = json.loads(tc["function"]["arguments"] or "{}").get("query", "")
                except json.JSONDecodeError:
                    q = ""
                if tc["function"]["name"] != "web_search" or not q:
                    payload = {"error": "web_search に query を指定してください"}
                elif len(queries) >= MAX_SEARCHES:
                    payload = {"error": f"検索は最大 {MAX_SEARCHES} 回です。これまでの結果で回答してください"}
                else:
                    queries.append(q)
                    found, c = web_search(q)
                    cost += c
                    base = len(docs_seen)
                    docs_seen += found
                    payload = {"results": [{"n": base + i, "title": d["title"], "url": d["url"], "content": d["content"][:2000]}
                                           for i, d in enumerate(found, 1)]}
                messages.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps(payload, ensure_ascii=False)})
        else:
            answer = answer or ""
        if not answer:
            # 往復上限まで検索を続けて回答しなかった
            answer = "(回答なし: 検索を繰り返して回答に至らなかった)"
    else:
        raise RuntimeError(f"未知の mode: {mode}")
    total = time.time() - t0
    _trace({"question": question, "mode": mode, "model": model, "queries": queries, "n_docs": len(docs_seen),
            "docs_urls": [d["url"] for d in docs_seen], "api_sec": api, "total_sec": total})
    return {"answer": answer, "citations": cited(answer, docs_seen), "cost": cost, "usage": {"api_sec": api, "searches": len(queries)}}


bench_targets.TARGETS.update({"prod_openrouter": answer_prod, "compare": answer_compare})

if __name__ == "__main__":
    cfg_path = sys.argv[1]
    rest = sys.argv[2:]
    name = rest[rest.index("--name") + 1] if "--name" in rest else Path(cfg_path).stem
    _trace_name = name
    sys.argv = ["run.py", "--config", cfg_path, *rest]
    bench_run.main()
