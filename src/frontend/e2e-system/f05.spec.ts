// F05 Court and price management and external bookings: system and acceptance runs of PA4 TC-50
// to TC-53, TC-76, TC-82, TC-83 and TC-87 on the local stack (#176). TC-50 follows spec 4.2.10;
// the other cases have no 4.2 specification, so their steps and expected results are taken
// from the acceptance criteria they name in Table 4.1 (PA2 Section 5.4: AC-18, AC-21a-e,
// AC-22, AC-23, AC-25a-e). TC-76 adds Court 5: run it only on the local stack.
import { randomUUID } from 'node:crypto'

import { test, type APIRequestContext, type Page } from '@playwright/test'

import {
  api, claims, clock, expect, iv, logIn, logOut, plusDays, publicSlots, READY, record, reset, shots, slot, sql,
} from './support.ts'

test.describe.configure({ mode: 'serial', timeout: 240_000 })
test.use({ viewport: { width: 1280, height: 900 } })

test.beforeAll(() => {
  expect(READY, 'TEST_PLAYER_PASSWORD, TEST_ADMIN_PASSWORD and SUPABASE_ANON_KEY are needed').toBe(true)
})

const oneLine = (text: string, max = 240) => text.replace(/\s+/g, ' ').trim().slice(0, max)
const err = (r: { body: { error?: { code?: string; fields?: { code: string }[] } } | null }) =>
  r.body?.error ? `${r.body.error.code}${r.body.error.fields?.length ? ' ' + r.body.error.fields.map((f) => f.code).join(',') : ''}` : JSON.stringify(r.body)?.slice(0, 120)
const fieldCode = (r: { body: { error?: { fields?: { code: string }[] } } | null }) => r.body?.error?.fields?.[0]?.code
const users = () => sql('select count(*) from auth.users')
const postCount = () => sql('select count(*) from public.recruitment_posts')

async function venueAndCourts(request: APIRequestContext) {
  const venue = await api(request, 'guest', 'GET', '/venue')
  const courts = await api(request, 'guest', 'GET', '/courts')
  return venue.text + '\n' + courts.text
}

async function courtRow(page: Page, name: string) {
  return page.getByRole('row').filter({ has: page.getByRole('cell', { name: new RegExp(`^${name}`) }) })
}

async function setCourtStatus(page: Page, name: string, action: 'Tạm ngưng' | 'Mở lại') {
  await page.goto('/admin')
  const row = await courtRow(page, name)
  await row.getByRole('button', { name: action }).click()
  const dialog = page.getByRole('dialog', { name: `${action} ${name}?` })
  await dialog.getByRole('button', { name: action }).click()
  await expect(dialog).toBeHidden()
  return row
}

test('TC-50: new claims fail on a Suspended court and an hour change fails when it invalidates a booking (AC-11c, AC-19, AC-20)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-50')
  const D1 = plusDays(D, 1)
  await clock(request, `${D}T10:00:00+07:00`)
  const dir = shots('tc-50')
  const before = claims()
  const posts = postCount()
  log.push(`pre: D=${D}, D+1=${D1}, clock 10:00:00 on D; claims ${before.join(' ; ')}; posts ${posts}`)

  await logIn(page, 'admin1') // step 1
  const row = await setCourtStatus(page, 'Court 1', 'Tạm ngưng')
  await expect(row.getByRole('cell').nth(1)).toHaveText('Tạm ngưng')
  log.push(`step 1: A-01 Court 1 row: ${oneLine(await row.innerText())}`)
  await page.screenshot({ path: dir + '1-court-1-suspended.png', fullPage: true })

  await logOut(page) // step 2 (run 1, DT-1 R4)
  await logIn(page, 'playerc')
  await page.goto(`/courts/1?date=${D1}`)
  await expect(slot(page, '19:00')).toContainText('Tạm ngưng')
  await expect(page.getByText('Sân đang tạm ngưng nhận lịch đặt mới.')).toBeVisible()
  await expect(slot(page, '19:00')).toHaveAttribute('aria-disabled', 'true')
  await slot(page, '19:00').click({ force: true }) // the user clicks the disabled slot anyway
  await expect(page.getByRole('link', { name: 'Đặt sân ngay' })).toHaveCount(0)
  log.push(`step 2 UI: G-02 Court 1 on D+1: 18:00 "${oneLine(await slot(page, '18:00').innerText())}", 19:00 "${oneLine(await slot(page, '19:00').innerText())}", 20:00 "${oneLine(await slot(page, '20:00').innerText())}", 21:00 "${oneLine(await slot(page, '21:00').innerText())}"; notice "Sân đang tạm ngưng nhận lịch đặt mới…"; 19:00 is aria-disabled and clicking it offers no "Đặt sân ngay"`)
  await page.screenshot({ path: dir + '2-player-c-court-1-suspended.png', fullPage: true })
  const run1 = await api(request, 'playerc', 'PUT', `/booking-attempts/${randomUUID()}`, iv(1, D1, '19:00', '20:00'))
  log.push(`step 2 API run 1: Player C starts a booking on Court 1, 19:00-20:00 D+1 -> HTTP ${run1.status} ${err(run1)}`)
  expect(run1.status).toBe(422)
  expect(fieldCode(run1)).toBe('court_suspended')

  await logOut(page) // step 3 (run 2)
  await logIn(page, 'admin1')
  await page.goto(`/admin/schedule?date=${D1}`)
  await page.getByRole('button', { name: 'Thêm lịch đặt' }).click()
  const add = page.getByRole('dialog', { name: 'Thêm lịch đặt cho khách' })
  await expect(add.getByRole('option', { name: 'Court 1' })).toBeDisabled()
  log.push('step 3 UI: A-05 "Thêm lịch đặt": Court 1 is disabled in the court list, so no interval can be chosen')
  await page.screenshot({ path: dir + '3-external-dialog-court-1-disabled.png' })
  await add.getByRole('button', { name: 'Hủy' }).click()
  const run2 = await api(request, 'admin1', 'PUT', `/admin/booking-attempts/${randomUUID()}`, iv(1, D1, '19:00', '20:00'))
  log.push(`step 3 API run 2: Admin 1 starts an external booking on Court 1, 19:00-20:00 D+1 -> HTTP ${run2.status} ${err(run2)}`)
  expect(run2.status).toBe(422)
  expect(fieldCode(run2)).toBe('court_suspended')

  const run3 = await api(request, 'playerc', 'POST', '/posts', undefined, { // step 4 (run 3)
    court_id: '1', start: `${D1}T19:00:00+07:00`, end: `${D1}T20:00:00+07:00`, title: 'Evening doubles',
    host_group_headcount: '2', additional_places: '2', skill_min: '3', skill_max: '5',
  })
  log.push(`step 4 API run 3: Player C creates a post with a hold on Court 1, 19:00-20:00 D+1 -> HTTP ${run3.status} ${err(run3)}`)
  expect(run3.status).toBe(422)
  expect(fieldCode(run3)).toBe('court_suspended')
  const suspended = await publicSlots(request, D1, 1)
  log.push(`steps 2-4: public schedule Court 1 D+1 while Suspended: 18:00=${suspended['18:00']} 19:00=${suspended['19:00']} 20:00=${suspended['20:00']} 21:00=${suspended['21:00']}`)
  expect(suspended['19:00']).toBe('unavailable/suspended')
  expect(claims()).toEqual(before)
  expect(postCount()).toBe(posts)

  await page.goto(`/admin/schedule?date=${D1}`) // step 5
  const table = page.getByRole('table', { name: 'Lịch Court 1' })
  await expect(table.getByRole('row')).toHaveCount(4)
  log.push(`step 5: A-05 Court 1 on D+1: ${(await table.getByRole('row').allInnerTexts()).slice(1).map((t) => oneLine(t)).join(' | ')}`)
  await page.screenshot({ path: dir + '4-admin-schedule-while-suspended.png', fullPage: true })
  const entries = (await api(request, 'admin1', 'GET', `/admin/schedule?date=${D1}`)).body.entries
  const hold = entries.find((e: { kind: string }) => e.kind === 'temporary_hold')
  const prices = entries.filter((e: { kind: string }) => e.kind === 'booking').map((e: { total_price: number; status: string }) => `${e.total_price}/${e.status}`)
  log.push(`step 5 API: bookings ${prices.join(', ')}; hold of P expires ${hold.expires_at}`)
  expect(prices).toEqual(['150000/active', '120000/active'])
  expect(Date.parse(hold.expires_at)).toBe(Date.parse(`${D1}T14:00:00+07:00`))

  await setCourtStatus(page, 'Court 1', 'Mở lại') // step 6
  await expect((await courtRow(page, 'Court 1')).getByRole('cell').nth(1)).toHaveText('Hoạt động')
  await page.screenshot({ path: dir + '5-court-1-active-again.png', fullPage: true })
  await logOut(page)
  await logIn(page, 'playerc')
  await page.goto(`/courts/1?date=${D1}`)
  await expect(slot(page, '19:00')).toContainText('Còn trống')
  const active = await publicSlots(request, D1, 1)
  log.push(`step 6: Court 1 Active again; G-02 19:00 "${oneLine(await slot(page, '19:00').innerText())}"; public schedule 18:00=${active['18:00']} 19:00=${active['19:00']} 20:00=${active['20:00']} 21:00=${active['21:00']}`)
  expect([active['18:00'], active['19:00'], active['20:00'], active['21:00']]).toEqual(['booked', 'available', 'held/recruitment_hold', 'booked'])
  await page.screenshot({ path: dir + '6-player-c-court-1-available.png', fullPage: true })
  expect(claims()).toEqual(before)

  await logOut(page) // step 7 (run 4, AC-20)
  await logIn(page, 'admin1')
  await page.goto('/admin/hours')
  await page.getByLabel('Đóng cửa').selectOption('21:00')
  await page.getByRole('button', { name: 'Lưu thay đổi' }).click()
  const error = page.getByText('Giờ mở cửa mới ảnh hưởng đến các lượt đặt hoặc giữ sân sau.')
  await expect(error).toBeVisible()
  const items = await page.locator('.form-message li, [role="alert"] li').allInnerTexts()
  log.push(`step 7: closing 22:00 -> 21:00 rejected: "Giờ mở cửa mới ảnh hưởng đến các lượt đặt hoặc giữ sân sau."; affected: ${items.join(' | ')}`)
  expect(items).toHaveLength(1)
  expect(items[0]).toContain('Court 1')
  expect(items[0]).toContain('21:00')
  await page.screenshot({ path: dir + '7-hours-change-rejected.png', fullPage: true })
  const venue = (await api(request, 'guest', 'GET', '/venue')).body
  log.push(`post: venue hours ${venue.opening_time}-${venue.closing_time}; claims ${claims().join(' ; ')}; posts ${postCount()}`)
  expect([venue.opening_time, venue.closing_time]).toEqual(['05:00', '22:00'])
  expect(claims()).toEqual(before)
  expect(postCount()).toBe(posts)
  record('TC-50', log)
})

test('TC-51: external booking entry fails on an occupied interval and for a player (AC-23)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-51')
  await clock(request, `${D}T10:30:00+07:00`)
  const dir = shots('tc-51')
  const lock = await api(request, 'playerb', 'PUT', `/booking-attempts/${randomUUID()}`, iv(3, D, '18:00', '19:00'))
  expect(lock.status).toBe(200)
  const before = claims()
  const bookings = sql('select count(*) from public.bookings')
  log.push(`pre: D=${D}, clock 10:30:00; Player B's soft lock on Court 3 (HTTP ${lock.status}, expires ${lock.body.expires_at}); claims ${before.join(' ; ')}`)

  await logIn(page, 'admin1')
  await page.goto(`/admin/schedule?date=${D}`)
  await page.screenshot({ path: dir + '1-admin-schedule.png', fullPage: true })
  await page.getByRole('button', { name: 'Thêm lịch đặt' }).click()
  const add = page.getByRole('dialog', { name: 'Thêm lịch đặt cho khách' })
  for (const court of ['Court 1', 'Court 2', 'Court 3']) {
    await add.getByLabel('Sân').selectOption({ label: court })
    const starts = add.getByLabel('Giờ bắt đầu')
    await expect(starts.getByRole('option', { name: '17:00' })).toHaveCount(1)
    await expect(starts.getByRole('option', { name: '18:00' })).toHaveCount(0)
    log.push(`UI: A-05 "Thêm lịch đặt", ${court} on D: 18:00 is not offered as a start time`)
  }
  await page.screenshot({ path: dir + '2-external-dialog-no-18.png' })
  await add.getByRole('button', { name: 'Hủy' }).click()

  for (const [court, what] of [[1, 'Confirmed booking'], [2, 'recruitment hold'], [3, 'Player B\'s soft lock']] as const) {
    const r = await api(request, 'admin1', 'PUT', `/admin/booking-attempts/${randomUUID()}`, iv(court, D, '18:00', '19:00'))
    log.push(`API: Admin 1 starts an external booking over the ${what} (Court ${court}, 18:00-19:00) -> HTTP ${r.status} ${err(r)}`)
    expect(r.status).toBe(409)
    expect(r.body.error.code).toBe('interval_taken')
  }
  const player = await api(request, 'playerb', 'PUT', `/admin/booking-attempts/${randomUUID()}`, iv(4, D, '18:00', '19:00'))
  log.push(`API: Player B calls the booking-entry API on the free Court 4, 18:00-19:00 -> HTTP ${player.status} ${err(player)}`)
  expect(player.status).toBe(403)
  const confirm = await api(request, 'playerb', 'POST', `/admin/booking-attempts/${lock.body.lock_id}/confirm`, {
    operation_id: randomUUID(), accepted_total: 150000, headcount: 4, source: 'telephone', customer_name: 'Tran Van Nam',
  })
  log.push(`API: Player B calls the external confirmation with their own lock -> HTTP ${confirm.status} ${err(confirm)}`)
  expect(confirm.status).toBe(403)
  const guest = await api(request, 'guest', 'PUT', `/admin/booking-attempts/${randomUUID()}`, iv(4, D, '18:00', '19:00'))
  log.push(`API: a guest calls the booking-entry API -> HTTP ${guest.status} ${err(guest)}`)
  expect(guest.status).toBe(401)
  const after = claims()
  const slots = await Promise.all([1, 2, 3, 4].map(async (c) => (await publicSlots(request, D, c))['18:00']))
  log.push(`post: claims ${after.join(' ; ')}; bookings ${sql('select count(*) from public.bookings')}; 18:00 on Courts 1-4: ${slots.join(', ')}`)
  expect(after).toEqual(before)
  expect(sql('select count(*) from public.bookings')).toBe(bookings)
  expect(slots).toEqual(['booked', 'held/recruitment_hold', 'held/soft_lock', 'available'])
  record('TC-51', log)
})

test('TC-52: a player cannot call administrator endpoints or read another player\'s phone number (AC-04b, AC-21d, AC-21e)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('f05-external')
  await clock(request, `${D}T10:00:00+07:00`)
  const dir = shots('tc-52')
  const before = await venueAndCourts(request)
  const claimsBefore = claims()
  const control = await api(request, 'admin1', 'GET', '/admin/bookings/1')
  log.push(`pre: D=${D}, clock 10:00:00; W1 (ID 1) by Player A; control: Admin 1 reads W1 -> HTTP ${control.status}, owner_phone ${control.body.owner_phone}`)
  expect(control.body.owner_phone).toBe('0901000001')

  await logIn(page, 'playerb')
  for (const [n, path] of [['1', `/admin/schedule?date=${D}`], ['2', '/admin'], ['3', '/admin/prices']]) {
    await page.goto(path)
    await expect(page.getByRole('heading', { name: 'Không có quyền truy cập' })).toBeVisible()
    await expect(page.locator('main')).not.toContainText('0901000001')
    log.push(`UI: Player B opens ${path} -> "${oneLine(await page.locator('main').innerText(), 120)}"`)
    await page.screenshot({ path: dir + `${n}-player-b-${path.split('?')[0].replaceAll('/', '-').slice(1)}.png` })
  }

  const calls: [string, string, unknown?][] = [
    ['GET', '/admin/court-settings'],
    ['GET', `/admin/schedule?date=${D}`],
    ['GET', '/admin/bookings/1'],
    ['GET', `/bookings/external?date=${D}`],
    ['PUT', '/admin/prices', { base_price: 100000, price_rules: [] }],
    ['PUT', '/admin/hours', { opening_time: '06:00', closing_time: '21:00' }],
    ['POST', '/admin/courts', { name: 'Court 9', description: 'Not allowed' }],
    ['PUT', '/admin/courts/1', { name: 'Court 1', description: null, status: 'suspended' }],
    ['PUT', `/admin/booking-attempts/${randomUUID()}`, iv(4, D, '20:00', '21:00')],
    ['GET', '/bookings/1'],
  ]
  for (const [method, path, data] of calls) {
    const r = await api(request, 'playerb', method, path, data)
    log.push(`API as Player B: ${method} ${path} -> HTTP ${r.status} ${err(r)}`)
    expect(r.status).toBe(403)
    expect(r.text).not.toContain('0901000001')
    expect(r.text).not.toContain('0902222333')
  }
  const own = await api(request, 'playera', 'GET', '/bookings/1')
  log.push(`control: Player A reads their own W1 -> HTTP ${own.status}`)
  expect(own.status).toBe(200)
  const after = await venueAndCourts(request)
  log.push(`post: venue, prices and courts unchanged: ${after === before}; claims unchanged: ${JSON.stringify(claims()) === JSON.stringify(claimsBefore)}`)
  expect(after).toBe(before)
  expect(claims()).toEqual(claimsBefore)
  record('TC-52', log)
})

test('TC-53: guests and players cannot read external-booking customer data, and the public schedule shows none (AC-25b, AC-25d)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('f05-external')
  await clock(request, `${D}T11:00:00+07:00`)
  const dir = shots('tc-53')
  const canceled = await api(request, 'admin2', 'POST', '/bookings/2/cancel')
  expect(canceled.status).toBe(200)
  const control = (await api(request, 'admin1', 'GET', '/admin/bookings/2')).body
  log.push(`pre: D=${D}, clock 11:00:00; Admin 2 canceled E1 (ID 2) -> HTTP ${canceled.status}; control (Admin 1): ${control.status}, customer ${control.customer_name} ${control.customer_contact}, entered by ${control.entered_by_name}, canceled by ${control.canceled_by_name} at ${control.canceled_at}`)
  const secrets = ['Tran Van Nam', '0902222333', 'Admin 1', 'Admin 2']
  for (const who of ['guest', 'playerb']) {
    for (const path of ['/admin/bookings/2', '/bookings/2', `/bookings/external?date=${D}`, `/admin/schedule?date=${D}`]) {
      const r = await api(request, who, 'GET', path)
      log.push(`API as ${who}: GET ${path} -> HTTP ${r.status} ${err(r)}`)
      expect(r.status).toBe(who === 'guest' ? 401 : 403)
      for (const secret of secrets) expect(r.text).not.toContain(secret)
    }
  }
  for (const path of [`/schedule?date=${D}`, `/schedule?date=${D}&court_id=3`]) {
    const r = await api(request, 'guest', 'GET', path)
    for (const secret of secrets) expect(r.text).not.toContain(secret)
    log.push(`public: GET ${path} -> HTTP ${r.status}, ${r.text.length} bytes, none of ${secrets.join(', ')}`)
  }
  await page.goto(`/courts/3?date=${D}`)
  await expect(slot(page, '18:00')).toContainText('Còn trống')
  for (const secret of secrets) await expect(page.locator('body')).not.toContainText(secret)
  log.push(`UI guest G-02 Court 3 on D: 18:00 "${oneLine(await slot(page, '18:00').innerText())}", no customer, contact or administrator name on the page`)
  await page.screenshot({ path: dir + '1-guest-public-schedule.png', fullPage: true })
  await page.goto(`/admin/schedule?date=${D}`)
  log.push(`UI guest opens /admin/schedule -> ${page.url().replace(/^https?:\/\/[^/]+/, '')}`)
  for (const secret of secrets) await expect(page.locator('body')).not.toContainText(secret)
  await page.screenshot({ path: dir + '2-guest-admin-url.png' })
  await logIn(page, 'playerb')
  await page.goto(`/admin/schedule?date=${D}`)
  await expect(page.getByRole('heading', { name: 'Không có quyền truy cập' })).toBeVisible()
  for (const secret of ['Tran Van Nam', '0902222333']) await expect(page.locator('main')).not.toContainText(secret)
  log.push('UI Player B opens /admin/schedule -> "Không có quyền truy cập"')
  await page.screenshot({ path: dir + '3-player-b-admin-url.png' })
  record('TC-53', log)
})

test('TC-76: the administrator adds Court 5 and every court has 17 slots with the peak prices (AC-18)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset()
  await clock(request, `${D}T10:00:00+07:00`)
  const dir = shots('tc-76')
  log.push(`pre: D=${D}, clock 10:00:00; base configuration; courts ${sql("select string_agg(name, ', ' order by id) from public.courts")}`)
  await logIn(page, 'admin1')
  await page.goto('/admin')
  await page.getByRole('button', { name: 'Thêm sân' }).click()
  const form = page.getByRole('dialog', { name: 'Thêm sân' })
  await form.getByLabel('Tên sân').fill('Court 5')
  await form.getByLabel('Mô tả').fill('Sân mới')
  await page.screenshot({ path: dir + '1-add-court-5.png' })
  await form.getByRole('button', { name: 'Lưu thay đổi' }).click()
  await expect(page.getByText('Đã thêm Court 5.')).toBeVisible()
  const row = await courtRow(page, 'Court 5')
  await expect(row.getByRole('cell').nth(1)).toHaveText('Hoạt động')
  log.push(`A-01: "Đã thêm Court 5."; row: ${oneLine(await row.innerText())}`)
  await page.screenshot({ path: dir + '2-court-5-listed.png', fullPage: true })

  await page.goto('/admin/hours')
  await expect(page.getByLabel('Mở cửa')).toHaveValue('05:00')
  await expect(page.getByLabel('Đóng cửa')).toHaveValue('22:00')
  log.push('A-03: operating hours 05:00-22:00 (base configuration; the save button stays disabled because nothing changed)')
  await page.screenshot({ path: dir + '3-hours.png', fullPage: true })
  await page.goto('/admin/prices')
  await page.getByRole('button', { name: 'Sửa giá từ 17:00' }).click()
  const price = page.getByRole('dialog', { name: 'Sửa mức giá' })
  await expect(price.getByLabel('Từ giờ')).toHaveValue('17:00')
  await expect(price.getByLabel('Đến giờ')).toHaveValue('21:00')
  await expect(price.getByLabel('Giá (đ/giờ)')).toHaveValue('150000')
  await price.getByRole('button', { name: 'Lưu thay đổi' }).click()
  await expect(page.getByText('Đã lưu bảng giá.')).toBeVisible()
  const rules = (await page.getByRole('table', { name: 'Bảng giá sân' }).getByRole('row').allInnerTexts()).slice(1).map((t) => oneLine(t))
  log.push(`A-04 saved: ${rules.join(' | ')}`)
  await page.screenshot({ path: dir + '4-prices-saved.png', fullPage: true })

  const day = (await api(request, 'guest', 'GET', `/schedule?date=${D}`)).body
  const expected = [...Array(12).fill(120000), ...Array(4).fill(150000), 120000]
  for (const court of day.courts) {
    const prices = court.slots.map((s: { price: number }) => s.price)
    log.push(`public schedule ${court.court.name}: ${court.slots.length} slots ${court.slots[0].start.slice(11, 16)}-${court.slots.at(-1).end.slice(11, 16)}; 150,000 at ${court.slots.filter((s: { price: number }) => s.price === 150000).map((s: { start: string }) => s.start.slice(11, 16)).join(' ')}`)
    expect(prices).toEqual(expected)
  }
  expect(day.courts.map((c: { court: { name: string } }) => c.court.name)).toEqual(['Court 1', 'Court 2', 'Court 3', 'Court 4', 'Court 5'])
  await logOut(page)
  await page.goto(`/courts/${sql("select id from public.courts where name = 'Court 5'")}?date=${D}`)
  await expect(page.getByRole('button', { name: /^\d\d:00–\d\d:00/ })).toHaveCount(17)
  await expect(slot(page, '17:00')).toContainText('150.000')
  await expect(slot(page, '21:00')).toContainText('120.000')
  log.push('guest G-02 Court 5: 17 slots; 17:00-21:00 at VND 150,000, the others at VND 120,000')
  await page.screenshot({ path: dir + '5-guest-court-5.png', fullPage: true })
  record('TC-76', log)
})

test('TC-87: the administrator enters a telephone booking within the soft-lock deadline; no account is created (AC-22, AC-25e)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset()
  const D1 = plusDays(D, 1)
  await clock(request, `${D}T10:00:00+07:00`)
  const dir = shots('tc-87')
  const accounts = users()
  log.push(`pre: D=${D}, D+1=${D1}, clock 10:00:00 on D; Court 1, 18:00-19:00 on D+1 ${(await publicSlots(request, D1, 1))['18:00']}; auth.users ${accounts}`)
  await logIn(page, 'admin1')
  await page.goto(`/admin/schedule?date=${D1}`)
  await page.getByRole('button', { name: 'Thêm lịch đặt' }).click()
  const add = page.getByRole('dialog', { name: 'Thêm lịch đặt cho khách' })
  await add.getByLabel('Sân').selectOption({ label: 'Court 1' })
  await expect(add.getByLabel('Ngày')).toHaveValue(D1)
  await add.getByLabel('Giờ bắt đầu').selectOption({ label: '18:00' })
  await add.getByLabel('Giờ kết thúc').selectOption({ label: '19:00' })
  await add.getByRole('button', { name: 'Tiếp tục' }).click()
  await expect(add.getByText(/Tổng tiền 150\.000/)).toBeVisible()
  const held = (await publicSlots(request, D1, 1))['18:00']
  const lock = sql("select c.kind, to_char(c.expires_at at time zone 'Asia/Ho_Chi_Minh','HH24:MI:SS'), u.email from public.court_claims c join auth.users u on u.id = c.owner_id where c.status = 'active'")
  log.push(`soft lock issued: ${lock}; others see 18:00 = ${held}; dialog: "${oneLine(await add.locator('.booking-notice').innerText())}"`)
  expect(held).toBe('held/soft_lock')
  await add.getByLabel('Tên khách').fill('Tran Van Nam')
  await add.getByLabel('Liên hệ (không bắt buộc)').fill('0902222333')
  await expect(add.getByLabel('Nguồn')).toHaveValue('telephone')
  await add.getByLabel('Số người').fill('4')
  await page.screenshot({ path: dir + '1-customer-details.png' })
  await clock(request, `${D}T10:14:59+07:00`) // 1 s before the soft lock expires at 10:15:00
  await add.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  await expect(page.getByText('Đã tạo lịch đặt #B-1.')).toBeVisible()
  const details = page.getByRole('dialog', { name: 'Court 1 · 18:00–19:00' })
  await expect(details).toContainText('Tran Van Nam')
  log.push(`confirmed at 10:14:59: "Đã tạo lịch đặt #B-1."; details: ${oneLine(await details.innerText(), 400)}`)
  await page.screenshot({ path: dir + '2-booking-created.png' })
  const booking = (await api(request, 'admin1', 'GET', '/admin/bookings/1')).body
  log.push(`API /admin/bookings/1: status ${booking.status}, source ${booking.source}, entered_by_name ${booking.entered_by_name}, confirmed_at ${booking.confirmed_at}, headcount ${booking.headcount}, total ${booking.total_price}, customer ${booking.customer_name} ${booking.customer_contact}`)
  expect([booking.status, booking.source, booking.entered_by_name, booking.headcount, booking.total_price]).toEqual(['confirmed', 'telephone', 'Admin 1', 4, 150000])
  expect(Date.parse(booking.confirmed_at)).toBe(Date.parse(`${D}T10:14:59+07:00`))
  const pub = await api(request, 'guest', 'GET', `/schedule?date=${D1}&court_id=1`)
  const entries = (await api(request, 'admin1', 'GET', `/admin/schedule?date=${D1}`)).body.entries
  const tables = sql("select string_agg(table_name, ', ') from information_schema.tables where table_schema = 'public' and table_name ~ '(pay|transaction)'")
  log.push(`public 18:00 = ${(await publicSlots(request, D1, 1))['18:00']}, no customer data in the public response: ${!pub.text.includes('Tran Van Nam') && !pub.text.includes('0902222333')}; admin schedule: ${entries.map((e: { customer_name: string; source: string }) => `${e.customer_name}/${e.source}`).join(', ')}; auth.users ${users()}; payment tables: ${tables || 'none'}`)
  expect((await publicSlots(request, D1, 1))['18:00']).toBe('booked')
  expect(pub.text).not.toContain('Tran Van Nam')
  expect(entries[0].customer_name).toBe('Tran Van Nam')
  expect(users()).toBe(accounts)

  await details.getByRole('button', { name: 'Hủy lịch đặt' }).click() // AC-25e: then validly canceled
  const confirmCancel = page.getByRole('dialog', { name: 'Hủy lịch đặt này?' })
  await confirmCancel.getByRole('button', { name: 'Hủy lịch đặt' }).click()
  await expect(page.getByText('Đã hủy lịch đặt #B-1.')).toBeVisible()
  const canceled = (await api(request, 'admin1', 'GET', '/admin/bookings/1')).body
  log.push(`AC-25e: canceled -> status ${canceled.status}, canceled_by_name ${canceled.canceled_by_name}; auth.users ${users()} (before ${accounts})`)
  expect(canceled.status).toBe('canceled')
  expect(users()).toBe(accounts)
  await page.screenshot({ path: dir + '3-canceled-no-account.png', fullPage: true })
  record('TC-87', log)
})

test('TC-82: the administrator schedule of date D shows all six records (AC-21a)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-82')
  await clock(request, `${D}T10:00:00+07:00`)
  const dir = shots('tc-82')
  const lock = await api(request, 'playerd', 'PUT', `/booking-attempts/${randomUUID()}`, iv(4, D, '18:00', '19:00'))
  expect(lock.status).toBe(200)
  log.push(`pre: D=${D}, clock 10:00:00; Player D's soft lock on Court 4, 18:00-19:00 (HTTP ${lock.status}); claims ${claims().join(' ; ')}`)
  await logIn(page, 'admin1')
  await page.goto(`/admin/schedule?date=${D}`)
  const rows: Record<string, string[]> = {}
  for (const court of ['Court 1', 'Court 2', 'Court 3', 'Court 4']) {
    const table = page.getByRole('table', { name: `Lịch ${court}` })
    await expect(table).toBeVisible()
    rows[court] = (await table.getByRole('row').allInnerTexts()).slice(1).map((t) => oneLine(t.replaceAll('\t', ' · ')))
    log.push(`A-05 ${court}: ${rows[court].join(' | ')}`)
  }
  await page.screenshot({ path: dir + '1-admin-schedule-day-d.png', fullPage: true })
  expect(Object.values(rows).flat()).toHaveLength(6)
  expect(rows['Court 1'][0]).toMatch(/16:00–17:00.*#B-\d+ · Nguyen Van An.*Đặt trên web.*4.*120\.000.*Đã xác nhận/)
  expect(rows['Court 1'][1]).toMatch(/18:00–19:00.*#B-\d+ · Le Minh Khoa.*Đặt trên web.*2.*150\.000.*Đã xác nhận/)
  expect(rows['Court 2'][0]).toMatch(/16:00–17:00.*#B-\d+ · Tran Thi Cuc.*Đặt trên web.*3.*120\.000.*Đã hủy/)
  expect(rows['Court 2'][1]).toMatch(/18:00–19:00.*#B-\d+ · Tran Van Nam.*Tại quầy.*6.*150\.000.*Đã xác nhận/)
  expect(rows['Court 3'][0]).toMatch(/19:00–21:00.*Nguyen Van An.*Giữ cho kèo.*Giữ đến.*13:00/)
  expect(rows['Court 4'][0]).toMatch(/18:00–19:00.*Pham Van Duc.*Giữ tạm để đặt.*Giữ đến.*10:15/)
  const entries = (await api(request, 'admin1', 'GET', `/admin/schedule?date=${D}`)).body.entries
  log.push(`API /admin/schedule: ${entries.length} entries: ${entries.map((e: { court_id: number; kind: string; status: string }) => `Court ${e.court_id} ${e.kind}/${e.status}`).join(', ')}`)
  expect(entries).toHaveLength(6)
  record('TC-82', log)
})

test('TC-83: booking details show the current phone, the external customer data and the cancellation history (AC-21b, AC-21c, AC-25a)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('f05-external')
  await clock(request, `${D}T11:00:00+07:00`)
  const dir = shots('tc-83')
  log.push(`pre: D=${D}, clock 11:00:00; W1 (ID 1) web by Player A (phone 0901000001), E1 (ID 2) Telephone by Admin 1 at 09:05`)
  try {
    await logIn(page, 'playera') // AC-21b: the owner updates the phone number
    await page.goto('/profile')
    await page.getByLabel('Số điện thoại').fill('0909999888')
    await page.getByRole('button', { name: 'Lưu thay đổi' }).click()
    await expect(page.getByText('Đã lưu hồ sơ.')).toBeVisible()
    log.push('AC-21b: Player A saves the phone 0909999888 on P-02: "Đã lưu hồ sơ."')
    await page.screenshot({ path: dir + '1-player-a-new-phone.png' })
    await logOut(page)
    await logIn(page, 'admin1')
    await page.goto(`/admin/schedule?date=${D}`)
    await page.getByRole('button', { name: /^#B-1 · / }).first().click()
    const web = page.getByRole('dialog', { name: 'Court 1 · 18:00–19:00' })
    await expect(web).toContainText('0909999888')
    log.push(`AC-21b: A-05 details of W1: ${oneLine(await web.innerText(), 300)}`)
    await page.screenshot({ path: dir + '2-admin-w1-current-phone.png' })
    await web.locator('.booking-actions').getByRole('button', { name: 'Đóng' }).click()

    await page.getByRole('button', { name: /^#B-2 · / }).first().click() // AC-21c
    const ext = page.getByRole('dialog', { name: 'Court 3 · 18:00–19:00' })
    await expect(ext).toContainText('Tran Van Nam')
    await expect(ext).toContainText('0902222333')
    await expect(ext).toContainText('Điện thoại')
    await expect(ext).toContainText(/Admin 1 · .*09:05/)
    log.push(`AC-21c: A-05 details of E1: ${oneLine(await ext.innerText(), 400)}`)
    await page.screenshot({ path: dir + '3-admin-e1-details.png' })
    await ext.locator('.booking-actions').getByRole('button', { name: 'Đóng' }).click()

    await logOut(page) // AC-25a: Admin 2 cancels E1, then the details show the history
    await logIn(page, 'admin2')
    await page.goto(`/admin/schedule?date=${D}`)
    await page.getByRole('button', { name: /^#B-2 · / }).first().click()
    await page.getByRole('dialog', { name: 'Court 3 · 18:00–19:00' }).getByRole('button', { name: 'Hủy lịch đặt' }).click()
    await page.getByRole('dialog', { name: 'Hủy lịch đặt này?' }).getByRole('button', { name: 'Hủy lịch đặt' }).click()
    await expect(page.getByText('Đã hủy lịch đặt #B-2.')).toBeVisible()
    await logOut(page)
    await logIn(page, 'admin1')
    await page.goto(`/admin/schedule?date=${D}`)
    await page.getByRole('button', { name: /^#B-2 · / }).first().click()
    const history = page.getByRole('dialog', { name: 'Court 3 · 18:00–19:00' })
    await expect(history).toContainText('Đã hủy')
    await expect(history).toContainText('Tran Van Nam')
    await expect(history).toContainText('0902222333')
    await expect(history).toContainText(/Admin 1 · .*09:05/)
    await expect(history).toContainText(/Admin 2 · .*11:00/)
    log.push(`AC-25a: after Admin 2 canceled at 11:00, Admin 1 opens E1: ${oneLine(await history.innerText(), 400)}`)
    await page.screenshot({ path: dir + '4-admin-e1-cancellation-history.png' })
    const e1 = (await api(request, 'admin1', 'GET', '/admin/bookings/2')).body
    log.push(`API /admin/bookings/2: ${e1.status}, ${e1.customer_name} ${e1.customer_contact}, entered by ${e1.entered_by_name} at ${e1.confirmed_at}, canceled by ${e1.canceled_by_name} at ${e1.canceled_at}`)
    expect(Date.parse(e1.canceled_at)).toBe(Date.parse(`${D}T11:00:00+07:00`))
  } finally {
    const restored = await api(request, 'playera', 'PATCH', '/me/profile', { phone: '0901000001' })
    log.push(`cleanup: Player A's phone set back to 0901000001 -> HTTP ${restored.status}`)
    record('TC-83', log)
  }
})
