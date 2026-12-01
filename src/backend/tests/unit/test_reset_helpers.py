from datetime import date

from app.cli.reset import compute_test_date, render_scenario


def test_test_date_is_seven_days_after_the_session() -> None:
    assert compute_test_date(date(2026, 12, 4)) == date(2026, 12, 11)


def test_scenario_placeholders_become_iso_dates() -> None:
    sql = "tstzrange('{{D}} 18:00+07', '{{D}} 19:00+07'), '{{D+1}}', '{{D+3}}'"
    assert render_scenario(sql, date(2026, 12, 31)) == (
        "tstzrange('2026-12-31 18:00+07', '2026-12-31 19:00+07'), '2027-01-01', '2027-01-03'"
    )
