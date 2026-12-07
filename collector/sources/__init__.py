from collector.sources import alio, gojobs, gosi_local, gosi_national, jumpit

SOURCES = {
    alio.SOURCE: alio.fetch,
    gojobs.SOURCE: gojobs.fetch,
    gosi_national.SOURCE: gosi_national.fetch,
    gosi_local.SOURCE: gosi_local.fetch,
    jumpit.SOURCE: jumpit.fetch,
}
