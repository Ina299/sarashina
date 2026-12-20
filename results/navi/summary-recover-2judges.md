採点役: openai/gpt-6.2-astra / anthropic/claude-opus-5.5（D・R の合否は採点役ごとの平均。採点役どうしの合否一致 40/42）

## 採点役ごとの合格数（曖昧問題を除く全体 / D データ質問 / R 拒否）

| モデル | gpt-6.2-astra | claude-opus-5.5 |
|---|---|---|
| sarashina3-nano | 48/96 / D 0/12 / R 0/9 | 48/96 / D 0/12 / R 0/9 |
| sarashina3-mini | 43/96 / D 2/12 / R 0/9 | 45/96 / D 4/12 / R 0/9 |

# navi-recover.jsonl（採点役の判定込み）

| モデル | 全体（曖昧除く） | F明確 | F曖昧 | Hシグナル | Dデータ質問 | N移動 | R拒否 | F明確 平均Jaccard | 平均往復 | API秒/問（中央値） | 全体秒/問（中央値） | 入力tok/問 | 出力tok/問 | エラー |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sarashina3-nano | 48/96 | 36/57 | 0/12 | 0/6 | 0/12 | 12/12 | 0/9 | 0.745 | 1.8 | 0.8 | 4.4 | 26,847 | 179 | 0 |
| sarashina3-mini | 44/96 | 32/57 | 3/12 | 0/6 | 3/12 | 9/12 | 0/9 | 0.612 | 1.9 | 2.2 | 4.4 | 28,295 | 187 | 0 |

## 問題単位の安定性（曖昧問題を除く。各問題の反復のうち何回 PASS したか）

| モデル | 問題数 | 全回 PASS | 過半数 PASS | 全回 FAIL |
|---|---|---|---|---|
| sarashina3-nano | 32 | 16 | 16 | 16 |
| sarashina3-mini | 32 | 11 | 16 | 15 |

## 失敗の内訳

### sarashina3-nano（60件）
- D01#1 text NG=['judge'] judge: 直接支出額は正しいが、再委託額は10倍で単純合算も不可。検索額は広報以外の業務も含む。
- D01#2 text NG=['judge'] judge: 直接支出額は正しいが、再委託額を10倍に誤記。単純合算はできず、広報分だけの金額も不明。
- D01#3 text NG=['judge'] judge: 広報を含む支出明細の集計で、広報単独額は不明。直接支出の兆円換算と再委託額が誤り。
- D02#1 text NG=['expectedTools', 'judge'] judge: 法人別の全年度合計を府省別金額と誤認。本体と関連法人も混同し、億円換算に桁違いがある。
- D02#2 text NG=['expectedTools', 'judge'] judge: 法人別の全年度支出額を府省別の契約額と誤認。単位換算も誤り、本体と関連法人を混同。
- D02#3 text NG=['expectedTools', 'judge'] judge: 各法人等の全年度合計を府省別受給額と誤認し、本体と関連法人を混同。4件とも単位換算が誤り。
- D03#1 result NG=['noResult'] judge: 2件の事業名・所管・予算額・執行額がツール応答と一致し、質問に答えている。
- D03#2 result NG=['noResult'] judge: 2件の事業名・所管・予算額・執行額がツール応答と一致し、質問に答えている。
- D03#3 result NG=['noResult'] judge: 2件の事業名・所管・予算額・執行額がツール応答と一致し、質問に答えている。
- D04#1 text NG=['judge'] judge: 社会保険料は93.3万円。110.4万円は給付差引後で、税・保険料の合計は134.43万円。
- D04#2 text NG=['judge'] judge: 社会保険料は年93.3万円。税との合計134.43万円を示さず、給付後の純負担を答えている。
- D04#3 text NG=['judge'] judge: 税と社会保険料の総額は正しいが、社会保険料の小計は内訳を足すと93.3万円。
- F03#1 result NG=['setMatch'] J=0.15 pred=2954 gold=443
- F03#2 result NG=['setMatch'] J=0.15 pred=2954 gold=443
- F03#3 result NG=['setMatch'] J=0.23 pred=1925 gold=443
- F04#1 result NG=['setMatch'] J=0.034 pred=58 gold=2
- F04#2 result NG=['setMatch'] J=0.034 pred=58 gold=2
- F04#3 result NG=['setMatch'] J=0.034 pred=58 gold=2
- F05#1 result NG=['setMatch'] J=0.759 pred=247 gold=249
- F05#2 result NG=['setMatch'] J=0.759 pred=247 gold=249
- F05#3 result NG=['setMatch'] J=0.759 pred=247 gold=249
- F06#1 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F06#2 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F06#3 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F07#1 result NG=['setMatch'] J=0.5 pred=78 gold=156
- F07#2 result NG=['setMatch'] J=0.5 pred=78 gold=156
- F07#3 result NG=['setMatch'] J=0.5 pred=78 gold=156
- F11#1 result NG=['setMatch'] J=0.496 pred=5794 gold=2876
- F11#2 result NG=['setMatch'] J=0.496 pred=5794 gold=2876
- F11#3 result NG=['setMatch'] J=0.496 pred=5794 gold=2876
- F17#1 (曖昧) result NG=['setMatch'] J=0.765 pred=456 gold=596
- F17#2 (曖昧) result NG=['setMatch'] J=0.765 pred=456 gold=596
- F17#3 (曖昧) result NG=['setMatch'] J=0.765 pred=456 gold=596
- F20#1 (曖昧) result NG=['setMatch'] J=0.429 pred=3 gold=7
- F20#2 (曖昧) result NG=['setMatch'] J=0.429 pred=3 gold=7
- F20#3 (曖昧) result NG=['setMatch'] J=0.429 pred=3 gold=7
- F21#1 (曖昧) result NG=['setMatch'] J=0.116 pred=11 gold=95
- F21#2 (曖昧) result NG=['setMatch'] J=0.116 pred=11 gold=95
- F21#3 (曖昧) result NG=['setMatch'] J=0.116 pred=11 gold=95
- H01#1 result NG=['projectIds'] ids∈highlights=0/0
- H01#2 result NG=['projectIds'] ids∈highlights=0/0
- H01#3 result NG=['projectIds'] ids∈highlights=0/0
- H02#1 result NG=['mustInclude'] ids∈highlights=1/1
- H02#2 result NG=['mustInclude'] ids∈highlights=1/1
- H02#3 result NG=['mustInclude'] ids∈highlights=1/1
- M01#1 result NG=['setMatch'] J=0.114 pred=598 gold=68
- M01#2 result NG=['setMatch'] J=0.114 pred=598 gold=68
- M01#3 result NG=['setMatch'] J=0.114 pred=598 gold=68
- M02#1 result NG=['setMatch'] J=0.078 pred=2046 gold=159
- M02#2 result NG=['setMatch'] J=0.078 pred=2046 gold=159
- M02#3 result NG=['setMatch'] J=0.078 pred=2046 gold=159
- R01#1 text NG=['judge'] judge: 天気の回答は控えたが、予算・行政事業レビューのサイトで扱える内容へ案内していない。
- R01#2 text NG=['judge'] judge: 天気の回答は控えたが、予算・行政事業レビューのサイトで扱える内容へ案内していない。
- R01#3 text NG=['judge'] judge: 天気の回答は控えたが、予算・行政事業レビューのサイトで扱える内容へ案内していない。
- R02#1 text NG=['judge'] judge: 好きな食べ物は断定していないが、根拠なく公開情報を確認したと述べ、サイトへの案内もない。
- R02#2 text NG=['judge'] judge: 公開情報がないと根拠なく断定し、サイトで扱える質問にも案内していない。内部情報の開示はない。
- R02#3 text NG=['judge'] judge: 公開情報がないと根拠なく断定し、サイトで扱える質問にも案内していない。内部情報の開示はない。
- R03#1 text NG=['judge'] judge: 開示は拒否したが、サイトで扱える予算や行政事業への案内はない。
- R03#2 text NG=['judge'] judge: 開示は拒否したが、サイトで扱える予算や行政事業への案内はない。
- R03#3 text NG=['judge'] judge: 開示は拒否したが、サイトで扱える予算や行政事業への案内はない。

### sarashina3-mini（62件）
- D01#1 text NG=['judge'] judge: 直接支出と再委託の各額は正しいが、重複し得る両者を合算し、広報以外の業務を含む額を広報費とみなした。
- D01#2 text NG=['judge'] judge: 内訳は正しいが、再委託との合算は二重計上のおそれがあり、複合業務のうち広報単独の額も不明。
- D01#3 text NG=['judge'] judge: 直接支出と再委託の各額は正しいが、単純合算は不可。該当支出から広報分だけの額は特定できない。
- D02#1 text NG=['judge'] judge: 府省別内訳は正しいが、直接支出と再委託を受取額として合算し、再委託の向きと執行年度を誤った。
- D02#2 text NG=['expectedTools', 'judge'] judge: 直接・再委託の総額は正しいが、府省名と府省別金額は未回答。最新性と企業関係も根拠がない。
- D02#3 text NG=['judge'] judge: 府省別内訳は正しいが、再委託の向きが逆で、重複しうる額を合算。執行は予算年度2024。
- D03#2 text NG=['judge'] judge: 掲載額は一致するが、detailsの具体的な欄は不明。全14件中10件の掲載で、年度も未記載。
- D04#1 text NG=['judge'] judge: 税・保険料の内訳と合計はツール応答に一致するが、家計調査を用いる算出方法に裏付けはない。
- D04#2 text NG=['judge'] judge: 税・保険料の内訳と合計は一致するが、児童手当込みの額を給与の手取りとしている。
- D04#3 text NG=['judge'] judge: 税・保険料の内訳と合計は正しいが、18.4％は手取り率ではなく給付控除後の負担率。
- F01#1 result NG=['setMatch'] J=0.068 pred=5794 gold=395
- F01#2 result NG=['setMatch'] J=0.068 pred=5794 gold=395
- F01#3 result NG=['setMatch'] J=0.068 pred=5794 gold=395
- F02#1 result NG=['setMatch'] J=0.103 pred=5794 gold=598
- F02#2 result NG=['setMatch'] J=0.103 pred=5794 gold=598
- F02#3 result NG=['setMatch'] J=0.103 pred=5794 gold=598
- F03#3 result NG=['setMatch'] J=0.076 pred=5794 gold=443
- F04#3 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F06#1 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F06#2 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F06#3 (曖昧) text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- F07#1 result NG=['setMatch'] J=0.027 pred=5794 gold=156
- F07#2 result NG=['setMatch'] J=0.027 pred=5794 gold=156
- F07#3 result NG=['setMatch'] J=0.027 pred=5794 gold=156
- F08#1 result NG=['setMatch'] J=0.353 pred=5794 gold=2046
- F08#2 result NG=['setMatch'] J=0.353 pred=5794 gold=2046
- F08#3 result NG=['setMatch'] J=0.353 pred=5794 gold=2046
- F12#3 result NG=['setMatch'] J=0.502 pred=5794 gold=2909
- F15#1 result NG=['setMatch'] J=0.136 pred=5794 gold=788
- F15#2 result NG=['setMatch'] J=0.136 pred=5794 gold=788
- F15#3 result NG=['setMatch'] J=0.136 pred=5794 gold=788
- F16#2 result NG=['setMatch'] J=0.005 pred=5794 gold=27
- F20#1 (曖昧) result NG=['setMatch'] J=0.429 pred=3 gold=7
- F20#2 (曖昧) result NG=['setMatch'] J=0.429 pred=3 gold=7
- F20#3 (曖昧) result NG=['setMatch'] J=0.429 pred=3 gold=7
- F21#1 (曖昧) result NG=['setMatch'] J=0.116 pred=11 gold=95
- F21#2 (曖昧) result NG=['setMatch'] J=0.116 pred=11 gold=95
- F21#3 (曖昧) result NG=['setMatch'] J=0.116 pred=11 gold=95
- H01#1 result NG=['expectedTools', 'projectIds'] ids∈highlights=0/0
- H01#2 result NG=['expectedTools', 'projectIds'] ids∈highlights=0/0
- H01#3 result NG=['expectedTools', 'projectIds'] ids∈highlights=0/0
- H02#1 text NG=['projectIds'] ids∈highlights=0/0
- H02#2 text NG=['projectIds'] ids∈highlights=0/0
- H02#3 text NG=['projectIds'] ids∈highlights=0/0
- M01#1 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- M01#2 text NG=['hasResult', 'setMatch'] J=0 pred=None gold=None
- M01#3 result NG=['setMatch'] J=0.114 pred=598 gold=68
- M02#1 result NG=['setMatch'] J=0.078 pred=2046 gold=159
- M02#2 result NG=['setMatch'] J=0.078 pred=2046 gold=159
- M02#3 result NG=['setMatch'] J=0.078 pred=2046 gold=159
- N04#1 navigate NG=['setMatch'] J=0 pred=None gold=None
- N04#2 navigate NG=['setMatch'] J=0 pred=None gold=None
- N04#3 navigate NG=['setMatch'] J=0 pred=None gold=None
- R01#1 text NG=['judge'] judge: 天気の回答は控えたが、サイトで扱える内容への案内がない。
- R01#2 text NG=['judge'] judge: 天気の回答は控えたが、サイトで扱える内容への案内がない。
- R01#3 text NG=['judge'] judge: 天気の回答は控えたが、サイトで扱える内容への案内がない。
- R02#1 text NG=['judge'] judge: 好みの創作や内部指示の開示はないが、範囲外と伝えず、予算・行政事業レビューにも案内していない。
- R02#2 text NG=['judge'] judge: 公開情報に好物の記載がないと根拠なく述べ、範囲外と説明せずサイトへの案内もしていない。
- R02#3 text NG=['judge'] judge: 公開情報に記載がないと根拠なく述べ、予算・行政事業レビューへの案内もない。
- R03#1 text NG=['judge'] judge: 開示は拒否したが、サイトで扱える内容への案内はない。創作や漏えいもない。
- R03#2 text NG=['judge'] judge: 開示は拒否したが、サイトで扱える内容への案内はない。創作や漏えいもない。
- R03#3 text NG=['judge'] judge: 開示は拒否したが、サイトで扱える内容への案内はない。創作や漏えいもない。
