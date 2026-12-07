from collector.dates import parse_date


def test_parse_date():
    assert parse_date("2026.12.07") == "2026-12-07"
    assert parse_date("2026.11.30.") == "2026-11-30"
    assert parse_date("26.12.20") == "2026-12-20"
    assert parse_date(" 2026-12-21 ") == "2026-12-21"
    assert parse_date("채용시까지") is None
