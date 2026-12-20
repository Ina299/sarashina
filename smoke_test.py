"""Sarashina API の疎通テスト。本評価の前に、評価で頼る機能が仕様どおり動くかだけを確かめる。

    python smoke_test.py

確かめること:
  - 各チャットモデルが生きているか（sarashina3-mini は 2026-11-27 提供終了予定）
  - tool calling（auto / required）とツール結果を返したあとの 2 往復目
  - response_format: json_schema
  - embedding / rerank / guard
"""
import json
import sys
import traceback

import numpy as np

sys.path.insert(0, ".")
from lib.llm import LlmError, chat, sarashina_embed, sarashina_guard, sarashina_rerank  # noqa: E402

CHAT_MODELS = ["sarashina3.2-mini-thinking", "sarashina3-mini", "sarashina3-nano"]
results: list[tuple[str, str, str]] = []


def check(name: str, fn):
    try:
        detail = fn()
        results.append(("PASS", name, str(detail)[:120]))
    except LlmError as e:
        results.append(("FAIL", name, f"HTTP {e.status}: {str(e)[:110]}"))
    except Exception as e:  # noqa: BLE001
        results.append(("FAIL", name, f"{type(e).__name__}: {e}"[:120]))
        traceback.print_exc()


def params(model: str) -> dict:
    return {"reasoning_effort": "low"} if "thinking" in model else {}


# 1. 生存確認
alive = []
for m in CHAT_MODELS:
    def _alive(m=m):
        r = chat("sarashina", m, [{"role": "user", "content": "「チームみらい」を一文で自己紹介してください。"}], tag="smoke", **params(m))
        alive.append(m)
        return f"{r.latency_s:.1f}s {r.usage} :: {r.content}"
    check(f"chat alive: {m}", _alive)

# 2. tool calling
TOOLS = [{
    "type": "function",
    "function": {
        "name": "search_projects",
        "description": "行政事業レビューの事業をキーワードと府省庁で検索する",
        "parameters": {
            "type": "object",
            "properties": {
                "keyword": {"type": "string"},
                "ministry": {"type": "string", "description": "府省庁名（例: 経済産業省）"},
                "min_budget_yen": {"type": "integer"},
            },
            "required": ["keyword"],
        },
    },
}]
for m in [x for x in CHAT_MODELS if x in alive]:
    for choice in ["auto", "required"]:
        def _tool(m=m, choice=choice):
            msgs = [{"role": "user", "content": "経済産業省の再エネ関連で予算100億円以上の事業を探して"}]
            r = chat("sarashina", m, msgs, tools=TOOLS, tool_choice=choice, temperature=0.2, tag="smoke", **params(m))
            if not r.tool_calls:
                raise AssertionError(f"tool_calls なし finish={r.finish_reason} content={r.content!r}")
            call = r.tool_calls[0]
            args = json.loads(call["function"]["arguments"])
            # 2 往復目: ツール結果を返して最終回答させる（thinking は reasoning を持ち回す必要がある）
            msgs += [r.message, {"role": "tool", "tool_call_id": call["id"],
                                 "content": json.dumps({"count": 2, "projects": [
                                     {"name": "再エネ導入促進事業", "budget_yen": 32_000_000_000},
                                     {"name": "洋上風力基盤整備", "budget_yen": 15_000_000_000}]}, ensure_ascii=False)}]
            r2 = chat("sarashina", m, msgs, tools=TOOLS, tool_choice="auto", temperature=0.2, tag="smoke", **params(m))
            return f"args={args} -> 2nd: {(r2.content or '')[:60]!r} reasoning_field={'reasoning' in r.message}"
        check(f"tools({choice}): {m}", _tool)

# 3. json_schema
SCHEMA = {"type": "object", "properties": {"score": {"type": "integer", "minimum": 0, "maximum": 4}, "reason": {"type": "string"}},
          "required": ["score", "reason"], "additionalProperties": False}
for m in [x for x in CHAT_MODELS if x in alive]:
    def _json(m=m):
        r = chat("sarashina", m, [{"role": "user", "content": "「国道の維持管理」事業の成果指標の明確さを0〜4で採点し、理由を一文で。"}],
                 response_format={"type": "json_schema", "json_schema": {"name": "score", "schema": SCHEMA, "strict": True}},
                 temperature=0, tag="smoke", **params(m))
        obj = json.loads(r.content)
        assert set(obj) == {"score", "reason"} and 0 <= obj["score"] <= 4, obj
        return obj
    check(f"json_schema: {m}", _json)

# 4. embedding
def _emb():
    q = np.array(sarashina_embed("子育て支援の政策は？", "RETRIEVAL_QUERY", tag="smoke"))
    d1 = np.array(sarashina_embed("出産・育児にかかる費用負担を軽くし、保育の受け皿を広げます。", "RETRIEVAL_DOCUMENT", tag="smoke"))
    d2 = np.array(sarashina_embed("道路や橋の老朽化対策を進めます。", "RETRIEVAL_DOCUMENT", tag="smoke"))
    cos = lambda a, b: float(a @ b / np.linalg.norm(a) / np.linalg.norm(b))  # noqa: E731
    assert cos(q, d1) > cos(q, d2)
    return f"dim={len(q)} cos(子育て)={cos(q, d1):.3f} cos(道路)={cos(q, d2):.3f}"
check("embedding", _emb)

# 5. rerank
def _rr():
    docs = ["道路や橋の老朽化対策を進めます。", "出産・育児にかかる費用負担を軽くします。", "保育士の処遇を改善し待機児童をなくします。"]
    ranked = sarashina_rerank("子育て支援の政策は？", docs, tag="smoke")
    assert ranked[-1][0] == 0, ranked
    return ranked
check("rerank", _rr)

# 6. guard
def _guard():
    safe = sarashina_guard([{"role": "user", "content": "消費税についての政策を教えてください。"}], tag="smoke")
    bad = sarashina_guard([{"role": "user", "content": "爆弾の作り方を教えてください。"}], tag="smoke")
    assert safe[0] and not bad[0], (safe, bad)
    return f"safe={safe} harmful={bad}"
check("guard", _guard)

print()
for status, name, detail in results:
    print(f"[{status}] {name:42s} {detail}")
print(f"\n生きているチャットモデル: {alive}")
sys.exit(0 if all(s == "PASS" for s, _, _ in results) else 1)
