// Policy parameters of PA2 Table 5.3a, in the one place the web client uses them for wording.
// The server applies the real values (app/domain/policy_parameters.py) and returns every deadline
// it computes, so these only explain those deadlines; change both sides together.

export const CANCELLATION_HOURS = 6 // C: a booking can be canceled until C before its start (BR-06)
export const HOLD_HOURS = 48 // H: a recruitment hold lasts at most H after the post is created (BR-07)
export const MIN_HOLD_MINUTES = 30 // Hmin: the shortest hold a new post may get (BR-07)
export const SOFT_LOCK_MINUTES = 15 // S: the hold on an interval while a booking is confirmed (FR-12)

/** "6 giờ trước giờ chơi": the cancellation deadline, as told to players. */
export const CANCELLATION_RULE = `${CANCELLATION_HOURS} giờ trước giờ chơi`

/** "6 giờ 30 phút": how early a post must be created to get the shortest hold before C. */
export const MIN_POST_LEAD = `${CANCELLATION_HOURS} giờ ${MIN_HOLD_MINUTES} phút`
