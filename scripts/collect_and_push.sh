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
  # 수집 시각만 바뀐 경우는 커밋하지 않는다(공고·상태 변화, 또는 46시간 하트비트일 때만 커밋).
  prev=$(mktemp); git show HEAD:data/jobs.json > "$prev" 2>/dev/null || : > "$prev"
  if ! "$PY" -m collector.changed "$prev" data/jobs.json; then
    rm -f "$prev"; git checkout -q -- data/jobs.json; echo "의미 있는 변화 없음 (커밋 생략)"; exit "$code"
  fi
  rm -f "$prev"
  git add data/jobs.json
  git commit -q -m "data: $(TZ=Asia/Seoul date +%F) 수집 ($*)"
  if git push -q origin HEAD:main; then echo "push 완료"; exit "$code"; fi
  echo "push 실패 (시도 $attempt), 다시 수집"; sleep 5
done
exit 1
