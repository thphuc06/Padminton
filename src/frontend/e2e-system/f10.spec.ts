// F10 In-app notifications: acceptance runs of TC-90 (AC-49) and TC-91 (AC-50) on the local
// stack (#176). The two IDs were added in PA5 (agreed in PR #231); specifications in test-cases.md 4.2.21-4.2.22.
import { test } from '@playwright/test'

import { api, clock, expect, logIn, logOut, READY, record, reset, shots, sql } from './support.ts'

test.describe.configure({ mode: 'serial', timeout: 240_000 })
test.use({ viewport: { width: 1280, height: 900 } })

test.beforeAll(() => {
  expect(READY, 'TEST_PLAYER_PASSWORD, TEST_ADMIN_PASSWORD and SUPABASE_ANON_KEY are needed').toBe(true)
})

const oneLine = (text: string, max = 240) => text.replace(/\s+/g, ' ').trim().slice(0, max)
const postId = (title: string) => Number(sql(`select id from public.recruitment_posts where title = '${title}'`))
/** recipient|type|created|read of every notification. */
const notifications = () => sql(
  "select u.email, n.type, to_char(n.created_at at time zone 'Asia/Ho_Chi_Minh','HH24:MI:SS'), coalesce(to_char(n.read_at at time zone 'Asia/Ho_Chi_Minh','HH24:MI:SS'),'-') from public.notifications n join auth.users u on u.id = n.recipient_id order by n.id",
).split('\n').filter(Boolean)

test('TC-90: an approved request gives the requester one unread notification, read once, private (AC-49)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-90')
  await clock(request, `${D}T11:00:00+07:00`)
  const dir = shots('tc-90')
  const P = postId('Post P - Friday doubles')
  log.push(`pre: D=${D}, clock 11:00:00; P ${P}; requests ${sql("select u.email || '|' || j.status from public.join_requests j join auth.users u on u.id = j.requester_id")}; notifications ${notifications().length}`)
  expect(notifications()).toEqual([])

  await logIn(page, 'playera') // step 1
  await page.goto(`/my-matches/${P}`)
  await page.getByRole('button', { name: 'Duyệt Le Minh Khoa' }).click()
  await expect(page.getByText('Đã duyệt nhóm của Le Minh Khoa.')).toBeVisible()
  log.push(`step 1: Player A approves R at 11:00:00; notifications ${notifications().join(' ; ')}`)
  expect(notifications()).toEqual(['playerb@padminton.vn|request_approved|11:00:00|-'])

  await logOut(page) // step 2
  await logIn(page, 'playerb')
  await page.goto('/')
  const bell = page.locator('.notification-bell')
  await expect(bell).toHaveAttribute('aria-label', 'Thông báo: 1 chưa đọc')
  await page.goto('/notifications')
  const list = page.getByRole('list', { name: 'Thông báo của bạn' })
  await expect(list.getByRole('listitem')).toHaveCount(1)
  const row = list.getByRole('listitem').first()
  await expect(row).toContainText('Đã duyệt yêu cầu tham gia')
  await expect(row).toContainText('Chưa đọc')
  const inbox = (await api(request, 'playerb', 'GET', '/me/notifications')).body
  log.push(`step 2: bell "${await bell.getAttribute('aria-label')}"; row "${oneLine(await row.innerText())}"; API ${JSON.stringify(inbox.map((n: { kind: string; post_id: number; created_at: string; read_at: string | null }) => [n.kind, n.post_id, n.created_at, n.read_at]))}`)
  expect(inbox).toHaveLength(1)
  expect([inbox[0].kind, inbox[0].post_id, inbox[0].read_at]).toEqual(['request_approved', P, null])
  expect(Date.parse(inbox[0].created_at)).toBe(Date.parse(`${D}T11:00:00+07:00`))
  await page.screenshot({ path: dir + '1-b-unread.png', fullPage: true })
  const id = inbox[0].id as number

  await logOut(page) // step 3: other users
  await logIn(page, 'playerc')
  await page.goto('/notifications')
  await expect(page.getByText('Bạn chưa có thông báo nào.')).toBeVisible()
  await page.screenshot({ path: dir + '2-c-no-notification.png', fullPage: true })
  const cList = await api(request, 'playerc', 'GET', '/me/notifications')
  const cOpen = await api(request, 'playerc', 'POST', `/me/notifications/${id}/read`)
  const aList = await api(request, 'playera', 'GET', '/me/notifications')
  const admin = await api(request, 'admin1', 'GET', '/me/notifications')
  const guest = await api(request, 'guest', 'GET', '/me/notifications')
  log.push(`step 3: Player C list HTTP ${cList.status} ${cList.text}; C opens B's notification HTTP ${cOpen.status} ${cOpen.body?.error?.code}; host A list ${aList.text}; Admin 1 HTTP ${admin.status} ${admin.body?.error?.code}; guest HTTP ${guest.status} ${guest.body?.error?.code}; notifications ${notifications().join(' ; ')}`)
  expect(cList.body).toEqual([])
  expect([403, 404]).toContain(cOpen.status)
  expect(cOpen.text).not.toContain('Post P')
  expect(aList.body).toEqual([])
  expect(admin.status).toBe(403)
  expect(guest.status).toBe(401)
  expect(notifications()).toEqual(['playerb@padminton.vn|request_approved|11:00:00|-'])

  await clock(request, `${D}T11:05:00+07:00`) // step 4
  await logOut(page)
  await logIn(page, 'playerb')
  await page.goto('/notifications')
  await list.getByRole('listitem').first().getByRole('button').click()
  const dialog = page.getByRole('dialog', { name: 'Đã duyệt yêu cầu tham gia' })
  await expect(dialog).toContainText('Post P - Friday doubles')
  await expect(dialog).toContainText('19:00–21:00')
  await expect(dialog).toContainText('Court 2')
  await expect(dialog).toContainText('Nhóm 1 người')
  await expect(dialog.getByRole('link', { name: 'Xem kèo' })).toBeVisible()
  log.push(`step 4 (11:05:00): details "${oneLine(await dialog.innerText())}"`)
  await page.screenshot({ path: dir + '3-b-opens.png' })
  await page.keyboard.press('Escape')
  await expect(list.getByRole('listitem').first()).toContainText('Đã đọc')
  await expect(bell).toHaveAttribute('aria-label', 'Thông báo: không có thông báo mới')
  log.push(`step 4: row "${oneLine(await list.getByRole('listitem').first().innerText())}"; bell "${await bell.getAttribute('aria-label')}"; notifications ${notifications().join(' ; ')}`)
  expect(notifications()).toEqual(['playerb@padminton.vn|request_approved|11:00:00|11:05:00'])
  await page.screenshot({ path: dir + '4-b-read.png', fullPage: true })

  await clock(request, `${D}T11:10:00+07:00`) // step 5
  await page.reload()
  await list.getByRole('listitem').first().getByRole('button').click()
  await expect(page.getByRole('dialog', { name: 'Đã duyệt yêu cầu tham gia' })).toBeVisible()
  await page.keyboard.press('Escape')
  const again = await api(request, 'playerb', 'POST', `/me/notifications/${id}/read`)
  log.push(`step 5 (11:10:00): opened again in the UI and through the API (HTTP ${again.status}, read_at ${again.body.read_at}); notifications ${notifications().join(' ; ')}`)
  expect(again.status).toBe(200)
  expect(Date.parse(again.body.read_at)).toBe(Date.parse(`${D}T11:05:00+07:00`))
  expect(notifications()).toEqual(['playerb@padminton.vn|request_approved|11:00:00|11:05:00'])
  expect(sql("select j.status from public.join_requests j")).toBe('approved')
  record('TC-90', log)
})

test('TC-91: the hold-expiry warning appears from 12:30:00 for a 13:00:00 deadline, not for a converted hold (AC-50)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-91')
  await clock(request, `${D}T12:15:00+07:00`)
  const dir = shots('tc-91')
  const P = postId('Post P - Friday doubles')
  const Q = postId('Post Q - Second court')
  const warnings = async (who: string, time: string) => {
    await clock(request, `${D}T${time}+07:00`)
    const r = await api(request, who, 'GET', '/me/notifications/hold-warnings')
    expect(r.status).toBe(200)
    expect(Date.parse(r.body.server_time)).toBe(Date.parse(`${D}T${time}+07:00`))
    return r.body.warnings.map((w: { post_id: number; expires_at: string }) => `${w.post_id === P ? 'P' : w.post_id === Q ? 'Q' : w.post_id}@${w.expires_at.slice(11, 19)}`)
  }
  log.push(`pre: D=${D}, clock 12:15:00; P ${P} (Court 2) and Q ${Q} (Court 3), both holds until 13:00:00`)

  await logIn(page, 'playera') // step 1: Q is converted before the warning window
  await page.goto(`/my-matches/${Q}`)
  await page.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  const confirm = page.getByRole('dialog', { name: 'Xác nhận đặt sân?' })
  await expect(confirm.getByLabel('Số người chơi')).toHaveValue('4')
  await expect(confirm).toContainText('300.000')
  await confirm.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  await expect(confirm).toBeHidden()
  const q = (await api(request, 'guest', 'GET', `/posts/${Q}`)).body
  log.push(`step 1 (12:15:00): Q converted: court_status ${q.court_status}; bookings ${sql("select c.kind || '|' || b.headcount || '|' || b.total_price from public.bookings b join public.court_claims c on c.id = b.claim_id")}`)
  expect(q.court_status).toBe('court_secured')
  const afterConversion = notifications()
  log.push(`step 1: notifications after the conversion ${afterConversion.join(' ; ')} (the linked booking records FR-50's booking notification)`)
  expect(afterConversion).toEqual(['playera@padminton.vn|booking_confirmed|12:15:00|-'])
  await page.screenshot({ path: dir + '1-q-secured.png', fullPage: true })

  const aside = page.getByRole('complementary', { name: 'Cảnh báo giữ sân' })
  await clock(request, `${D}T12:29:59+07:00`) // step 2
  await page.goto('/', { waitUntil: 'commit' }) // the new page has not called the API yet
  const seen2959 = await (await page.waitForResponse((r) => r.url().includes('/me/notifications/hold-warnings'))).json()
  await expect(aside).toHaveCount(0)
  const at2959 = await warnings('playera', '12:29:59')
  log.push(`step 2 (12:29:59): the page received ${seen2959.warnings.length} warnings (server_time ${seen2959.server_time}) and shows none; API ${JSON.stringify(at2959)}`)
  expect(seen2959.warnings).toEqual([])
  expect(at2959).toEqual([])
  await page.screenshot({ path: dir + '2-no-warning-12-29-59.png', fullPage: true })

  await clock(request, `${D}T12:30:00+07:00`) // step 3
  await page.reload()
  await expect(aside).toBeVisible()
  await expect(aside.getByRole('listitem')).toHaveCount(1)
  await expect(aside).toContainText('Sân giữ sắp hết hạn')
  await expect(aside).toContainText('Post P - Friday doubles')
  await expect(aside).toContainText('13:00')
  await expect(aside).not.toContainText('Post Q')
  const at3000 = await warnings('playera', '12:30:00')
  log.push(`step 3 (12:30:00): warning "${oneLine(await aside.innerText())}"; API ${JSON.stringify(at3000)}`)
  expect(at3000).toEqual(['P@13:00:00'])
  await page.screenshot({ path: dir + '3-warning-12-30-00.png', fullPage: true })

  const step4: string[] = [] // step 4
  for (const time of ['12:30:01', '12:59:59', '13:00:00']) {
    const found = await warnings('playera', time)
    step4.push(`${time} ${JSON.stringify(found)}`)
    expect(found).toEqual(time === '13:00:00' ? [] : ['P@13:00:00'])
  }
  const other = await warnings('playerb', '12:30:00')
  step4.push(`Player B at 12:30:00 ${JSON.stringify(other)}`)
  expect(other).toEqual([])
  log.push(`step 4 (API): ${step4.join('; ')}; notifications ${notifications().join(' ; ')} (no notification recorded for a warning)`)
  expect(notifications()).toEqual(afterConversion)
  await clock(request, `${D}T13:00:00+07:00`)
  await logOut(page)
  await logIn(page, 'playera')
  await page.goto('/', { waitUntil: 'commit' }) // the new page has not called the API yet
  const seen1300 = await (await page.waitForResponse((r) => r.url().includes('/me/notifications/hold-warnings'))).json()
  await expect(aside).toHaveCount(0)
  log.push(`13:00:00 UI: the page received ${seen1300.warnings.length} warnings (server_time ${seen1300.server_time}) and shows none`)
  expect(seen1300.warnings).toEqual([])
  await page.screenshot({ path: dir + '4-no-warning-13-00-00.png', fullPage: true })
  record('TC-91', log)
})
