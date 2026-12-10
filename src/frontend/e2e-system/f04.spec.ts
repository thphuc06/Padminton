// F04 Booking cancellation: system and acceptance runs of PA4 TC-47-TC-49 and TC-75 on the local
// stack (#176). DT-2 boundaries: 11:59:59, 12:00:00 and 12:00:01 for an 18:00 booking (C = 6 h).
import { test } from '@playwright/test'

import { API_BASE_URL, api, cancellations, clock, expect, logIn, logOut, publicSlots, READY, record, reset, shots, sql } from './support.ts'

test.describe.configure({ mode: 'serial', timeout: 180_000 })
test.use({ viewport: { width: 1280, height: 900 } })

test.beforeAll(() => {
  expect(READY, 'TEST_PLAYER_PASSWORD, TEST_ADMIN_PASSWORD and SUPABASE_ANON_KEY are needed').toBe(true)
})


test('TC-47: cancellation fails at 12:00:01 for an 18:00 booking, for the owner and an administrator (DT-2 R2, R7)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('f04-cancellation')
  await clock(request, `${D}T12:00:01+07:00`)
  const dir = shots('tc-47')
  const before = cancellations()
  log.push(`pre: D=${D}, clock 12:00:01; bookings ${before.join(' ; ')}`)
  await logIn(page, 'playera')
  await page.goto('/my-bookings')
  const row = page.getByRole('row').filter({ hasText: '18:00–19:00' })
  await expect(row).toBeVisible()
  log.push(`P-04 row W1: ${(await row.innerText()).replace(/\s+/g, ' ')}`)
  await page.screenshot({ path: dir + '1-my-bookings-after-deadline.png', fullPage: true })
  const run1 = await api(request, 'playera', 'POST', '/bookings/1/cancel')
  log.push(`run 1 (R2) Player A cancels W1 at 12:00:01: HTTP ${run1.status} ${JSON.stringify(run1.body?.error ?? run1.body)}`)
  expect(run1.status).toBe(409)
  const run2 = await api(request, 'admin1', 'POST', '/bookings/2/cancel')
  log.push(`run 2 (R7) Admin 1 cancels E1 at 12:00:01: HTTP ${run2.status} ${JSON.stringify(run2.body?.error ?? run2.body)}`)
  expect(run2.status).toBe(409)
  const after = cancellations()
  log.push(`post: bookings ${after.join(' ; ')}; schedule Court 1 18:00=${(await publicSlots(request, D, 1))['18:00']}, Court 2 18:00=${(await publicSlots(request, D, 2))['18:00']}`)
  expect(after).toEqual(before)
  record('TC-47', log)
})

test('TC-48: cancellation fails when the role or ownership does not match the source (DT-2 R4, R9, R5)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('f04-cancellation')
  await clock(request, `${D}T11:59:59+07:00`)
  const dir = shots('tc-48')
  const before = cancellations()
  log.push(`pre: D=${D}, clock 11:59:59; bookings ${before.join(' ; ')}`)
  await logIn(page, 'playerb') // step 1
  await page.goto('/my-bookings')
  await expect(page.getByRole('row').filter({ hasText: '18:00–19:00' })).toHaveCount(0)
  log.push('step 1: Player B\'s P-04 lists neither W1 nor E1')
  await page.screenshot({ path: dir + '1-player-b-bookings.png', fullPage: true })
  const run1 = await api(request, 'playerb', 'POST', '/bookings/1/cancel') // step 2
  log.push(`step 2 run 1 (R4) Player B cancels W1: HTTP ${run1.status} ${run1.body?.error?.code}`)
  expect(run1.status).toBe(403)
  await logOut(page)
  await logIn(page, 'admin1') // step 3
  await page.goto(`/admin/schedule?date=${D}`)
  await page.getByRole('button', { name: /^#B-1 · / }).first().click()
  const details = page.getByRole('dialog', { name: 'Court 1 · 18:00–19:00' })
  await expect(details).toBeVisible()
  await expect(details.getByRole('button', { name: 'Hủy lịch đặt' })).toHaveCount(0)
  log.push(`step 3: A-05 details of W1 show no cancel action: "${(await details.innerText()).replace(/\s+/g, ' ').slice(0, 200)}"`)
  await page.screenshot({ path: dir + '2-admin-w1-details.png' })
  const run2 = await api(request, 'admin1', 'POST', '/bookings/1/cancel') // step 4
  log.push(`step 4 run 2 (R9) Admin 1 cancels W1: HTTP ${run2.status} ${run2.body?.error?.code}`)
  expect(run2.status).toBe(403)
  const run3 = await api(request, 'playerb', 'POST', '/bookings/2/cancel') // step 5
  log.push(`step 5 run 3 (R5) Player B (same name and phone as the customer) cancels E1: HTTP ${run3.status} ${run3.body?.error?.code}`)
  expect(run3.status).toBe(403)
  const after = cancellations() // step 6
  log.push(`step 6: bookings ${after.join(' ; ')}; Court 1 18:00=${(await publicSlots(request, D, 1))['18:00']}, Court 2 18:00=${(await publicSlots(request, D, 2))['18:00']}`)
  expect(after).toEqual(before)
  record('TC-48', log)
})

test('TC-49: cancelling a post\'s linked booking makes the post Court Canceled and Closed (AC-17)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-49')
  await clock(request, `${D}T10:30:00+07:00`)
  const dir = shots('tc-49')
  const postId = sql('select id from public.recruitment_posts')
  const requests = () => sql("select u.email, j.status from public.join_requests j join auth.users u on u.id=j.requester_id order by u.email").split('\n').join(' ; ')
  const post = async () => { const p = await (await request.get(`${API_BASE_URL}/posts/${postId}`)).json(); return `${p.court_status}/${p.recruitment_status}` }
  log.push(`pre: D=${D}, clock 10:30; post ${await post()}; requests ${requests()}`)
  await logIn(page, 'playera')
  await page.goto('/my-bookings')
  const row = page.getByRole('row').filter({ hasText: '19:00–21:00' })
  await expect(row).toContainText('Từ kèo')
  await row.getByRole('button', { name: /^Hủy lịch đặt #B-/ }).click()
  const dialog = page.getByRole('dialog', { name: 'Hủy lịch đặt này?' })
  await page.screenshot({ path: dir + '1-cancel-dialog.png' })
  await dialog.getByRole('button', { name: 'Hủy lịch đặt' }).click()
  await expect(dialog).toBeHidden()
  log.push(`host cancels the linked booking from P-04: bookings ${cancellations().join(' ; ')}`)
  const state = await post()
  log.push(`post now ${state}; requests ${requests()}`)
  expect(state).toBe('court_canceled/closed')
  expect(requests()).toContain('playerd@padminton.vn|invalid')
  expect(requests()).toContain('playerb@padminton.vn|approved')
  await logOut(page)
  await logIn(page, 'playerb')
  await page.goto(`/matches/${postId}`)
  await expect(page.locator('.status-badge').filter({ hasText: /hủy/i }).first()).toBeVisible()
  log.push(`approved participant Player B sees on M-02: ${(await page.locator('.status-badges').first().innerText()).replace(/\s+/g, ' ')}`)
  await page.screenshot({ path: dir + '2-approved-player-sees-canceled.png', fullPage: true })
  record('TC-49', log)
})

test('TC-75: cancellation at exactly 12:00:00 succeeds for the owner and an administrator; a repeat returns the stored result (DT-2 R1, R3, R6, R8)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('f04-cancellation')
  await clock(request, `${D}T12:00:00+07:00`)
  const dir = shots('tc-75')
  await logIn(page, 'playera') // (a) owner through P-04 at 12:00:00
  await page.goto('/my-bookings')
  const row = page.getByRole('row').filter({ hasText: '18:00–19:00' })
  await row.getByRole('button', { name: /^Hủy lịch đặt #B-/ }).click()
  const dialog = page.getByRole('dialog', { name: 'Hủy lịch đặt này?' })
  await expect(dialog).toContainText('12:00')
  await page.screenshot({ path: dir + '1-owner-cancel-dialog.png' })
  await dialog.getByRole('button', { name: 'Hủy lịch đặt' }).click()
  await expect(dialog).toBeHidden()
  await page.getByRole('button', { name: 'Đã qua & đã hủy' }).click()
  await expect(page.getByRole('row').filter({ hasText: '18:00–19:00' })).toContainText('Đã hủy')
  await page.screenshot({ path: dir + '2-owner-canceled.png', fullPage: true })
  log.push(`(a) Player A cancels W1 from P-04 at 12:00:00: ${cancellations()[0]}`)
  const b = await api(request, 'admin2', 'POST', '/bookings/2/cancel') // (b) admin2, entered by admin1
  log.push(`(b) Admin 2 cancels E1 (entered by Admin 1) at 12:00:00: HTTP ${b.status} status=${b.body?.status} canceled_by=${b.body?.canceled_by}`)
  expect(b.status).toBe(200)
  const first = cancellations()
  log.push(`after the first requests: ${first.join(' ; ')}`)
  await clock(request, `${D}T12:30:00+07:00`) // repeats after the deadline
  const ra = await api(request, 'playera', 'POST', '/bookings/1/cancel')
  const rb = await api(request, 'admin2', 'POST', '/bookings/2/cancel')
  log.push(`repeat at 12:30: Player A HTTP ${ra.status} (${ra.body?.status}), Admin 2 HTTP ${rb.status} (${rb.body?.status})`)
  expect([ra.status, rb.status]).toEqual([200, 200])
  const second = cancellations()
  log.push(`after the repeats (unchanged): ${second.join(' ; ')}`)
  expect(second).toEqual(first)
  const s1 = (await publicSlots(request, D, 1))['18:00']
  const s2 = (await publicSlots(request, D, 2))['18:00']
  log.push(`schedule after cancellation: Court 1 18:00=${s1}, Court 2 18:00=${s2}`)
  expect([s1, s2]).toEqual(['available', 'available'])
  record('TC-75', log)
})
