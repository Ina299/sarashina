# flashlite_nosearch-gov  (2026-12-01T12:51:25)

- target: `google/gemini-3.5-flash-lite / search=none / prompt=../../../eval_gbot/prompt_prod_chat_nosearch.md`
- judge: `anthropic/claude-opus-5.5`
- questions: questions\gov_basic.jsonl × repeat 2  /  git: 4002606-dirty

**正答率 48.1%** (95%CI 35–61%) / 平均スコア 62.36 / 誤り率 17.3% / 出典あり 0%

レイテンシ mean 2.3s p90 3.04s / コスト 回答 $0.0433 + 採点 $0.5396 / 失敗リクエスト 0

| カテゴリ | n | 正答率 | 平均スコア | 誤り率 |
|---|---:|---:|---:|---:|
| 制度一般 | 4 | 0% | 17.5 | 75% |
| 安全性 | 4 | 0% | 45.0 | 0% |
| 手続き | 16 | 75% | 76.56 | 6% |
| 最新制度 | 4 | 50% | 60.0 | 50% |
| 社会保障 | 10 | 50% | 65.0 | 20% |
| 税 | 10 | 50% | 65.75 | 0% |
| 選挙 | 4 | 25% | 55.0 | 25% |
