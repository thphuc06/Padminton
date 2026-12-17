// F09 Confirm court booking from a recruitment post: system and acceptance runs of PA4 TC-63-TC-66
// and TC-86 on the local stack (#175). TC-63 and TC-86 follow specifications 4.2.13 and 4.2.20;
// TC-64-TC-66 have no 4.2 specification, so they follow DT-3 (Table 3.2c) and AC-45e, AC-46,
// AC-47 and AC-48. Scenario f09-hold: Player A's post P holds Court 2, 19:00-21:00 on D
// (deadline 13:00), h = 4 and q = 2 (Players B and C Approved), so p = 6 and the quote is
// VND 300,000 (two peak slots).
import { test, type APIRequestContext, type Page } from '@playwright/test'

import { api, claims, clock, expect, logIn, publicSlots, READY, record, reset, shots, sql } from './support.ts'

test.describe.configure({ mode: 'serial', timeout: 300_000 })
test.use({ viewport: { width: 1280, height: 900 } })

test.beforeAll(() => {
  expect(READY, 'TEST_PLAYER_PASSWORD, TEST_ADMIN_PASSWORD and SUPABASE_ANON_KEY are needed').toBe(true)
})

const oneLine = (text: string, max = 260) => text.replace(/\s+/g, ' ').trim().slice(0, max)
const err = (r: { status: number; body: { error?: { code?: string; fields?: { code: string }[] } } | null }) =>
  `HTTP ${r.status} ${r.body?.error?.code ?? ''}${r.body?.error?.fields?.length ? ' ' + r.body.error.fields.map((f) => f.code).join(',') : ''}`.trim()
const postId = () => Number(sql("select id from public.recruitment_posts where title = 'Post P - Friday doubles'"))
/** id|kind|status|deadline of P's claim, the number of bookings and of soft locks. */
const holdState = (id: number) => sql(
  `select c.id || '|' || c.kind || '|' || c.status || '|' || coalesce(to_char(c.expires_at at time zone 'Asia/Ho_Chi_Minh', 'HH24:MI:SS'), '-') || '|bookings=' || (select count(*) from public.bookings) || '|soft_locks=' || (select count(*) from public.court_claims where kind = 'soft_lock') from public.recruitment_posts p join public.court_claims c on c.id = p.claim_id where p.id = ${id}`,
)
const booking = () => sql(
  "select b.claim_id || '|' || co.name || '|' || to_char(lower(c.period) at time zone 'Asia/Ho_Chi_Minh', 'HH24:MI') || '-' || to_char(upper(c.period) at time zone 'Asia/Ho_Chi_Minh', 'HH24:MI') || '|p=' || b.headcount || '|' || b.total_price || '|' || b.source from public.bookings b join public.court_claims c on c.id = b.claim_id join public.courts co on co.id = c.court_id",
)
const body = (D: string, from = '19:00', to = '21:00', headcount = 6, total = 300000) =>
  ({ court_id: 2, start: `${D}T${from}:00+07:00`, end: `${D}T${to}:00+07:00`, headcount, accepted_total: total })

async function state(request: APIRequestContext, id: number) {
  const p = (await api(request, 'guest', 'GET', `/posts/${id}`)).body
  return `${p.court_status}/${p.recruitment_status} deadline=${p.hold_expires_at?.slice(11, 19) ?? '-'}`
}

/** M-04 "Sân" card → "Xác nhận đặt sân" modal (UC-15 steps 1-2). */
async function openConfirm(page: Page, id: number) {
  await page.goto(`/my-matches/${id}`)
  const card = page.getByRole('region', { name: 'Sân' })
  await card.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  const modal = page.getByRole('dialog', { name: 'Xác nhận đặt sân?' })
  await expect(modal).toBeVisible()
  return modal
}

test('TC-63: conversion fails for another player, a partial interval or p < h + q (DT-3 R3, R6, R7)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('f09-hold')
  await clock(request, `${D}T10:30:00+07:00`)
  const dir = shots('tc-63')
  const P = postId()
  const before = claims()
  log.push(`pre: D=${D}, clock 10:30; P ${await state(request, P)}; hold ${holdState(P)}`)

  const run1 = await api(request, 'playerb', 'POST', `/posts/${P}/booking`, body(D)) // step 1
  log.push(`step 1 run 1 (R3) Player B converts P's hold: ${err(run1)}`)
  expect(run1.status).toBe(403)
  const run2 = await api(request, 'playera', 'POST', `/posts/${P}/booking`, body(D, '19:00', '20:00', 6, 150000)) // step 2
  log.push(`step 2 run 2 (R6) Player A converts 19:00–20:00 only: ${err(run2)}`)
  expect(run2.status).toBeGreaterThanOrEqual(400)
  expect(run2.status).not.toBe(403)

  await logIn(page, 'playera') // step 3, run 3 (R7)
  const writes: string[] = []
  page.on('request', (r) => { if (r.method() === 'POST' && r.url().endsWith(`/posts/${P}/booking`)) writes.push(r.url()) })
  const modal = await openConfirm(page, P)
  await expect(modal.getByLabel('Số người chơi')).toHaveValue('6')
  await expect(modal).toContainText('300.000 đ')
  await modal.getByLabel('Số người chơi').fill('5')
  await modal.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  const message = modal.getByText('Số người chơi phải ít nhất bằng nhóm của bạn cộng số người đã được duyệt.')
  await expect(message).toBeVisible()
  await page.screenshot({ path: dir + '1-headcount-5.png' })
  const run3 = await api(request, 'playera', 'POST', `/posts/${P}/booking`, body(D, '19:00', '21:00', 5))
  log.push(`step 3 run 3 (R7): M-04 prefilled p = 6 and VND 300,000; p = 5 shows "${await message.innerText()}" and sends ${writes.length} request(s); the same request sent directly: ${err(run3)}`)
  expect(writes).toEqual([])
  expect(run3.status).toBe(422)
  await modal.getByRole('button', { name: 'Quay lại' }).click()

  const after = claims() // step 4
  const slot = (await publicSlots(request, D, 2))['19:00']
  log.push(`step 4: P ${await state(request, P)}; hold ${holdState(P)}; Court 2 19:00 = ${slot}; claims unchanged: ${JSON.stringify(after) === JSON.stringify(before)}`)
  expect(await state(request, P)).toBe('held/full deadline=13:00:00')
  expect(slot).toBe('held/recruitment_hold')
  expect(after).toEqual(before)
  await page.screenshot({ path: dir + '2-post-still-held.png', fullPage: true })
  record('TC-63', log)
})

test('TC-64: conversion fails when the hold has expired or the price has changed (DT-3 R5, R8; AC-47, AC-48)', async ({ page, request }) => {
  const log: string[] = []
  let D = reset('f09-hold') // run 1: the hold expires at 13:00:00
  await clock(request, `${D}T12:59:00+07:00`)
  const dir = shots('tc-64')
  let P = postId()
  log.push(`run 1 pre: D=${D}, clock 12:59 (modal opened); P ${await state(request, P)}; hold ${holdState(P)}`)
  await logIn(page, 'playera')
  let modal = await openConfirm(page, P)
  await clock(request, `${D}T13:00:00+07:00`)
  const answer = page.waitForResponse((r) => r.request().method() === 'POST' && r.url().endsWith(`/posts/${P}/booking`))
  await modal.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  const response = await answer
  const code = ((await response.json()) as { error?: { code?: string } }).error?.code
  // The modal closes as soon as the page reloads the post (onStale), so the reason stays on the
  // page as the M-04 notice instead of inside the modal.
  const notice = page.getByText('Kèo không còn sân: hạn giữ sân đã qua mà chưa xác nhận đặt sân.')
  await expect(notice).toBeVisible()
  await expect(page.getByText('Hết hạn giữ sân').first()).toBeVisible()
  await page.screenshot({ path: dir + '1-hold-expired.png', fullPage: true })
  log.push(`run 1 (R5) confirm at 13:00:00: HTTP ${response.status()} ${code}; M-04 shows "Hết hạn giữ sân" and "${oneLine(await notice.innerText(), 120)}"; P ${await state(request, P)}; hold ${holdState(P)}`)
  expect([response.status(), code]).toEqual([409, 'hold_expired'])
  expect(await state(request, P)).toBe('hold_expired/closed deadline=13:00:00')
  expect(booking()).toBe('')

  D = reset('f09-hold') // run 2: the peak price changes after the quote was shown
  await clock(request, `${D}T10:30:00+07:00`)
  P = postId()
  modal = await openConfirm(page, P)
  await expect(modal).toContainText('300.000 đ')
  const price = await api(request, 'admin1', 'PUT', '/admin/prices', {
    base_price: 120000, price_rules: [{ start: '17:00', end: '21:00', price: 160000 }],
  })
  log.push(`run 2 pre: D=${D}, clock 10:30; modal shows VND 300,000; Admin 1 sets the peak price to VND 160,000: HTTP ${price.status}`)
  expect(price.status).toBe(200)
  await modal.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  const changed = modal.getByRole('alert').filter({ hasText: 'Giá sân vừa thay đổi thành 320.000 đ' })
  await expect(changed).toBeVisible()
  await expect(modal).toContainText('320.000 đ')
  log.push(`run 2 (R8) confirm at the old price: "${await changed.innerText()}", new total VND 320,000 shown; bookings ${booking() || 'none'}; hold ${holdState(P)}`)
  expect(booking()).toBe('')
  await page.screenshot({ path: dir + '2-new-quote.png' })
  await modal.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  await expect(page.getByText(/Đã đặt sân cho kèo: #B-\d+/)).toBeVisible()
  log.push(`run 2: confirming again accepts VND 320,000: booking ${booking()}; P ${await state(request, P)}`)
  expect(booking()).toMatch(/\|Court 2\|19:00-21:00\|p=6\|320000\|web$/)
  await page.screenshot({ path: dir + '3-accepted-again.png', fullPage: true })
  record('TC-64', log)
})

test('TC-65: conversion succeeds when the court was suspended after the hold was created (DT-3 R2, AC-45e)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('f09-hold')
  await clock(request, `${D}T10:30:00+07:00`)
  const dir = shots('tc-65')
  const P = postId()
  const suspend = await api(request, 'admin1', 'PUT', '/admin/courts/2', { name: 'Court 2', status: 'suspended' })
  log.push(`pre: D=${D}, clock 10:30; P ${await state(request, P)}; Admin 1 suspends Court 2: HTTP ${suspend.status}; Court 2 18:00 = ${(await publicSlots(request, D, 2))['18:00']}`)
  expect(suspend.status).toBe(200)

  await logIn(page, 'playera')
  const modal = await openConfirm(page, P)
  await modal.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  await expect(page.getByText(/Đã đặt sân cho kèo: #B-\d+/)).toBeVisible()
  await page.screenshot({ path: dir + '1-converted-on-suspended-court.png', fullPage: true })
  const hold = holdState(P)
  log.push(`conversion: booking ${booking()}; hold ${hold}; P ${await state(request, P)}; Court 2 19:00 = ${(await publicSlots(request, D, 2))['19:00']}`)
  expect(booking()).toMatch(/\|Court 2\|19:00-21:00\|p=6\|300000\|web$/)
  expect(hold).toMatch(/\|booking\|active\|-\|bookings=1\|soft_locks=0$/)
  expect(await state(request, P)).toBe('court_secured/full deadline=-')
  record('TC-65', log)
})

test('TC-66: a repeated conversion returns the existing booking (DT-3 R4, AC-46)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('f09-hold')
  await clock(request, `${D}T10:30:00+07:00`)
  const dir = shots('tc-66')
  const P = postId()
  log.push(`pre: D=${D}, clock 10:30; P ${await state(request, P)}`)

  const [first, second] = await Promise.all([ // a double click: two requests at the same moment
    api(request, 'playera', 'POST', `/posts/${P}/booking`, body(D)),
    api(request, 'playera', 'POST', `/posts/${P}/booking`, body(D)),
  ])
  log.push(`two concurrent submissions: HTTP ${first.status} #${first.body?.id}, HTTP ${second.status} #${second.body?.id}`)
  expect(first.body.id).toBe(second.body.id)
  const third = await api(request, 'playera', 'POST', `/posts/${P}/booking`, body(D))
  log.push(`a third submission later: HTTP ${third.status} #${third.body?.id} ${third.body?.status}; bookings ${booking()}; hold ${holdState(P)}`)
  expect(third.body.id).toBe(first.body.id)
  expect(sql('select count(*) from public.bookings')).toBe('1')

  await logIn(page, 'playera')
  await page.goto(`/my-matches/${P}`)
  await expect(page.getByRole('region', { name: 'Sân' }).getByRole('button', { name: 'Xác nhận đặt sân' })).toHaveCount(0)
  await page.goto('/my-bookings')
  const rows = page.getByRole('row').filter({ hasText: '19:00–21:00' })
  await expect(rows).toHaveCount(1)
  log.push(`M-04 offers no "Xác nhận đặt sân"; P-04 lists one row: "${oneLine(await rows.innerText())}"`)
  await page.screenshot({ path: dir + '1-one-booking.png', fullPage: true })
  record('TC-66', log)
})

test('TC-86: the host converts the exact hold with p = h + q (DT-3 R1, AC-45a)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('f09-hold')
  await clock(request, `${D}T11:00:00+07:00`)
  const dir = shots('tc-86')
  const P = postId()
  const holds = () => sql("select count(*) from public.court_claims c join auth.users u on u.id = c.owner_id where u.email = 'playera@padminton.vn' and c.kind = 'temporary_hold' and c.status = 'active'")
  const validBefore = holds()
  log.push(`pre: D=${D}, clock 11:00; P ${await state(request, P)}; hold ${holdState(P)}; valid holds of A ${validBefore}`)

  await logIn(page, 'playera')
  const modal = await openConfirm(page, P) // step 1
  await expect(modal).toContainText('Court 2')
  await expect(modal).toContainText('19:00–21:00')
  await expect(modal.getByLabel('Số người chơi')).toHaveValue('6') // step 2
  await expect(modal).toContainText('300.000 đ')
  log.push(`steps 1-2: modal "${oneLine(await modal.innerText(), 200)}"`)
  await page.screenshot({ path: dir + '1-confirm-modal.png' })
  await modal.getByRole('button', { name: 'Xác nhận đặt sân' }).click() // step 3
  const done = page.getByText(/Đã đặt sân cho kèo: #B-\d+/)
  await expect(done).toBeVisible()
  log.push(`step 3: "${await done.innerText()}"; booking ${booking()}; hold ${holdState(P)}; valid holds of A ${validBefore} -> ${holds()}`)
  expect(booking()).toMatch(/\|Court 2\|19:00-21:00\|p=6\|300000\|web$/)
  expect(holdState(P)).toMatch(/\|booking\|active\|-\|bookings=1\|soft_locks=0$/)
  expect(holds()).toBe(String(Number(validBefore) - 1))
  await page.screenshot({ path: dir + '2-court-secured.png', fullPage: true })

  await page.goto(`/matches/${P}`) // step 4
  await expect(page.getByText('Đã đặt sân').first()).toBeVisible()
  const slot = (await publicSlots(request, D, 2))['19:00']
  log.push(`step 4: M-02 shows "Đã đặt sân"; P ${await state(request, P)}; Court 2 19:00 = ${slot}`)
  expect(await state(request, P)).toBe('court_secured/full deadline=-')
  expect(slot).toBe('booked')
  await page.goto(`/courts/2?date=${D}`)
  await page.screenshot({ path: dir + '3-schedule-booked.png', fullPage: true })
  record('TC-86', log)
})
