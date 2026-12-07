#!/usr/bin/env bash
# 수집 → data/jobs.json 커밋 → push. 원격이 그사이 바뀌어 push가 실패하면 최신 상태에서 다시 수집한다.
# 작업 사본을 origin/main으로 강제로 맞추므로(reset --hard) 수집 전용 clone에서만 실행할 것.
# 사용법: scripts/collect_and_push.sh PYTHON [collector 인자...]
#   예) scripts/collect_and_push.sh python --skip gosi_local
set -u
cd "$(dirname "$0")/.."
PY="$1"; shift
echo "=== $(TZ=Asia/Seoul date '+%F %T') 수집 시작 ($*)"
for attempt in 1 2 3; do
  if ! { git fetch -q origin main && git reset -q --hard origin/main; }; then
    echo "git fetch 실패 (시도 $attempt)"; sleep 5; continue
  fi
  "$PY" -m collector.main "$@"; code=$?
  git add data/jobs.json
  if git diff --cached --quiet; then echo "변경 없음"; exit "$code"; fi
  git commit -q -m "data: $(TZ=Asia/Seoul date +%F) 수집 ($*)"
  if git push -q origin HEAD:main; then echo "push 완료"; exit "$code"; fi
  echo "push 실패 (시도 $attempt), 다시 수집"; sleep 5
done
exit 1
