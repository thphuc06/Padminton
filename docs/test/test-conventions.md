# Test conventions

PA4 WBS 4.3.1. These rules apply to every pull request (entry criterion of the unit level, PA4 Table 2.6).

## Where tests live

| Level | Location | Runs against | Owner (PA4 Table 2.2) |
|---|---|---|---|
| Unit | `src/backend/tests/unit/` | Nothing external: frozen clock, in-memory fake repositories | Each developer for their own features |
| Integration | `src/backend/tests/integration/` | FastAPI `TestClient` + local Supabase stack | Phúc; developers add API tests for their endpoints |
| End-to-end | `src/frontend/e2e/` | Playwright (Chromium, Firefox, WebKit) | Linh |

Name test files `test_<module>.py` and test functions `test_<expected behaviour>`, for example `test_cancellation_fails_one_second_after_the_deadline`. Mention the test case ID in a comment when a test implements one (`# TC-07`).

## Time (ADR-004, NFR-07, TR3)

- Business code never calls `datetime.now()`. It receives a `Clock` (`app.core.clock`) and calls `clock.now()`.
- The API writes business timestamps (`created_at`, `confirmed_at`, `canceled_at`, `decided_at`, …) from the same clock, not from the database `now()` default.
- Every datetime is timezone-aware. Ruff rule `DTZ` rejects naive datetimes in `app/`. Write test times in Asia/Ho_Chi_Minh with `BUSINESS_TZ`:

  ```python
  frozen_clock.set(datetime(2026, 12, 8, 12, 0, 0, tzinfo=BUSINESS_TZ))
  ```

- CI runners stay on UTC on purpose, so a missing conversion makes a boundary test fail.
- Test exact boundaries: expiry − 1 s, expiry, expiry + 1 s (PA4 Table 2.3).
- In the API, the clock is injected with `Depends(get_clock)`. Tests replace it with `app.dependency_overrides[get_clock] = lambda: frozen_clock` (the `make_app` fixture does this).

## Unit tests

- Test services and policies (`app/services`, `app/domain`) directly, without HTTP or SQL.
- Replace repositories and the unit of work with in-memory fakes that implement the same interface.
- Line coverage of `app/services` and `app/domain` must stay at or above 70% (NFR-13, TC-13). CI fails below that.

## Integration tests

- Tests that need PostgreSQL are marked `@pytest.mark.db` and use the database fixtures in `tests/integration/conftest.py`.
- Each test runs inside a transaction that is rolled back, so tests do not see each other's data.
- Concurrency tests (NFR-08, TC-07, TC-08, TC-61) cannot share one transaction. They commit real rows and clean up by test-account ID afterwards.
- Use the base configuration (Courts 1–4, 05:00–22:00, VND 120,000 / 150,000) and the test accounts of PA4 Table 2.5c. Create scenario data in the test itself.

## Secrets and personal data (TM6, NFR-15)

- Never write real passwords, keys or personal data in tests. Test accounts read their passwords from `TEST_ADMIN_PASSWORD` and `TEST_PLAYER_PASSWORD`.
- Do not print tokens or keys in test output.

## Running the tests

```bash
cd src/backend
uv run --env-file ../../.env pytest             # all tests (db tests need the local stack)
uv run pytest tests/unit                        # unit only
uv run pytest --cov --cov-report=term-missing   # with coverage
uv run ruff check . && uv run ruff format --check .
```
