#!/usr/bin/env bash
# Mac(launchd) 매일 작업: 국내 공공 사이트(해외 IP 차단) 수집·push 후 GitHub 수집(점핏)을 바로 실행 요청한다.
# GitHub 예약 실행(schedule)은 몇 시간씩 늦게 도는 일이 잦아, 바로 시작되는 수동 실행(workflow_dispatch)으로 당겨 온다.
# 예약 실행은 Mac이 꺼진 날을 위한 대비로 남겨 둔다(중복 실행돼도 변화가 없으면 커밋하지 않는다).
# 사용법: scripts/local_daily.sh PYTHON
# collect_and_push.sh가 작업 사본을 reset하므로 이 파일이 실행 중에 바뀌어도 안전하도록 전체를 한 블록으로 읽는다.
{
  set -u
  cd "$(dirname "$0")/.."
  scripts/collect_and_push.sh "$1" --skip jumpit; code=$?
  if gh workflow run collect.yml -R jgkim1008/public-it-jobs; then
    echo "GitHub 수집 실행 요청 완료"
  else
    echo "GitHub 수집 실행 요청 실패 (예약 실행에 맡김)"
  fi
  exit "$code"
}
