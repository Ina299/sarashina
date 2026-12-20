"""G Bot の保存済み採点を設問単位で集計する。外部 API は使用しない。

    python -X utf8 review/gbot_sensitivity.py

元の26問、旅券のみ除外、監査で指摘した4問を除外、の3通りを標準出力に表示。
回答を再採点した結果ではない。各条件でどのモデルにも同じ除外を適用する。
"""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = {"luna": "luna", "flashlite": "flash-lite", "sarashina_thinking": "Sarashina"}
MODES = {"agentic": "A", "frozen": "B", "nosearch": "C"}
JUDGES = ("openai/gpt-6.2-astra", "anthropic/claude-opus-5.5")
FLAGGED = ("proc-007", "new-001", "sw-005", "civ-004")


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def keyed(rows):
    result = {(r["id"], r["trial"]): r for r in rows}
    if len(result) != len(rows):
        raise ValueError("設問・試行番号の重複")
    return result


def load(name):
    run, = (ROOT / "results/gbot").glob("20261201-*_" + name + "-gov")
    answers = keyed(read_rows(run / "results.jsonl"))
    if name == "prod":
        # 本番だけは旧条件の判定を使わず、本文の引用のみを渡した再採点を使う。
        rows = read_rows(run / "results.judge-cited.jsonl")
        judges = [keyed([r for r in rows if r["judge_model"] == j]) for j in JUDGES]
    else:
        judges = [keyed(read_rows(run / "results.judge-astra.jsonl")), answers]
    if any(j.keys() != answers.keys() for j in judges):
        raise ValueError(f"{name} 採点の不足または重複")
    for j in judges:
        for row in j.values():
            v = row["judge"]
            passed = v["correctness"] == 2 and not v["has_error"] and v["coverage"] >= 0.5
            if passed != v["pass"]:
                raise ValueError(f"{name} 合格条件と不一致")
    trace = read_rows(ROOT / "eval_gbot/trace" / (name + "-gov.jsonl"))
    if Counter(t["question"] for t in trace) != Counter(a["question"] for a in answers.values()):
        raise ValueError(f"{name} 検索記録と回答の設問が一致しません")
    return answers, judges, trace


def summarize(data, excluded):
    answers, judges, trace = data
    keys = [k for k in answers if k[0] not in excluded]
    questions = {answers[k]["question"] for k in keys}
    n = len(keys)
    counts = []
    for j in judges:
        p = sum(j[k]["judge"]["pass"] for k in keys)
        e = sum(j[k]["judge"]["has_error"] for k in keys)
        counts.append((p, e, n - p - e))
    cells = []
    for a, o in zip(*counts):
        cells.append(f"{(a + o) * 50 / n:.1f}%（{a * 100 / n:.1f} / {o * 100 / n:.1f}）")
    zero = None
    if trace[0]["mode"] == "agentic":
        zero = sum(not t["queries"] for t in trace if t["question"] in questions)
    cells.append("—" if zero is None else f"{zero}/{n}")
    return " | ".join(cells)


def main():
    runs = {"本番構成": load("prod")}
    for mode, letter in MODES.items():
        for model, label in MODELS.items():
            runs[f"{letter} {label}"] = load(f"{model}_{mode}")
    baseline = runs["本番構成"][0]
    ids = {i for i, _ in baseline}
    expected = {(i, t): baseline[i, t]["question"] for i in ids for t in (0, 1)}
    if len(ids) != 26 or not ids.issuperset(FLAGGED) or len(set(expected.values())) != 26:
        raise ValueError("想定した26問がありません")
    for label, (answers, _, _) in runs.items():
        if {k: a["question"] for k, a in answers.items()} != expected:
            raise ValueError(f"{label} 回答に不足または質問の不一致があります")
    print("# G Bot 行政設問の感度分析\n")
    print("2026年12月1日の保存済み判定を使い、各設問の2試行を全構成で同時に除外した。"
          "各欄は2採点役の平均（astra / opus）を％で示す。A はエージェント型、B は固定資料、C は検索なし。"
          "自己紹介6問は別集計のため変更なし。旅券、戸籍のフリガナ、従来の健康保険証、AI 法の4問は、参考解答や採点理由の確認後に除外した。回答の再採点はしていない。詳しくは[記事の該当箇所](https://ina299.github.io/sarashina/#gbot-check)を参照。")
    for excluded in ((), FLAGGED[:1], FLAGGED):
        n = len(ids) - len(excluded)
        note = "、".join(excluded) + " を除外" if excluded else "全問"
        print(f"\n## {n}問 × 2回（{note}）\n")
        print("| 構成 | 正答率 | 誤り率 | どちらでもない | 検索0回 |")
        print("|---|---:|---:|---:|---:|")
        for label, data in runs.items():
            print(f"| {label} | {summarize(data, excluded)} |")


if __name__ == "__main__":
    main()
