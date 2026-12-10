// F03 Direct court booking: system and acceptance runs of PA4 TC-40-TC-46, TC-74 and TC-85
// on the local stack (#176). Each case resets the data with its scenario folder, sets the test
// clock, follows the steps in the browser and through the API, and checks the database.
import { randomUUID } from 'node:crypto'

import { test } from '@playwright/test'

import { api, claims, clock, expect, iv, logIn, publicSlots, READY, record, reset, shots, slot, sql } from './support.ts'

test.describe.configure({ mode: 'serial', timeout: 180_000 })
test.use({ viewport: { width: 1280, height: 900 } })

test.beforeAll(() => {
  expect(READY, 'TEST_PLAYER_PASSWORD, TEST_ADMIN_PASSWORD and SUPABASE_ANON_KEY are needed').toBe(true)
})

test('TC-40: Player B cannot book over Player A\'s recruitment hold (DT-1 R6)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-40-41')
  await clock(request, `${D}T10:30:00+07:00`)
  const dir = shots('tc-40')
  const before = claims()
  log.push(`pre: D=${D}, clock 10:30; claims: ${before.join(' ; ')}`)

  await logIn(page, 'playerb') // step 1
  await page.goto(`/courts/2?date=${D}`) // step 2
  await expect(slot(page, '19:00')).toContainText('Giữ cho kèo')
  await slot(page, '19:00').click() // step 3
  const modal = page.getByRole('dialog', { name: 'Khung giờ 19:00–20:00 đang được giữ' })
  await expect(modal).toContainText('đang được giữ tạm cho một kèo tuyển người')
  await expect(modal).toContainText('không hiển thị ai đang giữ')
  await expect(modal).not.toContainText('Nguyen Van An')
  await expect(page.getByRole('link', { name: 'Đặt sân ngay' })).toHaveCount(0)
  log.push(`step 3: held modal "${(await modal.innerText()).replace(/\s+/g, ' ').slice(0, 160)}…"; no "Đặt sân ngay"`)
  await page.screenshot({ path: dir + '1-held-modal.png' })
  await page.keyboard.press('Escape')

  const r = await api(request, 'playerb', 'PUT', `/booking-attempts/${randomUUID()}`, iv(2, D, '19:00', '21:00')) // step 4
  log.push(`step 4: PUT /booking-attempts as Player B -> HTTP ${r.status} ${JSON.stringify(r.body?.error ?? r.body)}`)
  expect(r.status).toBe(409)

  const slots = await publicSlots(request, D, 2) // step 5
  log.push(`step 5: schedule Court 2 19:00=${slots['19:00']} 20:00=${slots['20:00']}`)
  expect([slots['19:00'], slots['20:00']]).toEqual(['held/recruitment_hold', 'held/recruitment_hold'])
  const postId = sql('select id from public.recruitment_posts')
  await page.goto(`/matches/${postId}`)
  await expect(page.locator('main')).toContainText('Sân đang giữ – chưa đặt chính thức.')
  await expect(page.locator('main')).toContainText('13:00')
  await page.screenshot({ path: dir + '2-post-still-held.png', fullPage: true })
  const after = claims()
  log.push(`post: claims ${after.join(' ; ')}`)
  expect(after).toEqual(before)
  record('TC-40', log)
})

test('TC-41: Player A cannot book over their own hold, exactly or partially (AC-12a, AC-12b)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-40-41')
  await clock(request, `${D}T10:30:00+07:00`)
  const dir = shots('tc-41')
  const before = claims()
  await logIn(page, 'playera')
  await page.goto(`/courts/2?date=${D}`)
  await slot(page, '19:00').click()
  await expect(page.getByRole('dialog', { name: 'Khung giờ 19:00–20:00 đang được giữ' })).toBeVisible()
  await page.screenshot({ path: dir + '1-own-hold-modal.png' })
  await page.keyboard.press('Escape')
  for (const [run, to] of [['a exact 19:00-21:00', '21:00'], ['b partial 19:00-20:00', '20:00']] as const) {
    const r = await api(request, 'playera', 'PUT', `/booking-attempts/${randomUUID()}`, iv(2, D, '19:00', to))
    log.push(`run ${run}: PUT /booking-attempts as Player A -> HTTP ${r.status} ${JSON.stringify(r.body?.error ?? r.body)}`)
    expect(r.status).toBe(409)
  }
  const after = claims()
  log.push(`post: claims ${after.join(' ; ')} (hold unchanged, deadline 13:00)`)
  expect(after).toEqual(before)
  record('TC-41', log)
})

test('TC-42: booking fails for a past start, outside the hours and over a Confirmed booking', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-42')
  await clock(request, `${D}T10:30:00+07:00`)
  const dir = shots('tc-42')
  const before = claims()
  await logIn(page, 'playera')
  await page.goto(`/courts/1?date=${D}`)
  await expect(slot(page, '09:00')).toContainText('Đã qua')
  await expect(slot(page, '18:00')).toContainText('Đã đặt')
  await page.screenshot({ path: dir + '1-schedule.png', fullPage: true })
  const runs: [string, ReturnType<typeof iv>, number][] = [
    ['1 (R2) start 09:00 has passed', iv(1, D, '09:00', '10:00'), 422],
    ['2 (R3) 21:00-23:00 outside 05:00-22:00', iv(1, D, '21:00', '23:00'), 422],
    ['3 (R5) 18:00-19:00 overlaps Player B\'s booking', iv(1, D, '18:00', '19:00'), 409],
  ]
  for (const [run, body, expected] of runs) {
    const r = await api(request, 'playera', 'PUT', `/booking-attempts/${randomUUID()}`, body)
    log.push(`run ${run}: HTTP ${r.status} ${JSON.stringify(r.body?.error ?? r.body)}`)
    expect(r.status).toBe(expected)
  }
  // The same run 3 through the UI: opening P-03 for the booked interval shows the conflict.
  await page.goto(`/bookings/new?court_id=1&start=${encodeURIComponent(`${D}T18:00:00+07:00`)}&end=${encodeURIComponent(`${D}T19:00:00+07:00`)}`)
  const conflict = page.getByRole('dialog', { name: 'Không đặt được sân' })
  await expect(conflict).toBeVisible()
  log.push(`run 3 UI: "${(await conflict.innerText()).replace(/\s+/g, ' ').slice(0, 160)}"`)
  await page.screenshot({ path: dir + '2-conflict.png' })
  const after = claims()
  log.push(`post: claims ${after.join(' ; ')}`)
  expect(after).toEqual(before)
  record('TC-42', log)
})

test('TC-43: headcount 0 and 1.5 are rejected; 1 and 9 are accepted (DT-1 R7, R1)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset()
  await clock(request, `${D}T10:00:00+07:00`)
  const dir = shots('tc-43')
  await logIn(page, 'playera')
  await page.goto(`/courts/1?date=${D}`)
  await slot(page, '18:00').click()
  await page.getByRole('link', { name: 'Đặt sân ngay' }).click()
  await expect(page.getByRole('timer')).toBeVisible()
  const field = page.getByLabel('Số người chơi')
  const confirm = page.getByRole('button', { name: 'Xác nhận đặt sân' })
  for (const value of ['0', '1.5']) {
    await field.fill(value)
    await expect(page.getByText('Nhập số nguyên từ 1 đến 32.767.')).toBeVisible()
    await expect(confirm).toBeDisabled()
    await expect(page).toHaveURL(/\/bookings\/new/)
    log.push(`run 1 UI headcount ${value}: field error "Nhập số nguyên từ 1 đến 32.767.", "Xác nhận đặt sân" disabled, no booking`)
    await page.screenshot({ path: dir + `1-headcount-${value.replace('.', '_')}.png` })
  }
  const lock = await api(request, 'playerb', 'PUT', '/booking-attempts/' + randomUUID(), iv(2, D, '18:00', '19:00'))
  const lockOp = sql(`select operation_id from public.soft_locks where claim_id = ${lock.body.lock_id}`)
  for (const headcount of [0, 1.5]) {
    const r = await api(request, 'playerb', 'POST', `/booking-attempts/${lock.body.lock_id}/confirm`,
      { operation_id: lockOp, headcount, accepted_total: lock.body.total })
    log.push(`run 1 API headcount ${headcount}: HTTP ${r.status} ${JSON.stringify(r.body?.error?.fields ?? r.body?.error ?? r.body)}`)
    expect(r.status).toBe(422)
  }
  await field.fill('1') // run 2: headcount 1 through the UI
  await confirm.click()
  await expect(page).toHaveURL(/\/my-bookings/)
  log.push('run 2 UI headcount 1: booking created')
  await page.screenshot({ path: dir + '2-headcount-1-booked.png', fullPage: true })
  const nine = await api(request, 'playera', 'PUT', '/booking-attempts/' + randomUUID(), iv(3, D, '18:00', '19:00'))
  expect(nine.status).toBe(200)
  const op9 = sql(`select operation_id from public.soft_locks where claim_id = ${nine.body.lock_id}`)
  const r9 = await api(request, 'playera', 'POST', `/booking-attempts/${nine.body.lock_id}/confirm`,
    { operation_id: op9, headcount: 9, accepted_total: nine.body.total })
  log.push(`run 2 API headcount 9: HTTP ${r9.status} headcount=${r9.body?.headcount} total=${r9.body?.total_price}`)
  expect(r9.status).toBe(201)
  log.push(`post: claims ${claims().join(' ; ')}`)
  record('TC-43', log)
})

test('TC-44: a price change after the quote creates no booking and shows the new quote (DT-1 R8)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset()
  await clock(request, `${D}T10:00:00+07:00`)
  const dir = shots('tc-44')
  await logIn(page, 'playera')
  await page.goto(`/courts/1?date=${D}`)
  await slot(page, '18:00').click()
  await page.getByRole('link', { name: 'Đặt sân ngay' }).click()
  await expect(page.getByRole('timer')).toBeVisible()
  await expect(page.locator('main')).toContainText('150.000 đ')
  log.push('quote on P-03: 18:00-19:00 VND 150,000 (peak)')
  const change = await api(request, 'admin1', 'PUT', '/admin/prices',
    { base_price: 120000, price_rules: [{ start: '17:00', end: '21:00', price: 160000 }] })
  log.push(`admin changes the peak price to VND 160,000: HTTP ${change.status}`)
  expect(change.status).toBe(200)
  await page.getByLabel('Số người chơi').fill('4')
  await page.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  await expect(page.getByText('Giá đã thay đổi. Vui lòng kiểm tra tổng mới và xác nhận lại.')).toBeVisible()
  await expect(page.locator('main')).toContainText('160.000 đ')
  log.push('confirm at the old price: "Giá đã thay đổi…", new total VND 160,000 shown, still on P-03')
  await page.screenshot({ path: dir + '1-price-changed.png', fullPage: true })
  const noBooking = sql('select count(*) from public.bookings')
  log.push(`bookings after the rejected confirmation: ${noBooking}`)
  expect(noBooking).toBe('0')
  await page.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  await expect(page).toHaveURL(/\/my-bookings/)
  const row = page.getByRole('row').filter({ hasText: '18:00–19:00' })
  await expect(row).toContainText('160.000 đ')
  log.push(`renewed acceptance: ${(await row.innerText()).replace(/\s+/g, ' ')}`)
  await page.screenshot({ path: dir + '2-renewed-acceptance.png', fullPage: true })
  record('TC-44', log)
})

test('TC-45: another player cannot use Player A\'s soft lock (AC-14)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset()
  await clock(request, `${D}T10:00:00+07:00`)
  const dir = shots('tc-45')
  await logIn(page, 'playera')
  await page.goto(`/courts/1?date=${D}`)
  await slot(page, '18:00').click()
  await page.getByRole('link', { name: 'Đặt sân ngay' }).click()
  await expect(page.getByRole('timer')).toBeVisible()
  const lockId = sql("select id from public.court_claims where kind = 'soft_lock'")
  const opId = sql(`select operation_id from public.soft_locks where claim_id = ${lockId}`)
  const before = claims()
  log.push(`Player A holds soft lock ${lockId}: ${before.join(' ; ')}`)
  const confirm = await api(request, 'playerb', 'POST', `/booking-attempts/${lockId}/confirm`,
    { operation_id: opId, headcount: 4, accepted_total: 150000 })
  log.push(`Player B confirms with A's lock and operation: HTTP ${confirm.status} ${JSON.stringify(confirm.body?.error ?? confirm.body)}`)
  expect(confirm.status).toBe(403)
  const release = await api(request, 'playerb', 'DELETE', `/booking-attempts/${opId}/${lockId}`)
  log.push(`Player B releases A's lock: HTTP ${release.status}`)
  expect(release.status).toBe(403)
  const other = await api(request, 'playerb', 'PUT', `/booking-attempts/${randomUUID()}`, iv(1, D, '18:00', '19:00'))
  log.push(`Player B starts the same interval: HTTP ${other.status} ${other.body?.error?.code ?? ''}`)
  expect(other.status).toBe(409)
  expect(claims()).toEqual(before)
  log.push('A\'s lock unchanged')
  await page.getByLabel('Số người chơi').fill('4')
  await page.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  await expect(page).toHaveURL(/\/my-bookings/)
  log.push(`Player A then confirms: booking created; claims ${claims().join(' ; ')}`)
  await page.screenshot({ path: dir + '1-owner-confirms.png', fullPage: true })
  record('TC-45', log)
})

test('TC-46: a player and an administrator compete for one interval; exactly one booking (AC-24)', async ({ request }) => {
  const log: string[] = []
  const D = reset()
  await clock(request, `${D}T10:00:00+07:00`)
  for (const hour of ['16', '17', '18', '19', '20']) {
    const body = iv(4, D, `${hour}:00`, `${String(Number(hour) + 1)}:00`)
    const [player, admin] = await Promise.all([
      api(request, 'playerb', 'PUT', `/booking-attempts/${randomUUID()}`, body),
      api(request, 'admin1', 'PUT', `/admin/booking-attempts/${randomUUID()}`, body),
    ])
    const statuses = [player.status, admin.status].sort()
    log.push(`Court 4 ${hour}:00: player HTTP ${player.status}, admin HTTP ${admin.status}`)
    expect(statuses).toEqual([200, 409])
    const winner = player.status === 200 ? player : admin
    const who = player.status === 200 ? 'playerb' : 'admin1'
    const op = sql(`select operation_id from public.soft_locks where claim_id = ${winner.body.lock_id}`)
    const path = who === 'playerb' ? `/booking-attempts/${winner.body.lock_id}/confirm` : `/admin/booking-attempts/${winner.body.lock_id}/confirm`
    const data = who === 'playerb'
      ? { operation_id: op, headcount: 4, accepted_total: winner.body.total }
      : { operation_id: op, headcount: 4, accepted_total: winner.body.total, source: 'telephone', customer_name: 'Tran Van Nam', customer_contact: '0909000000' }
    const done = await api(request, who, 'POST', path, data)
    expect(done.status).toBe(201)
  }
  const bookings = sql("select count(*) from public.bookings b join public.court_claims c on c.id=b.claim_id join public.courts co on co.id=c.court_id where co.name='Court 4' and c.status='active'")
  log.push(`post: active bookings on Court 4 = ${bookings} (one per interval); claims ${claims().join(' ; ')}`)
  expect(bookings).toBe('5')
  record('TC-46', log)
})

test('TC-85: a booking that starts when another ends is valid (UC-14 A1)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-85')
  await clock(request, `${D}T10:00:00+07:00`)
  const dir = shots('tc-85')
  await logIn(page, 'playera')
  await page.goto(`/courts/1?date=${D}`) // step 1
  await expect(slot(page, '17:00')).toContainText('Đã đặt')
  await expect(slot(page, '18:00')).toContainText('Còn trống')
  await page.screenshot({ path: dir + '1-schedule.png', fullPage: true })
  await slot(page, '18:00').click() // step 2
  await page.getByRole('link', { name: 'Đặt sân ngay' }).click()
  await expect(page.getByRole('timer')).toBeVisible()
  log.push(`step 2: soft lock issued (UC-14 valid); claims ${claims().join(' ; ')}`)
  await page.getByLabel('Số người chơi').fill('2') // step 3
  await expect(page.locator('main')).toContainText('150.000 đ')
  await page.screenshot({ path: dir + '2-quote.png', fullPage: true })
  await page.getByRole('button', { name: 'Xác nhận đặt sân' }).click() // step 4
  await expect(page).toHaveURL(/\/my-bookings/)
  const row = page.getByRole('row').filter({ hasText: '18:00–19:00' })
  await expect(row).toContainText('150.000 đ')
  log.push(`step 4: ${(await row.innerText()).replace(/\s+/g, ' ')}`)
  await page.screenshot({ path: dir + '3-booked.png', fullPage: true })
  const after = claims()
  log.push(`post: claims ${after.join(' ; ')}`)
  expect(after.filter((c) => c.startsWith('booking|active')).length).toBe(2)
  record('TC-85', log)
})

test('TC-74: Player A books Court 1, 16:00-18:00 on D before the soft lock expires (AC-09)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset()
  await clock(request, `${D}T10:00:00+07:00`)
  const dir = shots('tc-74')
  await logIn(page, 'playera')
  await page.goto(`/courts/1?date=${D}`) // step 1
  await expect(slot(page, '16:00')).toContainText('Còn trống')
  await expect(slot(page, '16:00')).toContainText('120.000 đ')
  await expect(slot(page, '17:00')).toContainText('Còn trống')
  await expect(slot(page, '17:00')).toContainText('150.000 đ')
  await page.screenshot({ path: dir + '1-schedule.png', fullPage: true })
  await slot(page, '16:00').click() // step 2
  await slot(page, '17:00').click()
  await page.screenshot({ path: dir + '2a-selected.png' })
  await page.getByRole('link', { name: 'Đặt sân ngay' }).click()
  await expect(page.getByRole('timer')).toContainText('Giữ chỗ còn 15:00')
  const held = await publicSlots(request, D, 1)
  log.push(`step 2: other users see 16:00=${held['16:00']} 17:00=${held['17:00']}`)
  expect([held['16:00'], held['17:00']]).toEqual(['held/soft_lock', 'held/soft_lock'])
  await page.getByLabel('Số người chơi').fill('4') // step 3
  await expect(page.locator('.field--invalid')).toHaveCount(0)
  await expect(page.getByText('270.000 đ').first()).toBeVisible() // step 4
  await page.screenshot({ path: dir + '3-confirm-page.png', fullPage: true })
  await page.getByRole('button', { name: 'Xác nhận đặt sân' }).click() // step 5
  await expect(page).toHaveURL(/\/my-bookings/)
  const row = page.getByRole('row').filter({ hasText: '16:00–18:00' }) // step 6
  await expect(row).toContainText('Court 1')
  await expect(row).toContainText('270.000 đ')
  await expect(row).toContainText(/#B-\d+/)
  log.push(`step 6: ${(await row.innerText()).replace(/\s+/g, ' ')}`)
  await page.screenshot({ path: dir + '4-my-bookings.png', fullPage: true })
  const booked = await publicSlots(request, D, 1)
  expect([booked['16:00'], booked['17:00']]).toEqual(['booked', 'booked'])
  await page.goto(`/courts/1?date=${D}`)
  await expect(slot(page, '16:00')).toContainText('Đã đặt')
  await page.screenshot({ path: dir + '5-schedule-booked.png', fullPage: true })
  const after = claims()
  log.push(`post: claims ${after.join(' ; ')}; soft lock converted: ${sql('select count(*) from public.soft_locks where converted_at is not null')}`)
  expect(after).toEqual(['booking|active|16:00|18:00|Court 1|playera@padminton.vn|-'])
  record('TC-74', log)
})
