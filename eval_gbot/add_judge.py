"""G Bot ベンチの保存済み結果に、2 つ目の採点役（gpt-6.2-astra）の採点を足し、2 採点役の平均で集計する。

    python eval_gbot/add_judge.py            # results/gbot/2026*/ の全結果に astra の採点を足す（済みのものは飛ばす）
    python eval_gbot/add_judge.py --summary  # 集計だけ → results/gbot/multijudge.md / multijudge.json

- 採点はベンチ本体の judge.judge()（採点プロンプト・点数の計算）をそのまま使い、採点役のモデルだけを替える。
  元の採点（claude-opus-5.5）は results.jsonl の judge のまま残し、astra の採点は results.judge-astra.jsonl に別に保存する。
- astra は推論モデルなので、ほかの評価と同じく reasoning.effort=low を付け、出力上限は 8000 にする（1500 だと推論で使い切る）。
- 集計は採点役ごとに正答率・誤り率を出し、その平均を載せる。採点役どうしの一致（正答の判定が一致した割合）も出す。
"""
import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "refs" / "mirai-gbot" / "bench"
RES = ROOT / "results" / "gbot"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(BENCH))

from lib.llm import _key  # noqa: E402
import os  # noqa: E402

os.environ.setdefault("OPENROUTER_API_KEY", _key("openrouter"))
import judge as bench_judge  # noqa: E402
from common import read_jsonl  # noqa: E402  （質問ファイルの // コメント行を飛ばす）

JUDGES = ["anthropic/claude-opus-5.5", "openai/gpt-6.2-astra"]
ASTRA_CFG = {"model": "openai/gpt-6.2-astra", "temperature": 0, "max_tokens": 8000}
_orig = bench_judge.openrouter_chat


def _chat_low(model, messages, **kw):
    if model.startswith("openai/gpt-6.2-astra"):
        kw["extra"] = {**(kw.get("extra") or {}), "reasoning": {"effort": "low"}}
    return _orig(model, messages, **kw)


bench_judge.openrouter_chat = _chat_low


def jl(p: Path):
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()] if p.exists() else []


def run_dirs():
    return sorted(d for d in RES.glob("2026*") if (d / "results.jsonl").exists())


def questions_for(d: Path) -> dict:
    qf = json.loads((d / "summary.json").read_text(encoding="utf-8"))["questions_file"].replace("\\", "/")
    return {q["id"]: q for q in read_jsonl(BENCH / qf)}


def add(d: Path):
    qs = questions_for(d)
    out = d / "results.judge-astra.jsonl"
    done = {(r["id"], r["trial"]) for r in jl(out) if "judge" in r}
    todo = [r for r in jl(d / "results.jsonl") if not r.get("error") and (r["id"], r["trial"]) not in done]

    def work(r):
        try:
            j = bench_judge.judge(qs[r["id"]], r["answer"], r.get("citations") or [], ASTRA_CFG)
            return {"id": r["id"], "trial": r["trial"], "judge": j}
        except Exception as e:  # noqa: BLE001
            return {"id": r["id"], "trial": r["trial"], "error": f"{type(e).__name__}: {e}"[:300]}
    with ThreadPoolExecutor(max_workers=6) as ex, out.open("a", encoding="utf-8") as f:
        for row in ex.map(work, todo):
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"{d.name}: astra 採点 {len(todo)} 件を追加", flush=True)


def summarize():
    rows_out, table = {}, []
    for d in run_dirs():
        name = re.sub(r"^\d{8}-\d{6}_", "", d.name)
        base = {(r["id"], r["trial"]): r for r in jl(d / "results.jsonl") if not r.get("error")}
        astra = {(r["id"], r["trial"]): r["judge"] for r in jl(d / "results.judge-astra.jsonl") if "judge" in r}
        keys = sorted(k for k in base if k in astra)  # 両採点役がそろった行だけ
        if not keys:
            continue
        per = {"anthropic/claude-opus-5.5": [base[k]["judge"] for k in keys], "openai/gpt-6.2-astra": [astra[k] for k in keys]}
        m = {}
        for jm, js in per.items():
            m[jm] = {"pass": sum(j["pass"] for j in js) / len(js), "error": sum(j["has_error"] for j in js) / len(js),
                     "score": sum(j["score"] for j in js) / len(js)}
        avg = {k: sum(m[jm][k] for jm in JUDGES) / len(JUDGES) for k in ("pass", "error", "score")}
        agree = sum(a["pass"] == b["pass"] for a, b in zip(*per.values())) / len(keys)
        agree_err = sum(a["has_error"] == b["has_error"] for a, b in zip(*per.values())) / len(keys)
        rows_out[name] = {"n": len(keys), "missing": len(base) - len(keys), "avg": avg, "per_judge": m,
                          "agree_pass": agree, "agree_error": agree_err}
        table.append((name, rows_out[name]))
    (RES / "multijudge.json").write_text(json.dumps(rows_out, ensure_ascii=False, indent=2), encoding="utf-8")
    pct = lambda x: f"{x * 100:.1f}%"  # noqa: E731
    lines = ["# G Bot: 2 採点役（claude-opus-5.5 / gpt-6.2-astra）の平均\n",
             "| 構成 | n | 正答率（平均） | 誤り率（平均） | 平均点 | 正答率 opus / astra | 誤り率 opus / astra | 正答の判定一致 | 誤りの判定一致 |",
             "|---|---|---|---|---|---|---|---|---|"]
    for name, o in table:
        a, p = o["avg"], o["per_judge"]
        lines.append(f"| {name} | {o['n']}{'（欠 ' + str(o['missing']) + '）' if o['missing'] else ''} | {pct(a['pass'])} | {pct(a['error'])} | {a['score']:.1f} | "
                     f"{pct(p[JUDGES[0]]['pass'])} / {pct(p[JUDGES[1]]['pass'])} | {pct(p[JUDGES[0]]['error'])} / {pct(p[JUDGES[1]]['error'])} | "
                     f"{pct(o['agree_pass'])} | {pct(o['agree_error'])} |")
    md = "\n".join(lines) + "\n"
    (RES / "multijudge.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    if not a.summary:
        for d in run_dirs():
            add(d)
    summarize()
