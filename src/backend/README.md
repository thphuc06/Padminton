# Padminton API

FastAPI application of Padminton. See the repository README for local setup and `docs/test/test-conventions.md` for the test rules.

## Code layout (PA3 Section 3.4, Section 4.2)

| Package | Content | Depends on |
|---|---|---|
| `app/api` | Routers (`routes/`), request/response models, `deps.py` (authentication, services), `errors.py` (error format) | services, domain |
| `app/services` | Business operations and their transaction (`AuthService`, `ProfileService`, `ScheduleService`, `ClaimService`, …); `ports.py` holds the interfaces they use | domain, `ports` |
| `app/domain` | Rules without HTTP or SQL: enums, `Actor`, `AccessPolicy`, errors, validation, policy parameters, venue and courts, `CourtInterval`/`IntervalPolicy` (BR-03), `PricePolicy` (BR-05), slot labels (FR-09), `NewClaim` | nothing |
| `app/repositories` | SQL over the Section 5 schema, `UnitOfWork` row locks (with a lock-order guard) | domain, `ports` |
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
  | `Conflict` | 409 | `conflict` |
  | `IntervalTaken`: another valid claim covers the interval (BR-04, NFR-08) | 409 | `interval_taken` |
  | `HoldLimitReached`: the host already has L valid holds (BR-09) | 409 | `hold_limit_reached` |
  | `PostNotEditable`: the post is Closed, its hold expired or play started (BR-22) | 409 | `post_not_editable` |
  | `ImageTooLarge`: an image over 5,242,880 bytes (NFR-03) | 413 | `image_too_large` |
  | `UnsupportedImageType`: not a JPG or PNG file (NFR-03) | 415 | `unsupported_image_type` |
  | `InvalidInput` and malformed requests | 422 | `invalid_input` |
  | `SaveFailed` | 500 | `save_failed` |
  | any unexpected exception (logged with its traceback) | 500 | `internal_error` |

  Field `code` values are stable; the web client maps them to Vietnamese text. Add a new error type to `errors.py` when a feature needs one, e.g. `Expired` or `PriceChanged`: a subclass of an existing error (as `IntervalTaken` is of `Conflict`) keeps its HTTP status and only changes `code`; a new status also needs an entry in `app/api/errors.py`.
- **Request bodies** use `ConfigDict(extra="forbid")` and strict types, so unknown fields such as `role` are rejected with `422`.
- **Time.** Read the time from the injected `Clock` (`Depends(get_clock)`), never `datetime.now()`.
- **Transactions.** Each request runs in one transaction (take it through `DbConnection`): it commits before the response is sent and rolls back on any error. Take row locks with the request's `UnitOfWork` (`Depends(get_unit_of_work)`, one per request) in the global order Venue → Account → Post → Claim → Requests; a lock taken after a later one raises `LockOrderError`. The venue lock is `share` for a new or confirmed claim and `update` for a configuration change (F05); a `share` lock is never upgraded to `update` (two such transactions would deadlock), so a configuration change takes `update` first.

## Writing a court claim (Court Claims: F03, F05, F06)

Every new hold or soft lock goes through `ClaimService` (`Depends(get_claim_service)`), in this order inside the request:

```python
# 1. First lock: operating hours and court status stay fixed until the claim commits.
uow.lock_venue("share")
# 2. Only when counting something per account, e.g. the hold limit L (BR-09).
uow.lock_account(actor.account_id)
# 3. UC-14 / BR-03: 422 on start, end or court_id.
interval = claims.check_interval(court_id, start, end, now)
# 4. The feature's own rules: hold window (BR-07), lock duration (BR-20), headcount...
# 5. Expire stale claims and insert: 409 interval_taken if another valid claim overlaps.
claim_id = claims.place(NewClaim(...), now)
```

- `check_interval` reports `court_id: not_found | court_suspended`, `end: not_after_start` or `start: not_whole_slots | outside_operating_hours | in_past`.
- `place` checks the interval again, so a caller that skipped `check_interval` still cannot claim a past slot or a suspended court. It then marks holds and soft locks of that interval whose `expires_at <= now` as `expired` (`expire_stale`): without a background job they are still stored as `active`, and the exclusion constraint `ex_court_claims_no_overlap` only looks at the stored status (ADR-004). It then inserts the claim in a savepoint; a remaining overlap becomes `IntervalTaken`, never a 500, and the request's transaction stays usable.
- A booking is never inserted directly: confirmation (F03, F05) or conversion (F09) changes the claim's `kind` to `booking` (BR-04). `NewClaim` only accepts a hold or a soft lock, with `created_at < expires_at <= start`.
- `SqlClaimRepository.count_valid_holds(owner_id, now)` counts the holds that still block (BR-09).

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
| PUT | `/booking-attempts/{operation_id}` | player | UC-05/UC-14: start or resume a direct booking attempt with its original expiry |
| POST | `/booking-attempts/{lock_id}/confirm` | player, owner | UC-05: confirm with operation ID, headcount and accepted total. A changed price returns `409 price_changed` with `error.quote`. |
| DELETE | `/booking-attempts/{operation_id}/{lock_id}` | player, owner | UC-05 A1: release an unconfirmed attempt |
| GET | `/bookings/me` | player | FR-14: the caller's bookings in start-time order |
| GET | `/bookings/external?date=` | admin | External bookings and cancellation history for the selected venue date (defaults to today) |
| GET | `/bookings/{booking_id}` | player, owner / admin, external | UC-06: booking details, deadline and current cancellation eligibility |
| POST | `/bookings/{booking_id}/cancel` | player, owner / admin, external | UC-06: cancel through the deadline, or replay the stored cancellation. A late first request returns `409 cancellation_deadline_passed`. |
| GET | `/schedule?date=&court_id=` | public | UC-04, FR-08–FR-09 (one label per slot; `date` defaults to today in Asia/Ho_Chi_Minh, `court_id` to every court) |
| POST | `/posts` | player | UC-08 (multipart; creates the post and its hold together; `201`) |
| GET | `/holds/preview?court_id=&start=&end=` | player | M-03 (hold deadline and price the post would get now; writes nothing) |
| GET | `/posts?skill=&date=&start_from=&start_to=&sort=&order=` | public | UC-09, FR-36–FR-38 (the recruitment board; a token is optional) |
| GET | `/posts/{post_id}` | public | FR-32 (a token is optional: `is_host` is true for the host) |
| PATCH | `/posts/{post_id}` | host | UC-18 (multipart; only the fields sent change) |
| GET | `/me/posts` | player | M-05 (the posts the player hosts, latest session first) |
| GET | `/posts/{post_id}/booking-quote` | host | UC-15 step 1 (F09): the current quote of the hold, `min_headcount = h + q` and the hold deadline |
| POST | `/posts/{post_id}/booking` | host | UC-15 (F09): convert the hold into one linked booking; `201`, or `200` with the same booking when it was already converted |
| GET | `/me/join-requests?post_id=` | player | M-05 and M-02 (F08): the caller's join requests, optionally for one post |
| POST | `/posts/{post_id}/join-requests` | player, not the host | UC-10 (F08): request to join with group size, skill range and message; `201` |
| GET | `/posts/{post_id}/join-requests` | host | UC-11 (F08): the post's requests; a requester's phone only after approval |
| POST | `/posts/{post_id}/join-requests/{request_id}/decision` | host | UC-11 (F08): `{"decision": "approve" \| "reject"}`; a repeated decision returns the stored one |
| GET | `/me/notifications` | player | UC-16 (F10): the caller's notifications, newest first |
| POST | `/me/notifications/{notification_id}/read` | player, recipient | UC-16 (F10): open a notification and set `read_at` once; another user's is `404` |
| GET | `/me/notifications/hold-warnings` | player | FR-51 (F10): the caller's holds expiring within W = 30 minutes, by server time |
| GET | `/admin/court-settings` | admin | A-01 (F05): venue, courts and the number of upcoming bookings of each court |
| POST | `/admin/courts` | admin | UC-07 (F05): add a court; `201` |
| PUT | `/admin/courts/{court_id}` | admin | UC-07 (F05): rename, describe, suspend or reactivate a court |
| PUT | `/admin/hours` | admin | UC-07 (F05): opening and closing time; refused if a claim falls outside |
| PUT | `/admin/prices` | admin | UC-07 (F05): base price and peak price rules (BR-05) |
| GET | `/admin/schedule?date=&court_id=` | admin | UC-12, A-05 (F05): every claim of the day with its source and customer |
| GET | `/admin/bookings/{booking_id}` | admin | A-05 (F05): booking details; only external bookings can be canceled here (BR-06) |
| PUT | `/admin/booking-attempts/{operation_id}` | admin | UC-17 (F05): start or resume an external booking attempt (soft lock) |
| POST | `/admin/booking-attempts/{lock_id}/confirm` | admin, owner | UC-17 (F05): confirm with customer name, contact, source, headcount and accepted total; `201` |
| DELETE | `/admin/booking-attempts/{operation_id}/{lock_id}` | admin, owner | UC-17 A1 (F05): release an unconfirmed attempt; `204` |
| GET, PUT, DELETE | `/test/clock` | test only | Read, freeze or reset the server clock; registered only with `APP_ENV=test` (PA4 TR2) |

Slot labels: `booked` > `held` (`held_kind`: `recruitment_hold` or `soft_lock`) > `unavailable` (`unavailable_reason`: `past` or `suspended`) > `available`. A hold or soft lock stops blocking at `expires_at` by server time, with no background job (ADR-004). The schedule never returns who holds a slot (BR-16, NFR-15).

### Recruitment posts (F06)

- **Form fields.** `POST /posts`: `court_id`, `start`, `end` (ISO 8601 with offset, as `GET /schedule` returns them), `title`, `description`, `skill_min`, `skill_max` (1–5), `host_group_headcount` (h), `additional_places` (a) and up to three `images`. `PATCH /posts/{post_id}`: any of the post fields, new `images` and `remove_image_ids`; a field sent empty counts as sent (an empty `description` removes it, an empty `title` is `required`). `court_id`, `start` and `end` are refused with `422 extra_forbidden`: the court, time and hold deadline never change (BR-22). Both take `multipart/form-data` (or `application/x-www-form-urlencoded` without images); any other body, e.g. JSON, is `422 body: form_data_required`. A title has no control characters, a description only line breaks and tabs (`invalid_characters`). A description line break counts as one character whether it is sent as CR LF, CR or LF, and is stored as LF (FR-30). h + a is at most 32,767 (`additional_places: total_out_of_range`), so the headcount h + q of a linked booking always fits its `smallint` (BR-18).
- **Hold.** `hold_expires_at = min(created + 48 h, start − 6 h)` and must leave at least 30 minutes (`422 start: hold_window_too_short`, BR-07). A host has at most 2 valid holds (`409 hold_limit_reached`, BR-09). Editing never moves the deadline.
- **Statuses**, derived on every read by server time (BR-19): `court_status` is `held`, `court_secured` (after F09), `hold_expired` or `court_canceled`; `recruitment_status` is `closed` when the court status is `hold_expired`/`court_canceled` or play has started, otherwise `full` when `remaining = 0`, otherwise `recruiting`. `planned_total = h + a`, `remaining = a − q`.
- **Edits** (BR-22): only by the host, while the post is `recruiting` or `full`; `a ≥ q`. A new skill range turns Pending requests outside it into Invalid; `remaining = 0` turns every Pending request into Invalid (FR-46); with a linked booking, its headcount becomes `max(p, h + q)` (BR-18).
- **Images** (BR-17, NFR-03): JPG or PNG recognised by their bytes, at most 5,242,880 bytes each and three per post, checked before anything is written (`413`, `415`, `422 images: too_many`). They are stored only after every other check passed, at `posts/<random>.jpg|png` in the public `post-images` bucket; if a later step of the service fails, the uploaded objects are deleted again. An object that cannot be deleted stays in the bucket unreferenced and its path is logged as a warning (`purge` only removes objects that a post refers to; the local `reset` empties the bucket). Responses give the object `path`; the web client builds `<VITE_SUPABASE_URL>/storage/v1/object/public/post-images/<path>` (the API may reach Supabase through another host name, e.g. inside Docker). Removed images are deleted from storage after the edit commits.
- **Privacy** (BR-16, NFR-15): a post shows the host's display name only, never a phone number, an e-mail or an account id.

### Hold conversion (F09)

`POST /posts/{post_id}/booking` takes `court_id`, `start`, `end` (the exact court and entire interval of the hold), `headcount` p and `accepted_total`. The checks follow PA4 DT-3, and every rejection writes nothing and leaves a valid hold unchanged (FR-49):

| Rule | Result |
|---|---|
| Not a player or not the host (R3) | `403` |
| The hold is already a booking (R4) | `200` with that booking, even after the former deadline or a cancellation (AC-46) |
| Server time is at or after the hold deadline, or the hold ended (R5) | `409 hold_expired`; the post shows `hold_expired` (AC-47) |
| Another court or not the entire interval (R6) | `422 court_id` or `start: not_hold_interval` (AC-45c) |
| p < h + q, or above 32,767 (R7) | `422 headcount: below_planned` or `out_of_range` (BR-18) |
| `accepted_total` differs from the current quote (R8) | `409 price_changed` with `error.quote` (AC-48) |

Otherwise the hold row becomes the booking in place (`kind = 'booking'`, same claim id) and its `bookings` row is inserted in the same transaction, without any soft lock (BR-15, FR-48); the post shows `court_secured`. A court suspended after the hold was created does not block the conversion (R2, AC-45e): the hold already occupies the interval, so UC-14's court checks are not applied. Locks: `lock_venue("share")`, then the post. After the conversion, F06 edits and F08 approvals raise the booking headcount to `max(p, h + q)` (BR-18), and a cancellation (F04) makes the post `court_canceled`.

### Recruitment board (F07)

`GET /posts` returns the posts accepting requests (BR-19: a valid hold or a booked court, `remaining > 0`, play not started), evaluated by server time on every read, each in the same shape as `GET /posts/{post_id}`. It never lists full or closed posts.

| Parameter | Meaning |
|---|---|
| `skill` | 1–5; the post's accepted range contains this level |
| `date` | `YYYY-MM-DD`; the session starts on this day in Asia/Ho_Chi_Minh |
| `start_from`, `start_to` | `HH:MM` venue time; the session starts at or after / at or before it (both included, usable without `date`) |
| `sort` | `start` (default) or `skill` (the lowest accepted level; ties by ascending start time in both directions) |
| `order` | `asc` (default) or `desc` |

Filters are combined with AND. Invalid values are `422 invalid_input` with the field name (`start_to: before_start_from` when the range is reversed). The result is not paginated (one venue, PA3 Section 5.3).

Board data for a local demo or PA4 TC-33, TC-34, TC-35 and TC-78 (local stack only; it empties the application tables first): four recruiting posts on date D = today + 7, plus a full, an expired and a started post that must not be listed. A default reset does not load it, because its holds would change the result of other test cases.

```sh
uv run python -m app.cli.seed reset --sql ../../supabase/seed.sql --scenarios ../../supabase/scenarios/uc-09 --confirm-test-data
```

The full contract is the OpenAPI document at `/docs` (PA3 DG-07).
