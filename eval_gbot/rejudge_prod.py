"""本番（prod）の保存済み回答を、比較構成と同じ条件で採点し直す。

    python eval_gbot/rejudge_prod.py

run_gbot.py では、prod だけ採点役に「検索結果すべて」を出典として渡し、比較構成は「回答本文が実際に示した出典」だけを
渡していた。ここでは prod の回答も run_gbot.cited() で「本文が示した出典」だけに絞り、2 つの採点役
（claude-opus-5.5: ベンチ既定の設定 / gpt-6.2-astra: add_judge.py と同じ設定）で採点し直す。
回答は再生成しない。結果は各 prod の結果フォルダの results.judge-cited.jsonl に保存し、集計を
results/gbot/prod-cited.json / prod-cited.md に書く。
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import add_judge as aj  # noqa: E402  （astra の reasoning low 設定と、ベンチの judge を読み込む）
from run_gbot import cited  # noqa: E402

OPUS_CFG = {"model": "anthropic/claude-opus-5.5", "temperature": 0}  # ベンチの prod 実行時と同じ
CFGS = {"anthropic/claude-opus-5.5": OPUS_CFG, "openai/gpt-6.2-astra": aj.ASTRA_CFG}


def main():
    out_all = {}
    for d in aj.run_dirs():
        if "_prod-" not in d.name:
            continue
        qs = aj.questions_for(d)
        out = d / "results.judge-cited.jsonl"
        done = {(r["id"], r["trial"], r["judge_model"]) for r in aj.jl(out) if "judge" in r}
        rows = [r for r in aj.jl(d / "results.jsonl") if not r.get("error")]
        todo = [(r, m) for r in rows for m in CFGS if (r["id"], r["trial"], m) not in done]

        def work(task):
            r, m = task
            cites = cited(r["answer"], r.get("citations") or [])
            try:
                j = aj.bench_judge.judge(qs[r["id"]], r["answer"], cites, CFGS[m])
                return {"id": r["id"], "trial": r["trial"], "judge_model": m, "citations": cites, "judge": j}
            except Exception as e:  # noqa: BLE001
                return {"id": r["id"], "trial": r["trial"], "judge_model": m, "error": f"{type(e).__name__}: {e}"[:300]}
        with ThreadPoolExecutor(max_workers=6) as ex, out.open("a", encoding="utf-8") as f:
            for row in ex.map(work, todo):
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"{d.name}: 採点 {len(todo)} 件を追加", flush=True)

        res = {}
        for r in aj.jl(out):
            if "judge" in r:
                res[(r["id"], r["trial"], r["judge_model"])] = r
        keys = sorted({(i, t) for i, t, _ in res if all((i, t, m) in res for m in CFGS)})
        per = {}
        for m in CFGS:
            js = [res[(i, t, m)]["judge"] for i, t in keys]
            per[m] = {"pass": sum(j["pass"] for j in js) / len(js), "error": sum(j["has_error"] for j in js) / len(js),
                      "neither": sum(not j["pass"] and not j["has_error"] for j in js) / len(js)}
        avg = {k: sum(per[m][k] for m in CFGS) / len(CFGS) for k in ("pass", "error", "neither")}
        n_cited = sum(1 for i, t in keys if res[(i, t, aj.JUDGES[0])]["citations"])
        out_all[d.name] = {"n": len(keys), "answers_with_citation": n_cited, "avg": avg, "per_judge": per}

    p = aj.RES / "prod-cited.json"
    p.write_text(json.dumps(out_all, ensure_ascii=False, indent=2), encoding="utf-8")
    pct = lambda x: f"{x * 100:.1f}%"  # noqa: E731
    lines = ["# G Bot 本番: 本文が示した出典だけで採点し直した結果\n",
             "| 結果 | n | 出典を示した回答 | 正答率 | 誤り率 | どちらでもない | 正答率 opus / astra | 誤り率 opus / astra |",
             "|---|---|---|---|---|---|---|---|"]
    for name, o in out_all.items():
        a, pj = o["avg"], o["per_judge"]
        lines.append(f"| {name} | {o['n']} | {o['answers_with_citation']} | {pct(a['pass'])} | {pct(a['error'])} | {pct(a['neither'])} | "
                     f"{pct(pj[aj.JUDGES[0]]['pass'])} / {pct(pj[aj.JUDGES[1]]['pass'])} | "
                     f"{pct(pj[aj.JUDGES[0]]['error'])} / {pct(pj[aj.JUDGES[1]]['error'])} |")
    md = "\n".join(lines) + "\n"
    (aj.RES / "prod-cited.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
