# チームみらいのプロダクトの AI を Sarashina に差し替えて測る

チームみらいと前身のチーム安野が公開した 3 つのプロダクトの 4 機能で、SB Intuitions の Sarashina と gpt-6-luna、gemini-3.5-flash-lite を比較しました。
政府予算ビューは既存の採点スクリプトとエージェントを使用し、AI あんのは評価用の処理を再実装しました。MIRAI G Bot は本番設定を再現した構成と、検索の渡し方を変えた 3 種類の構成で評価しました。

**[図表付きの記事を読む](https://ina299.github.io/sarashina/)**

個人検証・執筆　[稲原宗能](https://x.com/InaharaM_mirai)

公開コードを使い、3 つのプロダクトの 4 機能で延べ 2,335 件を評価しました。同じ設問の繰り返しと採点役による事業評価を含みます。

| 評価 | 対象（本番リポジトリ） | コード | 結果 |
|---|---|---|---|
| AI 政策評価 | 政府予算ビュー [team-mirai-volunteer/rs-vis](https://github.com/team-mirai-volunteer/rs-vis) | `eval_quality/` | `results/quality/` |
| AI ナビ | 同上 | `eval_navi/` | `results/navi/` |
| AI あんの（RAG） | [takahiroanno2024/anno-ai-avatar](https://github.com/takahiroanno2024/anno-ai-avatar) | `eval_anno/` | `results/anno/` |
| MIRAI G Bot | [team-mirai/mirai-gbot](https://github.com/team-mirai/mirai-gbot) | `eval_gbot/` | `results/gbot/` |

## 保存済みの結果を読む

評価日は 2026 年 12 月 1 日です。以下の集計結果を読むのに API キーは不要です。

- [AI 政策評価の一致度](results/quality/summary-gpt-6.2-astra+claude-opus-5.5.json) は 7 モデル × 30 事業です。採点役 2 モデルを含みます。
- AI ナビは [標準の 648 試行](results/navi/summary-all.md) と [括弧を補って再実行した 216 試行](results/navi/summary-recover-2judges.md) に分けています。合格数は曖昧な 4 問を除く各 96 回、時間は各 108 回で集計しました。
- [AI あんのの記録](results/anno/anno-main/) は 9 構成 × 23 問 × 3 回です。配信用の生成後チェックは行っていません。LLM 選択で有効な資料が取れない場合にだけ、生成モデルに回答を控えるよう指示しています。
- [G Bot の行政問題の再集計](review/gbot_sensitivity.md) は、元の 26 問と、旅券を除く 25 問、旅券・戸籍のフリガナ・従来の健康保険証・AI 法を除く 22 問を比較します。参考解答と判定理由を確認した後の除外です。回答は再採点していません。本番構成の値は [本文で示した出典だけでの採点](results/gbot/prod-cited.md) を採用しています。

公開データには設問、モデルの回答、採点結果を収録しています。回答は評価時点の出力であり、誤りや古い情報を含みます。AI あんのの回答はこの実験で生成したもので、本人の発言ではありません。

検索で取得した資料の本文と API 通信ログは公開データから除いています。G Bot の固定資料を使う構成（`frozen`）を新たに実行するときは、先に同じ設問で `prod` を実行して検索結果を保存してください。新たに取得する資料は評価日と異なる場合があります。

AI ナビの[設問第 3 版](eval_navi/cases.json)では、F04「1 兆円を超える」の下限を 1 兆円ちょうどから 1 兆円＋1 円に修正しました。対象は同じ 2 事業で、保存済みの 864 試行を機械判定し直しても合否は変わりませんでした。JSONL は実験当時の記録を残しています。時間の集計は、試行数が偶数の場合に中央 2 件の平均を取るよう修正しました。

G Bot の再集計は Python 3.10 以上の標準ライブラリだけで実行できます。

```bash
python -X utf8 review/gbot_sensitivity.py
```

## 新しい評価の準備

以下の再実行には API 料金が発生する場合があります。モデル別の結果やキャッシュを書き換える処理があるため、保存済みの結果を残す場合は別の作業コピーを使ってください。

```bash
# 1. 本番リポジトリを refs/ に clone（評価に使ったコミット）
git clone https://github.com/team-mirai-volunteer/rs-vis.git refs/rs-vis          && git -C refs/rs-vis checkout 2239068
git clone https://github.com/takahiroanno2024/anno-ai-avatar.git refs/anno-ai-avatar && git -C refs/anno-ai-avatar checkout 783c952
git clone https://github.com/team-mirai/mirai-gbot.git refs/mirai-gbot             && git -C refs/mirai-gbot checkout 4002606

# 2. rs-vis の依存とデータ（AI ナビ・AI 政策評価で使う）
(cd refs/rs-vis && npm ci && bash scripts/decompress-data.sh)

# 3. API キー（.env.example をコピーして記入）
cp -n .env.example .env   # SARASHINA_API_KEY, OPENROUTER_API_KEY
```

Python 3.10 以上（`requests numpy scipy pandas python-dotenv openai mecab-python3 langchain-text-splitters`）、MeCab 用辞書、Node.js 22 以上を使います。

準備後は、以下のコマンドで AI あんのの保存済み 9 構成を API 呼び出しなしで集計できます。

```bash
python -X utf8 eval_anno/anno_rag.py --summary --run-id anno-main
```

## 実行例

`sarashina3-mini` は [公式モデル一覧](https://docs.sarashina.ai/models) で提供終了と案内されています。評価当日の疎通テスト 15 項目にもこのモデルが含まれます。以下の AI あんのの実行例は、同モデルを使う構成 F を除いた 8 構成です。

```bash
run_id="check-$(date +%Y%m%d-%H%M%S)"

# AI 政策評価: 本番の採点スクリプトを接続先だけ差し替えて 30 事業ベンチ → 基準モデルとの一致度
python eval_quality/run_scoring.py sarashina3.2-mini-thinking
python eval_quality/run_scoring.py openai/gpt-6-luna
python eval_quality/run_scoring.py google/gemini-3.5-flash-lite
python eval_quality/run_scoring.py openai/gpt-6.2-astra
python eval_quality/run_scoring.py anthropic/claude-opus-5.5
python eval_quality/compare.py --ref gpt-6.2-astra,claude-opus-5.5   # 2 採点役の平均。空欄を不一致に数えた値（*_厳密）も出す

# AI ナビ: 正解付き 36 問 × 3 回。--recover-toolcalls で括弧の過不足を補う寛容なパーサを使う
bash eval_navi/run.sh --models sarashina3.2-mini-thinking,openai/gpt-6-luna,google/gemini-3.5-flash-lite --reps 3 --run-id "$run_id"
bash eval_navi/run.sh --regrade "results/navi/$run_id.jsonl"
python eval_navi/summarize.py "results/navi/$run_id.regraded.jsonl" --judge --judge-model openai/gpt-6.2-astra,anthropic/claude-opus-5.5

# AI あんのの 8 構成 × 23 問 × 3 回
python eval_anno/anno_rag.py --config A_gemini,B_sarashina,C_sarashina_rerank,D_gen_only,E_retrieval_only,G_luna6,H_flashlite,I_sarashina_llm --reps 3 --run-id "$run_id"

# MIRAI G Bot の行政問題で、本番設定とエージェント型の 2 構成を実行する例
python eval_gbot/run_gbot.py eval_gbot/configs/prod.json --repeat 2 --name "prod-gov-$run_id"
python eval_gbot/run_gbot.py eval_gbot/configs/sarashina_thinking_agentic.json --repeat 2 --name "sarashina_thinking_agentic-gov-$run_id"
# 付属ベンチの出力を追加採点の対象に含める
cp -R refs/mirai-gbot/bench/results/*_*-gov-"$run_id" results/gbot/
python eval_gbot/add_judge.py                                    # 2 つ目の採点役（astra）を足して集計
python eval_gbot/rejudge_prod.py                                 # 本番の回答も「本文が示した出典だけ」で採点し直す
```

## 注意

- 採点役（gpt-6.2-astra / claude-opus-5.5）は正解ではなく基準です。数字は「基準との一致度」として読んでください。
- 既存のプロンプトが採用モデルに有利に働く可能性があります。Sarashina 向けにプロンプトを最適化した場合の性能は測っていません。
- 実行日は 2026-12-01。Sarashina は無償ベータで、モデルや API の挙動は今後変わる可能性があります。
- `eval_gbot/prompt_prod_chat*.md` は mirai-gbot の `app/api/chat/route.ts` を実行して取り出した本番プロンプト（2026-12-01 時点、日付入り）です。
- G Bot の採点スクリプトは `results/gbot/2026*` を対象とします。設問の参考解答には制度改正を反映していないものがあり、採点役には評価日が伝わりません。上の実行例で得られるのは、この条件でのベンチ判定です。

## ライセンス

[GNU Affero General Public License v3.0 or later](LICENSE)。評価対象の rs-vis・mirai-gbot（AGPL-3.0）、
anno-ai-avatar（GPL-3.0）から取り出したプロンプトや処理の再実装を含むため、それに合わせています。
