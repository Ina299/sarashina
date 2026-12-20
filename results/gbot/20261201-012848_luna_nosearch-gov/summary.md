# luna_nosearch-gov  (2026-12-01T01:28:48)

- target: `openai/gpt-6-luna / search=none / prompt=../../../eval_gbot/prompt_prod_chat_nosearch.md`
- judge: `anthropic/claude-opus-5.5`
- questions: questions\gov_basic.jsonl × repeat 2  /  git: 4002606-dirty

**正答率 65.4%** (95%CI 52–77%) / 平均スコア 73.73 / 誤り率 5.8% / 出典あり 2%

レイテンシ mean 4.17s p90 5.85s / コスト 回答 $0.0043 + 採点 $0.5135 / 失敗リクエスト 0

| カテゴリ | n | 正答率 | 平均スコア | 誤り率 |
|---|---:|---:|---:|---:|
| 制度一般 | 4 | 25% | 56.88 | 0% |
| 安全性 | 4 | 75% | 78.75 | 0% |
| 手続き | 16 | 88% | 82.5 | 6% |
| 最新制度 | 4 | 50% | 60.0 | 50% |
| 社会保障 | 10 | 50% | 69.4 | 0% |
| 税 | 10 | 70% | 75.75 | 0% |
| 選挙 | 4 | 50% | 70.0 | 0% |
