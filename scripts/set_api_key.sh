#!/usr/bin/env bash
# 공공데이터포털 인증키를 이 Mac에만 저장한다(저장소 밖, 본인만 읽기). 입력한 키는 화면에 보이지 않는다.
# 활용신청할 API: 15159757(지방공공기관 채용정보), 15061217(지방공기업 시도코드)
set -euo pipefail
FILE="${PUBLIC_IT_JOBS_ENV:-$HOME/.public-it-jobs/env}"
printf '공공데이터포털 인증키를 붙여넣고 Enter: '
IFS= read -rs KEY; echo
KEY="$(printf '%s' "$KEY" | tr -d '[:space:]')"
if ! [[ "$KEY" =~ ^[A-Za-z0-9%+/=_-]{20,}$ ]]; then
  echo "인증키 형식이 아닙니다. 저장하지 않았습니다." >&2; exit 1
fi
mkdir -p "$(dirname "$FILE")"
umask 077
printf "DATA_GO_KR_KEY='%s'\n" "$KEY" > "$FILE"
chmod 600 "$FILE"
echo "저장 완료: $FILE"
