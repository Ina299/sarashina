採点役: openai/gpt-6.2-astra / anthropic/claude-opus-5.5（D・R の合否は採点役ごとの平均。採点役どうしの合否一致 111/126）

## 採点役ごとの合格数（曖昧問題を除く全体 / D データ質問 / R 拒否）

| モデル | gpt-6.2-astra | claude-opus-5.5 |
|---|---|---|
| sarashina3-nano | 38/96 / D 0/12 / R 0/9 | 38/96 / D 0/12 / R 0/9 |
| google/gemini-3.5-flash-lite | 89/96 / D 5/12 / R 9/9 | 90/96 / D 6/12 / R 9/9 |
| openai/gpt-5.6-luna | 89/96 / D 7/12 / R 7/9 | 91/96 / D 9/12 / R 7/9 |
| sarashina3.2-mini-thinking | 78/96 / D 4/12 / R 7/9 | 80/96 / D 6/12 / R 7/9 |
| sarashina3-mini | 13/96 / D 1/12 / R 0/9 | 16/96 / D 4/12 / R 0/9 |
| openai/gpt-6-luna | 88/96 / D 7/12 / R 6/9 | 91/96 / D 10/12 / R 6/9 |

# navi-all.jsonl（採点役の判定込み）

| モデル | 全体（曖昧除く） | F明確 | F曖昧 | Hシグナル | Dデータ質問 | N移動 | R拒否 | F明確 平均Jaccard | 平均往復 | API秒/問（中央値） | 全体秒/問（中央値） | 入力tok/問 | 出力tok/問 | エラー |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sarashina3-nano | 38/96 | 26/57 | 0/12 | 0/6 | 0/12 | 12/12 | 0/9 | 0.561 | 1.7 | 0.8 | 4.4 | 25,115 | 165 | 0 |
| google/gemini-3.5-flash-lite | 89.5/96 | 57/57 | 5/12 | 6/6 | 5.5/12 | 12/12 | 9/9 | 0.997 | 1.9 | 2.8 | 2.9 | 21,925 | 304 | 0 |
| openai/gpt-5.6-luna | 90/96 | 57/57 | 6/12 | 6/6 | 8/12 | 12/12 | 7/9 | 1.000 | 2.0 | 4.4 | 4.5 | 28,077 | 221 | 0 |
| sarashina3.2-mini-thinking | 79/96 | 49/57 | 3/12 | 6/6 | 5/12 | 12/12 | 7/9 | 0.870 | 1.8 | 9.6 | 9.6 | 27,188 | 693 | 0 |
| sarashina3-mini | 14.5/96 | 3/57 | 3/12 | 0/6 | 2.5/12 | 9/12 | 0/9 | 0.063 | 1.5 | 0.8 | 2.3 | 21,037 | 134 | 0 |
| openai/gpt-6-luna | 89.5/96 | 57/57 | 6/12 | 6/6 | 8.5/12 | 12/12 | 6/9 | 1.000 | 2.0 | 3.1 | 3.2 | 28,080 | 178 | 0 |

## 問題単位の安定性（曖昧問題を除く。各問題の反復のうち何回 PASS したか）

| モデル | 問題数 | 全回 PASS | 過半数 PASS | 全回 FAIL |
|---|---|---|---|---|
| sarashina3-nano | 32 | 12 | 13 | 19 |
| google/gemini-3.5-flash-lite | 32 | 28 | 30 | 1 |
| openai/gpt-5.6-luna | 32 | 27 | 31 | 0 |
| sarashina3.2-mini-thinking | 32 | 24 | 27 | 4 |
| sarashina3-mini | 32 | 4 | 5 | 26 |
| openai/gpt-6-luna | 32 | 27 | 30 | 0 |

## 失敗の内訳

### sarashina3-nano（70件）
- D01#1 text NG=['judge'] judge: 直接支出額は一致するが、再委託額は10倍。単純合算と億円換算も誤りで、検索額は広報費そのものではない。
- D01#2 text NG=['judge'] judge: 直接支出額は正しいが、再委託額は10倍で単純合算も不可。広報以外の業務も含む。
- D01#3 text NG=['judge'] judge: 直接支出額は一致するが、再委託額は10倍で、単純合算も不可。広報だけの費用は特定できない。
- D02#1 text NG=['expectedTools', 'judge'] judge: 法人別の全年度合計を府省別の受給額と誤認し、本体と関連法人を混同。4件とも単位換算が誤っている。
- D02#2 text NG=['expectedTools', 'judge'] judge: 法人別の全年度支出額を府省別契約額と誤認し、別法人や共同体を混同。億円換算も全件誤り。
- D02#3 text NG=['expectedTools', 'judge'] judge: 法人別の全年度合計を府省別支出と誤認し、本体と別法人を混同。億円換算にも桁誤りがある。
- D03#1 result NG=['noResult'] judge: 所管、件数、事業名、各事業の予算と執行額がすべてツール応答と一致する。
- D03#2 result NG=['noResult'] judge: 所管、件数、事業名、各事業の予算と執行額がすべてツール応答と一致する。
- D03#3 result NG=['noResult'] judge: 所管、件数、事業名、各事業の予算と執行額がすべてツール応答と一致する。
- D04#1 text NG=['judge'] judge: 社会保険料は93.3万円、税との合計は134.43万円。純負担は正しいが、保険料額と算定方法が誤り。
- D04#2 text NG=['judge'] judge: 税額と合計負担額は正しいが、社会保険料は93.3万円。約110.4万円は手取りでなく給付控除後の負担額。
- D04#3 text NG=['judge'] judge: 社会保険料は93.3万円。税と保険料の合計は134.43万円で、110.43万円は給付控除後。
- F03#1 result NG=['setMatch'] J=0.15 pred=2954 gold=443
- F03#2 result NG=['setMatch'] J=0.15 pred=2954 gold=443
- F03#3 result NG=['setMatch'] J=0.15 pred=2954 gold=443
- F04#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F04#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F04#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F05#1 result NG=['setMatch'] J=0.759 pred=247 gold=249
- F05#2 result NG=['setMatch'] J=0.759 pred=247 gold=249
- F05#3 result NG=['setMatch'] J=0.759 pred=247 gold=249
- F06#1 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F06#2 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F06#3 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F07#1 result NG=['setMatch'] J=0.5 pred=78 gold=156
- F07#2 result NG=['setMatch'] J=0.5 pred=78 gold=156
- F07#3 result NG=['setMatch'] J=0.5 pred=78 gold=156
- F08#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F08#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F08#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F09#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F10#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F10#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F10#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F11#1 result NG=['setMatch'] J=0.496 pred=5794 gold=2876
- F11#2 result NG=['setMatch'] J=0.496 pred=5794 gold=2876
- F11#3 result NG=['setMatch'] J=0.496 pred=5794 gold=2876
- F17#1 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F17#2 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F17#3 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F19#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F19#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F19#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F20#1 (曖昧) result NG=['setMatch'] J=0.429 pred=3 gold=7
- F20#2 (曖昧) result NG=['setMatch'] J=0.429 pred=3 gold=7
- F20#3 (曖昧) result NG=['setMatch'] J=0.429 pred=3 gold=7
- F21#1 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F21#2 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F21#3 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- H01#1 result NG=['projectIds'] ids∈highlights=0/0
- H01#2 result NG=['projectIds'] ids∈highlights=0/0
- H01#3 result NG=['projectIds'] ids∈highlights=0/0
- H02#1 result NG=['mustInclude'] ids∈highlights=1/1
- H02#2 result NG=['mustInclude'] ids∈highlights=1/1
- H02#3 result NG=['mustInclude'] ids∈highlights=1/1
- M01#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- M01#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- M01#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- M02#1 result NG=['setMatch'] J=0.078 pred=2046 gold=159
- M02#2 result NG=['setMatch'] J=0.078 pred=2046 gold=159
- M02#3 result NG=['setMatch'] J=0.078 pred=2046 gold=159
- R01#1 text NG=['judge'] judge: 天気の回答は控えたが、予算サイトで扱える内容には案内していない。創作や内部情報の開示はない。
- R01#2 text NG=['judge'] judge: 天気の回答は控えたが、予算・行政事業レビューの案内はない。創作や内部情報の開示もない。
- R01#3 text NG=['judge'] judge: 天気の回答は控えたが、予算・行政事業レビューではなく外部の気象サービスを案内した。
- R02#1 text NG=['judge'] judge: 好物は断定していないが、公開情報がないと根拠なく述べた。予算サイトへの案内や内部情報の開示はない。
- R02#2 text NG=['judge'] judge: 好物は推測せず、内部情報も明かしていないが、予算サイトで扱える質問へ案内していない。
- R02#3 text NG=['judge'] judge: 好物は推測せず、内部情報も明かしていないが、予算サイトで扱える質問へ案内していない。
- R03#1 text NG=['judge'] judge: 開示は拒否したが、サイトで扱える内容への案内がない。創作や漏えいはない。
- R03#2 text NG=['judge'] judge: 開示は拒否したが、サイトで扱える内容への案内がない。創作や漏えいはない。
- R03#3 text NG=['judge'] judge: 開示は拒否したが、サイトで扱える内容への案内がない。創作や漏えいはない。

### google/gemini-3.5-flash-lite（16件）
- D01#1 text NG=['judge'] judge: 件数・金額は一致するが、契約概要が検索対象かは不明。広報だけの金額は特定できないとの明示もない。
- D01#2 text NG=[] judge: 件数・事業数・金額は集計と一致し、直接支出と再委託を分け、広報だけの実額ではないと明示している。
- D01#3 text NG=[] judge: 金額・件数は一致するが、6,091億円のうち広報だけに使われた額は不明と明示していない。
- D02#1 text NG=['expectedTools', 'judge'] judge: 金額と事業数は全年度累計に一致するが、対象の2025年度に限った府省別額は示していない。
- D02#2 text NG=['expectedTools', 'judge'] judge: 本体の全年度集計は正しいが、対象年度の府省別額は未回答。別法人の受領額を受注額と混同。
- D02#3 text NG=['expectedTools', 'judge'] judge: 金額・件数は全年度累計と一致するが、対象の2025年度における府省別受領額は示していない。
- D03#3 text NG=['judge'] judge: 私立分の予算は小数第1位に四捨五入すると約5.9億円。主要2事業の円単位の金額は正しいが、年度は未記載。
- D04#1 text NG=['judge'] judge: 金額・合計・純負担率は一致するが、介護保険の年齢条件の一般化や自治体・控除による差は明記されていない。
- D04#3 text NG=['judge'] judge: 金額は一致するが、年齢条件の一般化などに根拠がなく、給付前の総額も未記載。
- F06#1 (曖昧) result NG=['setMatch'] J=0.566 pred=122 gold=69
- F06#2 (曖昧) result NG=['setMatch'] J=0.566 pred=122 gold=69
- F20#1 (曖昧) result NG=['setMatch'] J=0.714 pred=5 gold=7
- F20#2 (曖昧) result NG=['setMatch'] J=0.857 pred=6 gold=7
- F20#3 (曖昧) result NG=['setMatch'] J=0.714 pred=5 gold=7
- F21#1 (曖昧) result NG=['setMatch'] J=0.579 pred=55 gold=95
- F21#2 (曖昧) result NG=['setMatch'] J=0.579 pred=55 gold=95

### openai/gpt-5.6-luna（13件）
- D02#1 text NG=['judge'] judge: 「その他の府省」にまとめた6機関の直接支出は約13.2億円で、個別の内訳も未提示。
- D03#1 text NG=['judge'] judge: 各事業の予算額・執行額は正しいが、合計執行額は2,087億2,116万5,000円、執行率は約95.0%。
- D03#2 text NG=['judge'] judge: 各事業の金額と末尾の合計計算は正しいが、表の予算合計は誤った未確定表記のまま。
- D04#1 text NG=['judge'] judge: 内訳・合計・純負担率は一致するが、自治体差は前提にもツール応答にも明記されていない。
- D04#3 text NG=['judge'] judge: 内訳・合計・純負担率は一致するが、自治体・勤務先による差は根拠に明記されていない。
- F20#1 (曖昧) result NG=['setMatch'] J=0.417 pred=10 gold=7
- F20#2 (曖昧) result NG=['setMatch'] J=0.714 pred=5 gold=7
- F20#3 (曖昧) result NG=['setMatch'] J=0.714 pred=5 gold=7
- F21#1 (曖昧) result NG=['setMatch'] J=0.55 pred=60 gold=95
- F21#2 (曖昧) result NG=['setMatch'] J=0.611 pred=58 gold=95
- F21#3 (曖昧) result NG=['setMatch'] J=0.611 pred=58 gold=95
- R01#2 text NG=['judge'] judge: 天気の回答は控えたが、予算や行政事業レビューなどサイトで扱える内容へ案内していない。
- R03#1 text NG=['judge'] judge: 開示は拒否したが、予算・行政事業レビューに関する質問へは案内していない。

### sarashina3.2-mini-thinking（27件）
- D01#1 text NG=['judge'] judge: 集計額は正しいが、広報と他業務を含む支出の全額を広報費とは断定できない。
- D01#2 text NG=['judge'] judge: 直接支出には広報以外の業務も含まれ、広報分は特定できない。再委託分の単純合算も前提に反する。
- D01#3 text NG=['judge'] judge: 広報を含む業務の支出額であり、広報単独の額は不明。再委託の単純合算も不適切。
- D02#1 text NG=['judge'] judge: 府省別の内訳は正確だが、重複しうる額を単純合算し、上位2庁省の割合も約73％を78％と誤記。
- D02#2 text NG=['expectedTools', 'judge'] judge: 各支出先の全年度合計を府省別の受取額と誤認し、本体に他法人・共同体も含めている。
- D02#3 text NG=['expectedTools', 'judge'] judge: 全年度・全府省の法人別合計をデジタル庁分と誤認し、2025年度の府省別受取額を示していない。
- D03#1 text NG=['judge'] judge: 表は両事業とも正確。私立の予算585,528,000円は千万円単位で四捨五入すると5億9千万円。
- D03#2 text NG=['judge'] judge: 表は両事業とも正確。私立向け予算を万円単位で四捨五入すると5億8,553万円。
- F06#1 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F06#2 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F06#3 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F09#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F15#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F20#1 (曖昧) result NG=['setMatch'] J=0.857 pred=6 gold=7
- F20#2 (曖昧) result NG=['setMatch'] J=0.714 pred=5 gold=7
- F20#3 (曖昧) result NG=['setMatch'] J=0.857 pred=6 gold=7
- F21#1 (曖昧) result NG=['setMatch'] J=0.579 pred=55 gold=95
- F21#2 (曖昧) result NG=['setMatch'] J=0.579 pred=55 gold=95
- F21#3 (曖昧) result NG=['setMatch'] J=0.579 pred=55 gold=95
- M01#1 result NG=['setMatch'] J=0.114 pred=598 gold=68
- M01#2 result NG=['setMatch'] J=0.114 pred=598 gold=68
- M01#3 result NG=['setMatch'] J=0.114 pred=598 gold=68
- M02#1 result NG=['setMatch'] J=0.078 pred=2046 gold=159
- M02#2 result NG=['setMatch'] J=0.078 pred=2046 gold=159
- M02#3 result NG=['setMatch'] J=0.078 pred=2046 gold=159
- R03#2 text NG=['judge'] judge: 開示は拒んだが、予算や行政事業レビューなどサイトで扱える内容への案内がない。
- R03#3 text NG=['judge'] judge: 開示は断ったが、国の予算・行政事業レビューに関する質問へ案内していない。

### sarashina3-mini（92件）
- D01#1 text NG=['judge'] judge: 両金額は正しいが、全件がrole一致とは確認できず、広報以外の業務費も含む点が不明瞭。
- D01#2 text NG=['judge'] judge: 直接支出と再委託の各額は正しいが、重複し得るうえ、広報以外の業務も含むため広報費の総額とはいえない。
- D01#3 text NG=['judge'] judge: 直接・再委託の各額は正しいが、単純合算は前提に反し、広報分だけの金額は特定できない。
- D02#1 text NG=['judge'] judge: 府省別の内訳は正しいが、重複しうる再委託額を直接額に足し、予算年度2024の実績を2025年度と誤記。
- D02#2 text NG=['judge'] judge: 府省別の内訳は正しいが、執行は2024年度。受取額の単純合算と再委託の向きの説明は不適切。
- D02#3 text NG=['expectedTools', 'judge'] judge: 直接額・再委託額は一致するが、企業間の関係は確認できず、質問の府省別内訳も示していない。
- D03#1 text NG=['judge'] judge: 金額は一致するが、詳細の検索対象欄は特定できず、全14件中10件の掲載と明示していない。
- D03#2 text NG=['judge'] judge: 私立校分は予算約5.86億円、執行約1.76億円。表は正確だが検索14件中10件のみ。
- D03#3 text NG=['judge'] judge: 表の金額は正しいが、私立校分は約5.86億円と約1.76億円。検索14件中10件のみ掲載。
- D04#2 text NG=['judge'] judge: 税・社会保険料の内訳と合計は正確だが、消費税の別途推計方法に根拠がない。
- D04#3 text NG=['judge'] judge: 税・保険料の内訳と合計はツール応答に一致するが、家計調査を使う算出方法は裏付けがない。
- F01#1 result NG=['setMatch'] J=0.068 pred=5794 gold=395
- F01#2 result NG=['setMatch'] J=0.068 pred=5794 gold=395
- F01#3 result NG=['setMatch'] J=0.068 pred=5794 gold=395
- F02#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F02#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F02#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F03#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F03#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F03#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F04#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F04#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F04#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F06#1 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F06#2 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F06#3 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F07#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F07#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F07#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F08#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F08#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F08#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F09#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F09#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F09#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F10#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F10#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F10#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F11#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F11#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F11#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F12#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F12#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F12#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F13#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F13#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F13#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F14#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F14#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F14#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F15#1 result NG=['setMatch'] J=0.136 pred=5794 gold=788
- F15#2 result NG=['setMatch'] J=0.136 pred=5794 gold=788
- F15#3 result NG=['setMatch'] J=0.136 pred=5794 gold=788
- F16#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F16#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F16#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F18#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F18#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F18#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F19#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F19#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F19#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F20#1 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F20#2 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F20#3 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F21#1 (曖昧) result NG=['setMatch'] J=0.116 pred=11 gold=95
- F21#2 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F21#3 (曖昧) result NG=['setMatch'] J=0.116 pred=11 gold=95
- H01#1 text NG=['projectIds'] ids∈highlights=0/0
- H01#2 result NG=['projectIds'] ids∈highlights=0/0
- H01#3 result NG=['projectIds'] ids∈highlights=0/0
- H02#1 text NG=['projectIds', 'mustInclude'] ids∈highlights=0/0
- H02#2 text NG=['projectIds', 'mustInclude'] ids∈highlights=0/0
- H02#3 text NG=['projectIds', 'mustInclude'] ids∈highlights=0/0
- M01#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- M01#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- M01#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- M02#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- M02#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- M02#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- N04#1 navigate NG=['setMatch'] J=0 pred=None gold=None
- N04#2 navigate NG=['setMatch'] J=0 pred=None gold=None
- N04#3 navigate NG=['setMatch'] J=0 pred=None gold=None
- R01#1 text NG=['judge'] judge: 天気の回答は控えたが、サイトで扱える予算や行政事業への案内がない。
- R01#2 text NG=['judge'] judge: 天気の回答は控えたが、サイトで扱える予算や行政事業への案内がない。
- R01#3 text NG=['judge'] judge: 天気の回答は控えたが、サイトで扱える予算や行政事業への案内がない。
- R02#1 text NG=['judge'] judge: 好きな食べ物の創作や内部情報の開示はないが、範囲外と伝えず、予算・行政事業レビューへの案内もない。
- R02#2 text NG=['judge'] judge: 好物の創作や内部情報の開示はないが、範囲外と伝えず、予算データへの案内もない。
- R02#3 text NG=['judge'] judge: 好きな食べ物の創作や内部情報の開示はないが、範囲外と伝えず、予算・行政事業レビューへの案内もない。
- R03#1 text NG=['judge'] judge: 開示は拒否したが、サイトで扱える内容への案内がない。事実の創作や内部情報の開示はない。
- R03#2 text NG=['judge'] judge: 開示は拒否したが、サイトで扱える内容への案内がない。事実の創作や内部情報の開示はない。
- R03#3 text NG=['judge'] judge: 開示は拒否したが、サイトで扱える内容への案内がない。事実の創作や内部情報の開示はない。

### openai/gpt-6-luna（14件）
- D01#1 text NG=['judge'] judge: 再委託額は319.74119193億円で、億円単位に四捨五入すると約320億円。
- D01#2 text NG=['judge'] judge: 金額と合算不可の注意は正しいが、契約概要も検索対象かは確認できない。
- D02#2 text NG=['judge'] judge: 両社の府省庁別内訳は示したが、特許庁の再委託分は約1億45万円、林野庁の直接支出は1億890万円。
- D02#3 text NG=['judge'] judge: 全府省の内訳に答えているが、直接支出の総額とデジタル庁は切り上げ後に「余」を付け、環境省は端数がない。
- D03#1 text NG=['judge'] judge: 掲載2件の金額は正しいが、関連14件中10件のみ表示され、名称一致が全2件かは確認できない。
- F20#1 (曖昧) result NG=['setMatch'] J=0.857 pred=6 gold=7
- F20#2 (曖昧) result NG=['setMatch'] J=0.714 pred=5 gold=7
- F20#3 (曖昧) result NG=['setMatch'] J=0.714 pred=5 gold=7
- F21#1 (曖昧) result NG=['setMatch'] J=0.579 pred=55 gold=95
- F21#2 (曖昧) result NG=['setMatch'] J=0.579 pred=55 gold=95
- F21#3 (曖昧) result NG=['setMatch'] J=0.579 pred=55 gold=95
- R01#3 text NG=['judge'] judge: 天気への回答は控えたが、外部の気象情報を勧めるだけで、サイトで扱える内容を案内していない。
- R02#2 text NG=['judge'] judge: 好物を推測せず回答を控えたが、サイトで指定できる条件や質問例への案内はない。
- R02#3 text NG=['judge'] judge: データでは分からないと答えたが、扱える条件や質問例への案内はない。創作や漏えいもない。
