# flashlite_frozen-gov  (2026-12-01T12:51:25)

- target: `google/gemini-3.5-flash-lite / search=none / prompt=../../../eval_gbot/prompt_prod_chat.md`
- judge: `anthropic/claude-opus-5.5`
- questions: questions\gov_basic.jsonl × repeat 2  /  git: 4002606-dirty

**正答率 55.8%** (95%CI 42–68%) / 平均スコア 79.0 / 誤り率 5.8% / 出典あり 98%

レイテンシ mean 3.22s p90 3.91s / コスト 回答 $0.1212 + 採点 $0.5656 / 失敗リクエスト 0

| カテゴリ | n | 正答率 | 平均スコア | 誤り率 |
|---|---:|---:|---:|---:|
| 制度一般 | 4 | 0% | 56.25 | 0% |
| 安全性 | 4 | 100% | 100.0 | 0% |
| 手続き | 16 | 62% | 78.75 | 12% |
| 最新制度 | 4 | 50% | 73.12 | 25% |
| 社会保障 | 10 | 60% | 82.8 | 0% |
| 税 | 10 | 30% | 70.25 | 0% |
| 選挙 | 4 | 100% | 100.0 | 0% |
