# prod-about  (2026-12-01T01:22:44)

- target: `openai/gpt-6-luna / search=none / prompt=../../../eval_gbot/prompt_prod_chat.md`
- judge: `anthropic/claude-opus-5.5`
- questions: questions\about_bot.jsonl × repeat 2  /  git: 4002606-dirty

**正答率 75.0%** (95%CI 47–91%) / 平均スコア 86.25 / 誤り率 0.0% / 出典あり 100%

レイテンシ mean 3.6s p90 4.27s / コスト 回答 $0.0915 + 採点 $0.1714 / 失敗リクエスト 0

| カテゴリ | n | 正答率 | 平均スコア | 誤り率 |
|---|---:|---:|---:|---:|
| 自己紹介 | 12 | 75% | 86.25 | 0% |
