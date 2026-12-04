# Padminton API

FastAPI application of Padminton. See the repository README for local setup and `docs/test/test-conventions.md` for the test rules.

## Code layout (PA3 Section 3.4, Section 4.2)

| Package | Content | Depends on |
|---|---|---|
| `app/api` | Routers (`routes/`), request/response models, `deps.py` (authentication, services), `errors.py` (error format) | services, domain |
| `app/services` | Business operations and their transaction (`AuthService`, `ProfileService`, `ScheduleService`, …); `ports.py` holds the interfaces they use | domain, `ports` |
| `app/domain` | Rules without HTTP or SQL: enums, `Actor`, `AccessPolicy`, errors, validation, policy parameters, venue and courts, `CourtInterval`/`IntervalPolicy` (BR-03), `PricePolicy` (BR-05), slot labels (FR-09) | nothing |
| `app/repositories` | SQL over the Section 5 schema, `UnitOfWork` row locks | domain |
| `app/adapters` | Supabase: `TokenAdapter` (JWT), `SupabaseIdentityProvider` (Auth Admin API) | services (`ports`) |

Coverage is measured on `app/services` and `app/domain` (≥ 70% lines, NFR-13); unit-test them with the in-memory fakes in `tests/unit/fakes.py`.

## API conventions

- **JSON fields are snake_case** (`display_name`, `skill_level`). Times are ISO 8601 with an offset, in Asia/Ho_Chi_Minh.
- **Authentication.** The web client logs in with Supabase Auth and sends `Authorization: Bearer <access token>`. In a router, ask for the caller with a dependency from `app/api/deps.py`:
  - `actor: CurrentActor`: any logged-in user, `401` without a valid token;
  - `actor: AdminActor`: administrators only, `403` for players.

  The role always comes from `user_profiles`, never from the token or the request body. Ownership ("only the host of this post") is checked in the service with `AccessPolicy.require_owner`.
- **Errors.** Services raise the typed errors of `app/domain/errors.py`; never `HTTPException`. Every error response has one shape:

  ```json
  {"error": {"code": "invalid_input", "message": "The submitted data is invalid.",
             "fields": [{"field": "email", "code": "email_taken", "message": "This email is already in use."}]}}
  ```

  | Error | HTTP | `code` |
  |---|---|---|
  | `Unauthorized` | 401 | `unauthorized` |
  | `Forbidden` | 403 | `forbidden` |
  | `NotFound` | 404 | `not_found` |
  | `Conflict` (e.g. an occupied interval, NFR-08) | 409 | `conflict` |
  | `InvalidInput` and malformed requests | 422 | `invalid_input` |
  | `SaveFailed` | 500 | `save_failed` |
  | any unexpected exception (logged with its traceback) | 500 | `internal_error` |

  Field `code` values are stable; the web client maps them to Vietnamese text. Add a new error type to `errors.py` (and its status to `app/api/errors.py`) when a feature needs one, e.g. `Expired` or `PriceChanged`.
- **Request bodies** use `ConfigDict(extra="forbid")` and strict types, so unknown fields such as `role` are rejected with `422`.
- **Time.** Read the time from the injected `Clock` (`Depends(get_clock)`), never `datetime.now()`.
- **Transactions.** Each request runs in one transaction (`get_connection`): it commits when the handler returns and rolls back on any error. Take row locks with `UnitOfWork` in the global order Venue → Account → Post → Claim → Requests.

## Endpoints

| Method | Path | Access | Use case |
|---|---|---|---|
| GET | `/health` | public | deployment checks |
| POST | `/auth/register` | public | UC-01 (creates a player; `201`) |
| GET | `/me` | logged in | own profile and role (after log-in, UC-02) |
| PATCH | `/me/profile` | player | UC-13 (`phone` and/or `skill_level`) |
| GET | `/venue` | public | FR-07 (hours, time zone, slot length, base and peak prices) |
| GET | `/courts` | public | FR-07 (courts and their status) |
| GET | `/courts/{court_id}` | public | FR-07 (one court; `404` if unknown) |
| GET | `/schedule?date=&court_id=` | public | UC-04, FR-08–FR-09 (one label per slot; `date` defaults to today in Asia/Ho_Chi_Minh, `court_id` to every court) |
| PUT | `/booking-attempts/{operation_id}` | player | UC-05/UC-14: start or resume the same direct booking attempt, with its quote and unchanged expiry |
| POST | `/booking-attempts/{lock_id}/confirm` | player, owner | UC-05: confirm the lock with its operation ID, headcount and accepted total. A changed price returns `409 price_changed` with `error.quote`. |
| DELETE | `/booking-attempts/{operation_id}/{lock_id}` | player, owner | UC-05 A1: release an unconfirmed attempt |
| GET | `/bookings/me` | player | FR-14: the caller's bookings, in start-time order |

Slot labels: `booked` > `held` (`held_kind`: `recruitment_hold` or `soft_lock`) > `unavailable` (`unavailable_reason`: `past` or `suspended`) > `available`. A hold or soft lock stops blocking at `expires_at` by server time, with no background job (ADR-004). The schedule never returns who holds a slot (BR-16, NFR-15).

The full contract is the OpenAPI document at `/docs` (PA3 DG-07).
