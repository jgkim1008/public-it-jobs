#!/usr/bin/env bash
# 국내 공공 사이트 공고(해외 IP 차단)를 이 Mac에서 매일 수집하도록 LaunchAgent를 설치한다.
# 수집은 작업 사본을 강제로 원격과 맞추므로, 개발용 폴더가 아닌 전용 clone(~/.public-it-jobs/repo)에서 돈다.
# 제거: launchctl bootout gui/$(id -u)/com.jgkim1008.public-it-jobs.local && rm ~/Library/LaunchAgents/com.jgkim1008.public-it-jobs.local.plist
set -euo pipefail
LABEL="com.jgkim1008.public-it-jobs.local"
REMOTE="https://github.com/jgkim1008/public-it-jobs.git"
REPO="$HOME/.public-it-jobs/repo"
LOG="$HOME/Library/Logs/public-it-jobs.log"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
PYTHON="${PYTHON:-python3.12}"
SRC="$(cd "$(dirname "$0")" && pwd)"

if [ -d "$REPO/.git" ]; then
  git -C "$REPO" fetch -q origin main && git -C "$REPO" reset -q --hard origin/main
else
  mkdir -p "$(dirname "$REPO")"
  git clone -q "$REMOTE" "$REPO"
fi
[ -x "$REPO/.venv/bin/python" ] || "$PYTHON" -m venv "$REPO/.venv"
"$REPO/.venv/bin/pip" install -q -e "$REPO"

mkdir -p "$(dirname "$PLIST")" "$(dirname "$LOG")"
sed -e "s#__LABEL__#$LABEL#g" -e "s#__REPO__#$REPO#g" -e "s#__LOG__#$LOG#g" "$SRC/local.plist.template" > "$PLIST"
plutil -lint "$PLIST" >/dev/null

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "설치 완료: $LABEL (1시간마다 확인, 14시 이후 하루 한 번 수집, 로그 $LOG)"
