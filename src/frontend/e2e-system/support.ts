// Helpers for the system and acceptance runs of PA4 Section 4 on the local stack (#176).
// These runs reset the local database and set the test clock, so they are NOT part of the CI
// e2e suite: run them with `npm run test:system` (see e2e-system/README.md).
import { execSync } from 'node:child_process'
import { appendFileSync, mkdirSync } from 'node:fs'

import type { APIRequestContext, Page } from '@playwright/test'

import { API_BASE_URL, expect } from '../e2e/f06-support.ts'

export { API_BASE_URL, expect }

const SHOTS = '../../docs/test/screenshots/'
const LOG = 'test-results/system-runs.log'
const SUPABASE = process.env.SUPABASE_URL ?? 'http://127.0.0.1:54321'
const ANON = process.env.SUPABASE_ANON_KEY ?? ''
export const PLAYER_PW = process.env.TEST_PLAYER_PASSWORD ?? ''
export const ADMIN_PW = process.env.TEST_ADMIN_PASSWORD ?? ''
export const READY = Boolean(PLAYER_PW && ADMIN_PW && ANON)

const NAMES: Record<string, string> = {
  playera: 'Nguyen Van An', playerb: 'Le Minh Khoa', playerc: 'Tran Thi Cuc', playerd: 'Pham Van Duc',
  playere: 'Hoang Thi Em', playerf: 'Dang Van Phong', admin1: 'Admin 1', admin2: 'Admin 2',
}

/** Empties the LOCAL database and loads the base configuration and one scenario folder. Returns D. */
export function reset(folder?: string): string {
  const scenarios = folder ? ` --scenarios ../../supabase/scenarios/${folder}` : ''
  const out = execSync(
    `uv run --env-file ../../.env python -m app.cli.seed reset --sql ../../supabase/seed.sql${scenarios} --confirm-test-data`,
    { cwd: '../backend', encoding: 'utf-8' },
  )
  return /Test date D = (\d{4}-\d{2}-\d{2})/.exec(out)![1]
}

/** One query on the local database; rows joined by newlines, columns by "|". */
export function sql(query: string): string {
  return execSync(`docker exec supabase_db_padminton psql -U postgres -tA -F "|" -c "${query}"`, { encoding: 'utf-8' }).trim()
}

/** kind|status|start|end|court|owner|expires of every claim, for before/after comparisons. */
export const claims = () => sql(
  "select c.kind, c.status, to_char(lower(c.period) at time zone 'Asia/Ho_Chi_Minh','HH24:MI'), to_char(upper(c.period) at time zone 'Asia/Ho_Chi_Minh','HH24:MI'), co.name, u.email, coalesce(to_char(c.expires_at at time zone 'Asia/Ho_Chi_Minh','HH24:MI'),'-') from public.court_claims c join public.courts co on co.id=c.court_id join auth.users u on u.id=c.owner_id order by c.id",
).split('\n').filter(Boolean)

/** id|status|canceled at|canceled by of every booking. */
export const cancellations = () => sql(
  "select c.id, c.status, coalesce(to_char(b.canceled_at at time zone 'Asia/Ho_Chi_Minh','HH24:MI:SS'),'-'), coalesce((select email from auth.users where id=b.canceled_by),'-') from public.court_claims c join public.bookings b on b.claim_id=c.id order by c.id",
).split('\n').filter(Boolean)

export async function clock(request: APIRequestContext, iso: string) {
  const r = await request.put(`${API_BASE_URL}/test/clock`, { data: { now: iso } })
  expect(r.ok(), 'the API must run with APP_ENV=test').toBe(true)
}

export async function tokenOf(request: APIRequestContext, who: string) {
  const r = await request.post(`${SUPABASE}/auth/v1/token?grant_type=password`, {
    headers: { apikey: ANON }, data: { email: `${who}@padminton.vn`, password: who.startsWith('admin') ? ADMIN_PW : PLAYER_PW },
  })
  expect(r.ok()).toBe(true)
  return (await r.json()).access_token as string
}

/**
 * A direct API request as a test account, or as `guest` without a token (the "send the same
 * request to the API" steps). `multipart` sends form fields instead of JSON (POST /posts).
 * `text` is the raw response body, for checks that private data is absent.
 */
export async function api(
  request: APIRequestContext, who: string, method: string, path: string, data?: unknown,
  multipart?: Record<string, string>,
) {
  const headers: Record<string, string> = who === 'guest' ? {} : { Authorization: 'Bearer ' + (await tokenOf(request, who)) }
  const r = await request.fetch(`${API_BASE_URL}${path}`, { method, headers, ...(multipart ? { multipart } : { data }) })
  const text = r.status() === 204 ? '' : await r.text()
  return { status: r.status(), body: parseJson(text), text }
}

function parseJson(text: string) {
  try {
    return text ? JSON.parse(text) : null
  } catch {
    return null
  }
}

/** The ISO date `n` days after `D` (for D + 1 in the pre-conditions). */
export const plusDays = (D: string, n: number) =>
  new Date(Date.parse(`${D}T00:00:00Z`) + n * 86_400_000).toISOString().slice(0, 10)

/** Public schedule of one court on a day: "HH:MM" -> "status/held kind or reason". */
export async function publicSlots(request: APIRequestContext, D: string, court: number) {
  const day = await (await request.get(`${API_BASE_URL}/schedule`, { params: { date: D, court_id: court } })).json()
  return Object.fromEntries(day.courts[0].slots.map((s: { start: string; status: string; held_kind?: string; unavailable_reason?: string }) =>
    [s.start.slice(11, 16), [s.status, s.held_kind ?? s.unavailable_reason].filter(Boolean).join('/')]))
}

export async function logIn(page: Page, who: string) {
  await page.goto('/login')
  await page.getByLabel('Email').fill(`${who}@padminton.vn`)
  await page.getByLabel('Mật khẩu').fill(who.startsWith('admin') ? ADMIN_PW : PLAYER_PW)
  await page.getByRole('button', { name: 'Đăng nhập' }).click()
  await expect(page.getByRole('button', { name: new RegExp(NAMES[who]) })).toBeVisible()
}

export async function logOut(page: Page) {
  await page.context().clearCookies()
  await page.evaluate('localStorage.clear()')
}

export const slot = (page: Page, hhmm: string) => page.getByRole('button', { name: new RegExp(`^${hhmm}–`) })
export const iv = (court: number, D: string, from: string, to: string) =>
  ({ court_id: court, start: `${D}T${from}:00+07:00`, end: `${D}T${to}:00+07:00` })

/** Screenshot folder of a test case under docs/test/screenshots. */
export function shots(tc: string): string {
  mkdirSync(SHOTS + tc, { recursive: true })
  return SHOTS + tc + '/'
}

/** Appends the step log of a test case, for the "Actual result" column of the test report. */
export function record(tc: string, lines: string[]) {
  mkdirSync('test-results', { recursive: true })
  appendFileSync(LOG, `\n=== ${tc}\n${lines.join('\n')}\n`)
}
