#!/bin/bash
# AI ナビのベンチを rs-vis の中で実行する（@/ エイリアスとデータローダをそのまま使うため）。
# 使い方は eval_navi/navi-bench.ts の先頭コメントを参照。
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
RS="$ROOT/refs/rs-vis"
cp "$ROOT/eval_navi/navi-bench.ts" "$RS/scripts/_sarashina-navi-bench.ts"
cd "$RS"
SARASHINA_EVAL_ROOT="$ROOT" npx tsx scripts/_sarashina-navi-bench.ts "$@"
