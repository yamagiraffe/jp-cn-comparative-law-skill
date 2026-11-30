#!/usr/bin/env bash
# 労働法の固定データ(tests/fixtures/labor)を作業フォルダに置く。データは複製しない。
set -eu
FIX="$(cd "$(dirname "$0")/../../tests/fixtures/labor" && pwd)"
cp "$FIX/jp/419AC0000000128.json" ./rokei.json
cp "$FIX/cn/中华人民共和国劳动合同法_2012-12-28.json" ./laodong_hetong.json
