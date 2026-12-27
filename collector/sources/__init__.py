from collector.sources import alio, cleaneye, gojobs, gosi_local, gosi_national, jumpit

SOURCES = {
    alio.SOURCE: alio.fetch,
    cleaneye.SOURCE: cleaneye.fetch,
    gojobs.SOURCE: gojobs.fetch,
    gosi_national.SOURCE: gosi_national.fetch,
    gosi_local.SOURCE: gosi_local.fetch,
    jumpit.SOURCE: jumpit.fetch,
}

# 인증키(환경변수)가 있어야 도는 출처. 키가 없으면 실패가 아니라 건너뛴다.
KEY_ENV = {cleaneye.SOURCE: cleaneye.KEY_ENV}
