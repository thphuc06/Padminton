// F02 Court schedule: acceptance run of PA4 TC-73 (specification 4.2.15, AC-07) on the local
// stack (#175). Scenario tc-73: one claim of each kind on Court 1, date D; clock 10:30.
import { randomUUID } from 'node:crypto'

import { test } from '@playwright/test'

import { API_BASE_URL, api, claims, clock, expect, iv, publicSlots, READY, record, reset, shots, slot } from './support.ts'

test.describe.configure({ mode: 'serial', timeout: 180_000 })
test.use({ viewport: { width: 1280, height: 900 } })

test.beforeAll(() => {
  expect(READY, 'TEST_PLAYER_PASSWORD, TEST_ADMIN_PASSWORD and SUPABASE_ANON_KEY are needed').toBe(true)
})

// Names and contact data that a guest must never see (BR-16): the three players and the
// external customer of the scenario, and the administrator who entered the booking.
const PRIVATE = [
  'Nguyen Van An', 'Le Minh Khoa', 'Tran Thi Cuc', '0901000001', '0901111222', '0901000003',
  'Nguyễn Văn An', '0901 234 567', 'Admin 1', 'admin1@', 'playera@', 'playerb@', 'playerc@',
]

test('TC-73: a guest sees exactly one label per slot and no private data (AC-07)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-73')
  const dir = shots('tc-73')
  await clock(request, `${D}T10:25:00+07:00`) // Player B's soft lock is issued by the server clock
  const lock = await api(request, 'playerb', 'PUT', `/booking-attempts/${randomUUID()}`, iv(1, D, '15:00', '16:00'))
  expect(lock.status).toBe(200)
  log.push(`pre: D=${D}; soft lock of Player B on 15:00–16:00 at 10:25, expires ${lock.body.expires_at}`)
  await clock(request, `${D}T10:30:00+07:00`)
  const before = claims()
  log.push(`clock 10:30; claims: ${before.join(' ; ')}`)

  await page.goto(`/?date=${D}`) // step 1: G-01 as a guest
  const card = page.getByRole('link', { name: 'Xem chi tiết Court 1' })
  await expect(card).toBeVisible()
  await expect(page.getByRole('banner').getByRole('link', { name: 'Đăng nhập' })).toBeVisible()
  log.push('step 1: G-01 lists Court 1; the visitor is not logged in')
  await page.screenshot({ path: dir + '1-court-list.png', fullPage: true })

  await card.click() // step 2: G-02 for date D
  await expect(page.getByRole('heading', { name: 'Court 1', level: 1 })).toBeVisible()
  await expect(slot(page, '05:00')).toBeVisible()
  await expect(slot(page, '21:00')).toBeVisible()
  const slots = await publicSlots(request, D, 1)
  const day = await (await request.get(`${API_BASE_URL}/schedule`, { params: { date: D, court_id: 1 } })).json()
  const prices = Object.fromEntries(day.courts[0].slots.map((s: { start: string; price: number }) => [s.start.slice(11, 16), s.price]))
  log.push(`step 2: G-02 shows 05:00–22:00 (${Object.keys(slots).length} slots); prices 11:00=${prices['11:00']}, 17:00=${prices['17:00']}`)
  expect(Object.keys(slots)).toHaveLength(17)
  expect([prices['11:00'], prices['17:00']]).toEqual([120000, 150000])
  await page.screenshot({ path: dir + '2-schedule.png', fullPage: true })

  const expected: Record<string, [string, string]> = { // step 3
    '09:00': ['Đã qua', 'unavailable/past'],
    '11:00': ['Còn trống', 'available'],
    '14:00': ['Giữ cho kèo', 'held/recruitment_hold'],
    '15:00': ['Đang được đặt', 'held/soft_lock'],
    '16:00': ['Đã đặt', 'booked'],
    '17:00': ['Đã đặt', 'booked'],
  }
  const labels = ['Còn trống', 'Đã đặt', 'Giữ cho kèo', 'Đang được đặt', 'Đã qua', 'Tạm ngưng']
  for (const [hhmm, [text, status]] of Object.entries(expected)) {
    const shown = (await slot(page, hhmm).innerText()).replace(/\s+/g, ' ')
    const found = labels.filter((label) => shown.includes(label))
    log.push(`step 3: ${hhmm} "${shown}" -> labels ${JSON.stringify(found)}; API ${slots[hhmm]}`)
    expect(found).toEqual([text])
    expect(slots[hhmm]).toBe(status)
  }

  const pageText = await page.locator('body').innerText() // step 4
  const apiText = await (await request.get(`${API_BASE_URL}/schedule`, { params: { date: D, court_id: 1 } })).text()
  const leaks = PRIVATE.filter((value) => pageText.includes(value) || apiText.includes(value))
  log.push(`step 4: private values found in the page or the schedule response: ${JSON.stringify(leaks)}`)
  expect(leaks).toEqual([])

  await slot(page, '14:00').click() // step 5
  const modal = page.getByRole('dialog', { name: 'Khung giờ 14:00–15:00 đang được giữ' })
  await expect(modal).toBeVisible()
  await expect(modal).toContainText('đang được giữ tạm cho một kèo tuyển người')
  await expect(page.getByRole('link', { name: 'Đặt sân ngay' })).toHaveCount(0)
  log.push(`step 5: modal "${(await modal.innerText()).replace(/\s+/g, ' ').slice(0, 200)}"; no "Đặt sân ngay"`)
  await page.screenshot({ path: dir + '3-held-modal.png' })

  const after = claims()
  log.push(`post: claims unchanged: ${JSON.stringify(after) === JSON.stringify(before)}`)
  expect(after).toEqual(before)
  record('TC-73', log)
})
