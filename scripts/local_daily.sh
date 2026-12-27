#!/usr/bin/env bash
# Mac(launchd) 매일 작업: 국내 공공 사이트(해외 IP 차단) 수집·push 후 GitHub 수집(점핏)을 바로 실행 요청한다.
# GitHub 예약 실행(schedule)은 몇 시간씩 늦게 도는 일이 잦아, 바로 시작되는 수동 실행(workflow_dispatch)으로 당겨 온다.
# 예약 실행은 Mac이 꺼진 날을 위한 대비로 남겨 둔다(중복 실행돼도 변화가 없으면 커밋하지 않는다).
#
# launchd는 이 스크립트를 1시간마다(그리고 로그인 때) 깨운다. 정해진 시각 한 번(StartCalendarInterval)은
# 잠자기 중에 놓치면 깨어난 뒤에도 실행되지 않는 일이 있어서다. 그래서 여기서 하루 한 번만 돌게 거른다:
#   - 14시(KST) 전이면 아무것도 하지 않는다.
#   - 오늘 모든 출처가 성공했으면(완료 기록 파일) 아무것도 하지 않는다. 하나라도 실패하면 기록하지 않아 다음 시간에 다시 한다.
# GitHub 수집 요청은 재시도 중에도 하루 한 번만 한다(별도 기록 파일).
# FORCE=1 이면 두 조건을 무시하고 바로 수집한다.
#
# 사용법: scripts/local_daily.sh PYTHON
# collect_and_push.sh가 작업 사본을 reset하므로 이 파일이 실행 중에 바뀌어도 안전하도록 전체를 한 블록으로 읽는다.
{
  set -u
  cd "$(dirname "$0")/.."
  DONE="${PUBLIC_IT_JOBS_DONE:-$HOME/.public-it-jobs/daily_done}"
  REQUESTED="$DONE.github"
  today=$(TZ=Asia/Seoul date +%F)
  hour=$(TZ=Asia/Seoul date +%H)
  if [ "${FORCE:-0}" != 1 ]; then
    [ "$hour" -lt 14 ] && exit 0
    [ "$(cat "$DONE" 2>/dev/null)" = "$today" ] && exit 0
  fi
  # 공공데이터포털 인증키(scripts/set_api_key.sh로 저장). 없으면 지방공기업(cleaneye)만 건너뛴다.
  ENV_FILE="${PUBLIC_IT_JOBS_ENV:-$(dirname "$DONE")/env}"
  if [ -f "$ENV_FILE" ]; then set -a; . "$ENV_FILE"; set +a; fi
  scripts/collect_and_push.sh "$1" --skip jumpit; code=$?
  mkdir -p "$(dirname "$DONE")"
  case "$code" in
    0) echo "$today" > "$DONE" ;;
    3) echo "일부 출처 실패, 다음 시간에 다시 시도" ;;  # collector.main PARTIAL_FAILURE
    *) echo "수집 실패 (종료 코드 $code), 다음 시간에 다시 시도"; exit "$code" ;;
  esac
  if [ "${FORCE:-0}" = 1 ] || [ "$(cat "$REQUESTED" 2>/dev/null)" != "$today" ]; then
    if gh workflow run collect.yml -R jgkim1008/public-it-jobs; then
      echo "$today" > "$REQUESTED"
      echo "GitHub 수집 실행 요청 완료"
    else
      echo "GitHub 수집 실행 요청 실패 (예약 실행에 맡김)"
    fi
  fi
  exit "$code"
}
