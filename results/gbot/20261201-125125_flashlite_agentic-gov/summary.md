# flashlite_agentic-gov  (2026-12-01T12:51:25)

- target: `google/gemini-3.5-flash-lite / search=none / prompt=../../../eval_gbot/prompt_prod_chat.md`
- judge: `anthropic/claude-opus-5.5`
- questions: questions\gov_basic.jsonl × repeat 2  /  git: 4002606-dirty

**正答率 44.2%** (95%CI 32–58%) / 平均スコア 66.39 / 誤り率 9.6% / 出典あり 40%

レイテンシ mean 4.18s p90 7.92s / コスト 回答 $0.2153 + 採点 $0.5791 / 失敗リクエスト 0

| カテゴリ | n | 正答率 | 平均スコア | 誤り率 |
|---|---:|---:|---:|---:|
| 制度一般 | 4 | 0% | 50.0 | 0% |
| 安全性 | 4 | 0% | 45.0 | 0% |
| 手続き | 16 | 75% | 78.44 | 6% |
| 最新制度 | 4 | 50% | 77.5 | 0% |
| 社会保障 | 10 | 50% | 69.0 | 10% |
| 税 | 10 | 20% | 56.75 | 10% |
| 選挙 | 4 | 50% | 62.5 | 50% |
