"""30 事業ベンチの採点結果を、基準モデル（既定: gpt-6.2-astra）との一致度で比べる。

    python eval_quality/compare.py                       # results/quality/* を全部比べる
    python eval_quality/compare.py --ref gpt-6.2-astra
    python eval_quality/compare.py --ref gpt-6.2-astra,claude-opus-5.5   # 採点役 2 つ: 各採点役との一致度の平均

採点役を複数渡すと、各モデルについて採点役ごとに一致度を出し、その平均を表に載せる。
採点役どうしの一致度（1 つ目を基準にしたときの 2 つ目）も別に出す。

政策 4 軸（0-10）: AI が実際に採点した事業どうしで MAE / 完全一致 / ±1 / ±2 / Spearman ρ
政策類型       : 一致率
支出先判定（0-3）: 両モデルの AI が実際に判定した支出先どうしで 完全一致 / ±1 / 二次重み付き κ
ゲート即決（ルールで決まり全モデル同値）とヒューリスティック補完（AI 失敗）は一致度から外し、失敗は別に数える。
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results" / "quality"
AXES = [("designClarity", "成果設計"), ("evidenceReadiness", "検証可能性"),
        ("budgetProportionality", "費用対内容"), ("necessity", "必要性")]


def load(slug: str):
    d = RES / slug
    bench = json.loads((d / f"production-benchmark-{slug}.json").read_text(encoding="utf-8"))
    cache_p = d / f"ai-quality-cache-{slug}.json"
    cache = json.loads(cache_p.read_text(encoding="utf-8")) if cache_p.exists() else {}
    projects = {}
    for p in bench["projects"]:
        f = p.get("policyFindings") or {}
        ai = p.get("policyCategory") is not None or bool(f.get("design"))
        projects[str(p["pid"])] = {**p, "_ai": ai}
    # 支出先判定: 'identify' を持ち、ゲート即決でないもの（ゲートは reason が gate で始まる想定。下で全モデル共通集合から除く）
    recip = {k: v for k, v in cache.items() if isinstance(v, dict) and "identify" in v}
    return bench, projects, recip


def qwk(a, b, k=4):
    a, b = np.asarray(a, int), np.asarray(b, int)
    O = np.zeros((k, k))
    for x, y in zip(a, b):
        O[x, y] += 1
    W = np.array([[(i - j) ** 2 / (k - 1) ** 2 for j in range(k)] for i in range(k)])
    E = np.outer(O.sum(1), O.sum(0)) / O.sum()
    return 1 - (W * O).sum() / (W * E).sum() if (W * E).sum() else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="gpt-6.2-astra")
    args = ap.parse_args()
    slugs = sorted(p.name for p in RES.iterdir() if p.is_dir() and (p / f"production-benchmark-{p.name}.json").exists())
    refs = args.ref.split(",")
    for r in refs:
        if r not in slugs:
            raise SystemExit(f"基準 {r} の結果がありません: {slugs}")
    data = {s: load(s) for s in slugs}

    # 分母は全モデル共通にする（失敗したモデルほど難例を外して有利になるのを防ぐ）
    # 政策: 全モデルで AI が採点できた事業。支出先: 全モデルのキャッシュにあり、どのモデルでもゲート即決でないもの
    common_pids = set.intersection(*({pid for pid, p in proj.items() if p["_ai"]} for _, proj, _ in data.values()))
    all_pids = set.union(*(set(proj) for _, proj, _ in data.values()))
    gated = {k for s in slugs for k, v in data[s][2].items() if str(v.get("reason", "")).startswith("gate")}
    common_recip = set.intersection(*(set(r) for _, _, r in data.values())) - gated
    print(f"分母: 政策 {len(common_pids)}/{len(all_pids)} 事業（全モデルで AI 採点成功）、"
          f"支出先 {len(common_recip)} 件（全モデルで AI 判定済み・ゲート即決 {len(gated)} 件を除外）")
    for s in slugs:
        _, proj, recip = data[s]
        n_ai = sum(p["_ai"] for p in proj.values())
        n_rec = len(set(recip) - gated)
        print(f"  {s}: 政策 AI 採点 {n_ai}/{len(proj)}、支出先 AI 判定 {n_rec}（共通集合外 {n_rec - len(common_recip & set(recip))}）")

    # 政策 4 軸の分母も軸ごとに全モデル・全採点役で共通にする（あるモデルが空欄にした事業は全モデルの比較から外す。
    # 空欄にした数は「未評価」として別に数える）
    axis_pids = {key: sorted(pid for pid in common_pids if all(proj[pid][key] is not None for _, proj, _ in data.values()))
                 for key, _ in AXES}
    print("  政策 4 軸の共通分母: " + "、".join(f"{label} {len(axis_pids[key])}" for key, label in AXES))
    for s in slugs:
        nulls = {label: sum(data[s][1][pid][key] is None for pid in common_pids) for key, label in AXES}
        if any(nulls.values()):
            print(f"    {s} が空欄にした事業: " + "、".join(f"{k} {v}" for k, v in nulls.items() if v))

    def agree(ref_p, ref_r, proj, recip):
        out = {}
        for key, label in AXES:
            pairs = [(ref_p[pid][key], proj[pid][key]) for pid in axis_pids[key]]
            out[f"{label}_未評価"] = sum(1 for pid in common_pids if proj[pid][key] is None)
            # 厳しめの集計: 採点役が点を付けた事業すべてを分母にし、モデルの空欄は不一致に数える
            req = [pid for pid in common_pids if ref_p[pid][key] is not None]
            if req:
                ok = sum(1 for pid in req if proj[pid][key] is not None and abs(ref_p[pid][key] - proj[pid][key]) <= 1)
                filled = sum(1 for pid in req if proj[pid][key] is not None)
                out[f"{label}_厳密"] = {"n": len(req), "within1": ok / len(req), "completion": filled / len(req)}
            if not pairs:
                continue
            r, m = np.array(pairs, float).T
            diff = np.abs(r - m)
            out[label] = {"n": len(pairs), "MAE": diff.mean(), "exact": (diff < 0.5).mean(),
                          "within1": (diff <= 1).mean(), "within2": (diff <= 2).mean(),
                          "spearman": spearmanr(r, m).statistic if len(pairs) > 2 else None,
                          "bias": (m - r).mean()}
        # 類型が空（None）の事業は「一致」に数えない（None == None で水増ししない）
        cats = [(ref_p[pid]["policyCategory"], proj[pid]["policyCategory"]) for pid in common_pids]
        out["政策類型一致"] = float(np.mean([a is not None and a == b for a, b in cats])) if cats else None
        out["政策類型_空"] = sum(b is None for _, b in cats)
        for f, label in [("identify", "支出先:特定可能性"), ("purpose", "支出先:使途")]:
            a = [ref_r[k][f] for k in common_recip]
            b = [recip[k][f] for k in common_recip]
            if a:
                d = np.abs(np.array(a) - np.array(b))
                out[label] = {"n": len(a), "exact": (d == 0).mean(), "within1": (d <= 1).mean(), "qwk": qwk(a, b)}
        return out

    def mean_of(outs):
        """採点役ごとの一致度を平均して丸める（キーの構造は 1 つのときと同じ）。"""
        res = {}
        for k, v in outs[0].items():
            if isinstance(v, dict):
                res[k] = {kk: (round(float(np.mean([o[k][kk] for o in outs])), 2) if vv is not None else None)
                          if kk != "n" else vv for kk, vv in v.items()}
                if len(outs) > 1:
                    res[k]["per_ref"] = {kk: [round(float(o[k][kk]), 2) if o[k][kk] is not None else None for o in outs]
                                         for kk in v if kk != "n"}
            elif isinstance(v, float):
                res[k] = round(float(np.mean([o[k] for o in outs])), 2)
            else:
                res[k] = v
        return res

    rows, summary = [], {}
    for s in slugs:
        bench, proj, recip = data[s]
        u = bench.get("usage", {})
        out = {"model": bench["model"], "ai_projects": sum(p["_ai"] for p in proj.values()),
               "cost_usd": round(u.get("total", 0), 4),
               "calls": (u.get("policy", {}).get("calls", 0) + u.get("recipient", {}).get("calls", 0))}
        if s not in refs:
            out.update(mean_of([agree(data[r][1], data[r][2], proj, recip) for r in refs]))
        summary[s] = out
    judge_pair = None
    if len(refs) > 1:
        judge_pair = mean_of([agree(data[refs[0]][1], data[refs[0]][2], data[refs[1]][1], data[refs[1]][2])])
        summary[refs[1]] = {**summary[refs[1]], **judge_pair, "note": f"{refs[0]} を基準にした採点役どうしの一致度"}

    (RES / ("summary.json" if len(refs) == 1 else "summary-" + "+".join(refs) + ".json")).write_text(json.dumps({"ref": refs, "excluded_gated": len(gated), "models": summary},
                                                 ensure_ascii=False, indent=2), encoding="utf-8")

    if len(refs) > 1:
        print(f"基準: {' と '.join(refs)} の各々との一致度の平均。{refs[1]} の行は {refs[0]} との一致度（採点役どうし）")
    print(f"基準: {args.ref}（ゲート即決として除外した支出先 {len(gated)} 件）\n")
    print("| モデル | AI採点できた事業 | 呼び出し | 費用 | " + " | ".join(f"{l} MAE / ±1 / ρ" for _, l in AXES) + " | 政策類型一致 | 支出先 特定 一致/κ | 支出先 使途 一致/κ |")
    print("|" + "---|" * (6 + len(AXES) + 2))
    for s, o in summary.items():
        cells = [o["model"], f"{o['ai_projects']}/30", str(o["calls"]), f"${o['cost_usd']}"]
        for _, l in AXES:
            v = o.get(l)
            cells.append(f"{v['MAE']} / {round(v['within1'] * 100)}% / {v['spearman']}" if v else "—")
        cells.append(f"{round(o['政策類型一致'] * 100)}%" if o.get("政策類型一致") is not None else "—")
        for l in ["支出先:特定可能性", "支出先:使途"]:
            v = o.get(l)
            cells.append(f"{round(v['exact'] * 100)}% / {v['qwk']} (n={v['n']})" if v else "—")
        print("| " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
