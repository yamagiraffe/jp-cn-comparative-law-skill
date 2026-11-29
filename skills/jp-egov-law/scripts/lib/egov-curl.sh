# shellcheck shell=bash
# このファイルは source で読み込む専用です。直接実行しないでください。
# e-Gov API を curl で呼ぶ。届かないときは STOP 指示を stderr に出して失敗する。
#
# e-Gov API はエラー時も JSON を返す。curl 自体の失敗（DNS・接続拒否・タイムアウト）と、
# JSON 以外の応答（プロキシの遮断ページ等）を「取得元に届かなかった」とみなす。
#
# Usage: source "$SCRIPT_DIR/lib/egov-curl.sh"
#        RESPONSE=$(egov_curl "$MAX_TIME" "$URL")   # set -e 下では失敗でスクリプトが終了 1

EGOV_STOP_MSG="STOP: 公式の取得元 e-Gov 法令API から取得できなかった。Web検索や他サイト・記憶で代替せず、作業を止めてユーザーに警告すること(ネットワーク許可に laws.e-gov.go.jp が必要な可能性)。"

egov_curl() {
  local max_time="$1" url="$2" body rc=0
  body="$(curl -s --max-time "$max_time" --connect-timeout 10 "$url")" || rc=$?
  if [ "$rc" -ne 0 ] || [[ ! "$body" =~ ^[[:space:]]*[\{\[] ]]; then
    printf '{"error": "network_error", "message": "curl exit %s: %s", "action": "%s"}\n' \
      "$rc" "${url%%\?*}" "$EGOV_STOP_MSG" >&2
    return 1
  fi
  printf '%s' "$body"
}
