#!/usr/bin/env bash
# 依頼文テスト共通: リポジトリの固定データ(tests/fixtures)を作業フォルダに置く。データは複製しない。
set -eu
FIX="$(cd "$(dirname "$0")/../../../tests/fixtures/env-law" && pwd)"
cp "$FIX/jp/405AC0000000091.json" ./kankyo_kihon.json
cp "$FIX/cn/中华人民共和国生态环境法典_2026-03-12.json" ./shengtai_fadian.json
