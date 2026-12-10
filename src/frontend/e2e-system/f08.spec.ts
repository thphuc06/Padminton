// F08 Join requests and host review: system and acceptance runs of PA4 TC-58-TC-62 and
// TC-79-TC-81 on the local stack (#176). TC-61 and TC-80 follow specs 4.2.12 and 4.2.18; the
// other cases have no 4.2 specification, so their steps and expected results are taken from
// the acceptance criteria they name in Table 4.1 (PA2 Section 5.4: AC-06, AC-37, AC-38, AC-41,
// AC-42, AC-43). Every case uses post P of Player A on Court 2, 19:00-21:00 on D, accepting
// [Average, Good], h = 4, a = 2, hold deadline 13:00.
import { test, type APIRequestContext, type Page } from '@playwright/test'

import {
  API_BASE_URL, api, claims, clock, expect, logIn, logOut, publicSlots, READY, record, reset, shots, sql, tokenOf,
} from './support.ts'

test.describe.configure({ mode: 'serial', timeout: 300_000 })
test.use({ viewport: { width: 1280, height: 900 } })

test.beforeAll(() => {
  expect(READY, 'TEST_PLAYER_PASSWORD, TEST_ADMIN_PASSWORD and SUPABASE_ANON_KEY are needed').toBe(true)
})

const PHONE = { playera: '0901000001', playerb: '0901111222', playerc: '0901000003', playerd: '0901000004' }
const oneLine = (text: string, max = 260) => text.replace(/\s+/g, ' ').trim().slice(0, max)
const err = (r: { body: { status?: string; error?: { code?: string; fields?: { code: string }[] } } | null }) =>
  r.body?.error ? `${r.body.error.code}${r.body.error.fields?.length ? ' ' + r.body.error.fields.map((f) => f.code).join(',') : ''}` : `status=${r.body?.status ?? '-'}`

/** email|size|range|status of every join request, ordered by e-mail. */
const requests = () => sql(
  "select u.email, j.group_size, j.group_skill_min || '-' || j.group_skill_max, j.status from public.join_requests j join auth.users u on u.id = j.requester_id order by u.email, j.id",
).split('\n').filter(Boolean)
const postId = (title = 'Post P - Friday doubles') => Number(sql(`select id from public.recruitment_posts where title = '${title}'`))
const requestId = (who: string) => Number(sql(`select j.id from public.join_requests j join auth.users u on u.id = j.requester_id where u.email = '${who}@padminton.vn'`))
const bookingCount = () => sql('select count(*) from public.bookings')

async function postState(request: APIRequestContext, id: number) {
  const p = (await api(request, 'guest', 'GET', `/posts/${id}`)).body
  return `${p.court_status}/${p.recruitment_status} q=${p.approved_headcount} r=${p.remaining}`
}

async function hostRow(page: Page, name: string) {
  return page.getByRole('table', { name: 'Yêu cầu vào kèo' }).getByRole('row').filter({ hasText: name })
}

async function myRequestStatus(page: Page) {
  await page.goto('/my-matches?tab=requests')
  const table = page.getByRole('table', { name: 'Danh sách yêu cầu đã gửi' })
  await expect(table).toBeVisible()
  return oneLine((await table.getByRole('row').allInnerTexts()).slice(1).join(' | '))
}

test('TC-58: a join request fails when the skill or the group skill range is outside the post\'s range (AC-38b, AC-06)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-58')
  await clock(request, `${D}T10:30:00+07:00`)
  const dir = shots('tc-58')
  const P = postId()
  const P2 = postId('Post P2 - Saturday doubles')
  const before = requests()
  log.push(`pre: D=${D}, clock 10:30:00; P ${await postState(request, P)}, P2 ${await postState(request, P2)}; requests ${before.join(' ; ')}`)
  try {
    await logIn(page, 'playerf') // run 1: requester skill Below Average
    await page.goto(`/matches/${P}`)
    await page.getByRole('button', { name: 'Gửi yêu cầu' }).click()
    const outside = page.getByText('Trình độ hồ sơ và khoảng trình độ nhóm phải nằm trong mức kèo nhận.')
    await expect(outside).toBeVisible()
    await expect(page).toHaveURL(new RegExp(`/matches/${P}$`))
    log.push('run 1 UI: Player F (Below Average) submits a group of 1 to P: "Trình độ hồ sơ và khoảng trình độ nhóm phải nằm trong mức kèo nhận."')
    await page.screenshot({ path: dir + '1-player-f-below-average.png', fullPage: true })
    const run1 = await api(request, 'playerf', 'POST', `/posts/${P}/join-requests`, { group_size: 1 })
    log.push(`run 1 API: HTTP ${run1.status} ${err(run1)}`)
    expect(run1.status).toBe(422)
    expect(run1.body.error.fields[0].code).toBe('join_skill_outside')

    await logOut(page) // run 2: group skill range [Below Average, Average]
    await logIn(page, 'playerc')
    await page.goto(`/matches/${P}`)
    await page.getByLabel('Số người trong nhóm, tính cả bạn').fill('2')
    await page.getByLabel('Trình độ thấp nhất (không bắt buộc)').selectOption('2')
    await page.getByLabel('Trình độ cao nhất (không bắt buộc)').selectOption('3')
    await page.getByRole('button', { name: 'Gửi yêu cầu' }).click()
    await expect(outside).toBeVisible()
    log.push('run 2 UI: Player C (Average) submits a group of 2 with [Below Average, Average]: the same skill error')
    await page.screenshot({ path: dir + '2-player-c-group-range-outside.png', fullPage: true })
    const run2 = await api(request, 'playerc', 'POST', `/posts/${P}/join-requests`, { group_size: 2, group_skill_min: 2, group_skill_max: 3 })
    log.push(`run 2 API: HTTP ${run2.status} ${err(run2)}`)
    expect(run2.status).toBe(422)
    expect(run2.body.error.fields[0].code).toBe('join_skill_outside')

    await logOut(page) // run 3 (AC-06): Player B lowers the skill to Weak while a request is Pending
    await logIn(page, 'playerb')
    await page.goto('/profile')
    await page.locator('#profile-skill').selectOption('1')
    await page.getByRole('button', { name: 'Lưu thay đổi' }).click()
    await expect(page.getByText('Đã lưu hồ sơ.')).toBeVisible()
    const stored = sql("select p.skill_level from public.user_profiles p join auth.users u on u.id = p.id where u.email = 'playerb@padminton.vn'")
    log.push(`run 3: Player B saves the skill Weak on P-02: "Đã lưu hồ sơ."; stored skill_level ${stored}`)
    expect(stored).toBe('1')
    await page.screenshot({ path: dir + '3-player-b-weak.png' })
    const mine = await myRequestStatus(page)
    log.push(`run 3: Player B's M-05 requests: ${mine}`)
    expect(mine).toContain('Chờ duyệt')
    const host = (await api(request, 'playera', 'GET', `/posts/${P}/join-requests`)).body.requests
    log.push(`run 3: host list of P (re-evaluates Pending requests): ${host.map((r: { requester_name: string; status: string }) => `${r.requester_name}/${r.status}`).join(', ')}`)
    expect(host.map((r: { status: string }) => r.status)).toEqual(['pending'])
    await page.screenshot({ path: dir + '4-player-b-request-still-pending.png', fullPage: true })
    await page.goto(`/matches/${P2}`)
    await page.getByRole('button', { name: 'Gửi yêu cầu' }).click()
    await expect(outside).toBeVisible()
    log.push('run 3 UI: Player B (now Weak) submits a group of 1 to P2: the same skill error')
    await page.screenshot({ path: dir + '5-player-b-p2-rejected.png', fullPage: true })
    const run3 = await api(request, 'playerb', 'POST', `/posts/${P2}/join-requests`, { group_size: 1 })
    log.push(`run 3 API: HTTP ${run3.status} ${err(run3)}`)
    expect(run3.status).toBe(422)
    expect(run3.body.error.fields[0].code).toBe('join_skill_outside')
    const after = requests()
    log.push(`post: requests ${after.join(' ; ')}; P ${await postState(request, P)}, P2 ${await postState(request, P2)}`)
    expect(after).toEqual(before)
    expect(await postState(request, P)).toContain('r=2')
    expect(await postState(request, P2)).toContain('r=2')
  } finally {
    const restored = await api(request, 'playerb', 'PATCH', '/me/profile', { skill_level: 3 })
    log.push(`cleanup: Player B's skill set back to Average (3) -> HTTP ${restored.status}`)
    record('TC-58', log)
  }
})

test('TC-59: a join request fails for the host, a second Pending request, after a rejection and on a Closed post (AC-38c-f)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-59')
  await clock(request, `${D}T10:30:00+07:00`)
  const dir = shots('tc-59')
  const P = postId()
  const P2 = postId('Post P2 - Closed session')
  const before = requests()
  log.push(`pre: D=${D}, clock 10:30:00; P ${await postState(request, P)}; P2 ${await postState(request, P2)} (hold deadline 10:00); requests ${before.join(' ; ')}`)
  const runs = [
    ['c', 'playera', P, 'the host', /Đây là kèo của bạn/, 403],
    ['d', 'playerb', P, 'Player B with a Pending request', /Yêu cầu của bạn[\s\S]*Chờ duyệt/, 409],
    ['e', 'playerc', P, 'Player C, rejected before', /Bị từ chối[\s\S]*Bạn không thể gửi lại yêu cầu cho kèo này sau khi bị từ chối\./, 409],
    ['f', 'playerd', P2, 'Player D on the Closed post P2', /Kèo đã đóng/, 409],
  ] as const
  await page.goto('/')
  for (const [run, who, id, what, panel, status] of runs) {
    await logOut(page)
    await logIn(page, who)
    await page.goto(`/matches/${id}`)
    const card = page.locator('section[aria-labelledby="join-title"]')
    await expect(card).toContainText(panel)
    await expect(page.getByRole('button', { name: 'Gửi yêu cầu' })).toHaveCount(0)
    log.push(`run ${run} UI (${what}): M-02 panel "${oneLine(await card.innerText(), 160)}"; no "Gửi yêu cầu"`)
    await page.screenshot({ path: dir + `${run}-${who}.png`, fullPage: true })
    const r = await api(request, who, 'POST', `/posts/${id}/join-requests`, { group_size: 1 })
    log.push(`run ${run} API: HTTP ${r.status} ${err(r)}`)
    expect(r.status).toBe(status)
  }
  const after = requests()
  log.push(`post: requests ${after.join(' ; ')}; P ${await postState(request, P)}`)
  expect(after).toEqual(before)
  expect(await postState(request, P)).toContain('r=2')
  record('TC-59', log)
})

test('TC-60: approval fails and the request stays Pending when the group is larger than the places left (AC-43)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-60')
  await clock(request, `${D}T10:30:00+07:00`)
  const dir = shots('tc-60')
  const P = postId()
  const before = requests()
  log.push(`pre: D=${D}, clock 10:30:00; P ${await postState(request, P)}; requests ${before.join(' ; ')}`)
  await logIn(page, 'playera')
  await page.goto(`/my-matches/${P}`)
  const row = await hostRow(page, 'Tran Thi Cuc')
  await expect(row.getByRole('button', { name: 'Duyệt Tran Thi Cuc' })).toBeDisabled()
  await expect(row).toContainText('Nhóm cần 2 chỗ, còn 1 chỗ.')
  log.push(`UI: M-04 row of Player C: "${oneLine(await row.innerText())}"; "Duyệt" disabled`)
  await page.screenshot({ path: dir + '1-host-approve-disabled.png', fullPage: true })
  const r = await api(request, 'playera', 'POST', `/posts/${P}/join-requests/${requestId('playerc')}/decision`, { decision: 'approve' })
  log.push(`API: host approves Player C's group of 2 with r = 1 -> HTTP ${r.status} ${err(r)}`)
  expect(r.status).toBe(409)
  expect(r.body.error.code).toBe('insufficient_places')
  const after = requests()
  log.push(`post: requests ${after.join(' ; ')}; P ${await postState(request, P)}`)
  expect(after).toEqual(before)
  expect(await postState(request, P)).toContain('q=1 r=1')
  await page.reload()
  await expect((await hostRow(page, 'Tran Thi Cuc'))).toContainText('Chờ duyệt')
  await page.screenshot({ path: dir + '2-request-still-pending.png', fullPage: true })
  record('TC-60', log)
})

test('TC-61: the second of two concurrent approvals fails when one place remains, 10 repetitions (AC-40)', async ({ page, context, request }) => {
  const log: string[] = []
  const dir = shots('tc-61')
  const winners: string[] = []
  await logIn(page, 'playera')
  const tab2 = await context.newPage()
  for (let rep = 0; rep <= 10; rep++) {
    const D = reset('tc-61')
    await clock(request, `${D}T10:30:00+07:00`)
    const P = postId()
    const ids = { playerc: requestId('playerc'), playerd: requestId('playerd') }
    await page.goto(`/my-matches/${P}`) // step 1: M-04 in tab 1 and tab 2
    await tab2.goto(`/my-matches/${P}`)
    await expect(page.getByRole('button', { name: 'Duyệt Tran Thi Cuc' })).toBeEnabled()
    await expect(tab2.getByRole('button', { name: 'Duyệt Pham Van Duc' })).toBeEnabled()
    let how: string
    let codes: string
    if (rep === 0) { // step 2 by hand: both tabs click Approve at the same moment
      how = 'UI, two tabs'
      await Promise.all([
        page.getByRole('button', { name: 'Duyệt Tran Thi Cuc' }).click(),
        tab2.getByRole('button', { name: 'Duyệt Pham Van Duc' }).click(),
      ])
      const outcome = /Đã duyệt nhóm của [^.]+\.|Yêu cầu đã hết hiệu lực\. Danh sách đã được cập nhật\.|Số chỗ còn lại không đủ[^.]*\./
      const said = await Promise.all([page, tab2].map(async (tab) => {
        const message = tab.getByText(outcome).first()
        await expect(message).toBeVisible()
        return oneLine(await message.innerText(), 90)
      }))
      codes = `tab 1 (C): "${said[0]}", tab 2 (D): "${said[1]}"`
    } else { // step 2 automated: both approvals sent to the API in parallel, tokens ready first
      how = 'API, parallel'
      const token = await tokenOf(request, 'playera')
      const send = (id: number) => request.post(`${API_BASE_URL}/posts/${P}/join-requests/${id}/decision`, {
        headers: { Authorization: 'Bearer ' + token }, data: { decision: 'approve' },
      })
      const [rc, rd] = await Promise.all([send(ids.playerc), send(ids.playerd)])
      const [bc, bd] = [await rc.json(), await rd.json()]
      codes = `C HTTP ${rc.status()} ${bc.status ?? bc.error?.code}, D HTTP ${rd.status()} ${bd.status ?? bd.error?.code}`
      expect(rc.status()).toBeLessThan(500)
      expect(rd.status()).toBeLessThan(500)
    }
    await page.reload() // step 3
    await tab2.reload()
    const rows = requests()
    const state = await postState(request, P)
    const approved = rows.filter((r) => r.endsWith('|approved')).map((r) => r.split('@')[0])
    const invalid = rows.filter((r) => r.endsWith('|invalid')).map((r) => r.split('@')[0])
    log.push(`rep ${rep} (${how}): ${codes}; requests ${rows.join(' ; ')}; P ${state}; bookings ${bookingCount()}`)
    expect(approved).toHaveLength(2) // R0 (Player B) and exactly one of R1, R2
    expect(approved).toContain('playerb')
    expect(invalid).toHaveLength(1)
    expect(state).toBe('held/full q=2 r=0')
    expect(bookingCount()).toBe('0')
    for (const tab of [page, tab2]) {
      const table = tab.getByRole('table', { name: 'Yêu cầu vào kèo' })
      await expect(table.getByText('Đã duyệt', { exact: true })).toHaveCount(2)
      await expect(table.getByText('Không còn hiệu lực', { exact: true })).toHaveCount(1)
    }
    winners.push(approved.find((w) => w !== 'playerb')!)
    if (rep <= 1) {
      await page.screenshot({ path: dir + `${rep + 1}-rep-${rep}-tab-1.png`, fullPage: true })
      await tab2.screenshot({ path: dir + `${rep + 1}-rep-${rep}-tab-2.png`, fullPage: true })
    }
  }
  log.push(`winners: ${winners.join(', ')} (C ${winners.filter((w) => w === 'playerc').length}, D ${winners.filter((w) => w === 'playerd').length})`)
  record('TC-61', log)
})

test('TC-62: request details and phone numbers are hidden from other players, before approval and from the start time (AC-42)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-62')
  await clock(request, `${D}T11:00:00+07:00`)
  const dir = shots('tc-62')
  const P = postId()
  const rB = requestId('playerb')
  const phones = async () => {
    const host = (await api(request, 'playera', 'GET', `/posts/${P}/join-requests`)).body.requests[0]
    const mine = (await api(request, 'playerb', 'GET', `/me/join-requests?post_id=${P}`)).body.requests[0]
    return { host: host.contact_phone, mine: mine.contact_phone, status: mine.status }
  }
  log.push(`pre: D=${D}, clock 11:00:00; P ${await postState(request, P)}; requests ${requests().join(' ; ')}`)

  await logIn(page, 'playerb') // (a) B views their own request; no number before approval
  await page.goto(`/matches/${P}`)
  const panel = page.locator('section[aria-labelledby="join-title"]')
  await expect(panel).toContainText('Chờ duyệt')
  await expect(panel).not.toContainText(PHONE.playera)
  const a = await phones()
  log.push(`(a) Player B's M-02: "${oneLine(await panel.innerText(), 120)}"; API: B sees ${a.status}, phone for B ${a.mine}, phone for the host ${a.host}`)
  expect([a.status, a.mine, a.host]).toEqual(['pending', null, null])
  await page.screenshot({ path: dir + '1-b-pending-no-phone.png', fullPage: true })

  await logOut(page) // (b) C opens P's request list
  await logIn(page, 'playerc')
  await page.goto(`/my-matches/${P}`)
  await expect(page.getByRole('heading', { name: 'Không có quyền truy cập' })).toBeVisible()
  await expect(page.locator('main')).not.toContainText('Le Minh Khoa')
  log.push(`(b) UI: Player C opens /my-matches/${P}: "${oneLine(await page.locator('main').innerText(), 120)}"`)
  await page.screenshot({ path: dir + '2-c-opens-request-list.png', fullPage: true })
  const before = requests()
  const b = await api(request, 'playerc', 'GET', `/posts/${P}/join-requests`)
  log.push(`(b) API: Player C reads P's request list -> HTTP ${b.status} ${err(b)}`)
  expect(b.status).toBe(403)
  expect(b.text).not.toContain(PHONE.playerb)
  const c = await api(request, 'playerc', 'POST', `/posts/${P}/join-requests/${rB}/decision`, { decision: 'approve' }) // (c)
  log.push(`(c) API: Player C approves Player B's request -> HTTP ${c.status} ${err(c)}; requests ${requests().join(' ; ')}`)
  expect(c.status).toBe(403)
  expect(requests()).toEqual(before)

  await logOut(page) // (d) A approves; A, B and C open P
  await logIn(page, 'playera')
  await page.goto(`/my-matches/${P}`)
  await expect(await hostRow(page, 'Le Minh Khoa')).not.toContainText(PHONE.playerb)
  await page.getByRole('button', { name: 'Duyệt Le Minh Khoa' }).click()
  await expect(page.getByText('Đã duyệt nhóm của Le Minh Khoa.')).toBeVisible()
  await expect(await hostRow(page, 'Le Minh Khoa')).toContainText(PHONE.playerb)
  log.push(`(d) A approves B on M-04; row: "${oneLine(await (await hostRow(page, 'Le Minh Khoa')).innerText())}"`)
  await page.screenshot({ path: dir + '3-a-sees-b-phone.png', fullPage: true })
  await logOut(page)
  await logIn(page, 'playerb')
  await page.goto(`/matches/${P}`)
  await expect(panel).toContainText(`Liên hệ chủ kèo · ${PHONE.playera}`)
  log.push(`(d) B's M-02: "${oneLine(await panel.innerText(), 160)}"`)
  await page.screenshot({ path: dir + '4-b-sees-a-phone.png', fullPage: true })
  await logOut(page)
  await logIn(page, 'playerc')
  await page.goto(`/matches/${P}`)
  await expect(page.locator('main')).toContainText('Post P - Friday doubles')
  for (const phone of [PHONE.playera, PHONE.playerb]) await expect(page.locator('body')).not.toContainText(phone)
  const publicPost = await api(request, 'playerc', 'GET', `/posts/${P}`)
  log.push(`(d) C's M-02 shows neither number; C's GET /posts/${P} contains a phone: ${[PHONE.playera, PHONE.playerb].some((x) => publicPost.text.includes(x))}`)
  expect([PHONE.playera, PHONE.playerb].some((x) => publicPost.text.includes(x))).toBe(false)
  await page.screenshot({ path: dir + '5-c-sees-no-phone.png', fullPage: true })

  await clock(request, `${D}T13:00:00+07:00`) // (e) the hold expires before the start: P becomes Closed
  log.push(`(e) clock 13:00:00: P ${await postState(request, P)}`)
  expect(await postState(request, P)).toMatch(/^hold_expired\/closed/)
  await clock(request, `${D}T18:59:00+07:00`)
  await logOut(page)
  await logIn(page, 'playera')
  await page.goto(`/my-matches/${P}`)
  await expect(await hostRow(page, 'Le Minh Khoa')).toContainText(PHONE.playerb)
  await page.screenshot({ path: dir + '6-a-sees-b-phone-at-18-59.png', fullPage: true })
  await logOut(page)
  await logIn(page, 'playerb')
  await page.goto(`/matches/${P}`)
  await expect(panel).toContainText(PHONE.playera)
  log.push(`(e) 18:59:00, P Closed: A's M-04 shows ${PHONE.playerb}; B's M-02: "${oneLine(await panel.innerText(), 160)}"`)
  await page.screenshot({ path: dir + '7-b-sees-a-phone-at-18-59.png', fullPage: true })
  for (const time of ['18:59:59', '19:00:00', '19:00:01']) {
    await clock(request, `${D}T${time}+07:00`)
    const e = await phones()
    log.push(`(e) API at ${time}: phone for the host ${e.host}, phone for B ${e.mine}`)
    expect([e.host, e.mine]).toEqual(time === '18:59:59' ? [PHONE.playerb, PHONE.playera] : [null, null])
  }
  await clock(request, `${D}T19:00:00+07:00`)
  await page.reload()
  await expect(page.locator('main')).toContainText('Post P - Friday doubles')
  await expect(page.locator('body')).not.toContainText(PHONE.playera)
  await page.screenshot({ path: dir + '8-b-no-phone-at-19-00.png', fullPage: true })
  await logOut(page)
  await logIn(page, 'playera')
  await page.goto(`/my-matches/${P}`)
  await expect(await hostRow(page, 'Le Minh Khoa')).toBeVisible()
  await expect(page.locator('body')).not.toContainText(PHONE.playerb)
  log.push('(e) UI at 19:00:00: neither A\'s M-04 nor B\'s M-02 shows a phone number')
  await page.screenshot({ path: dir + '9-a-no-phone-at-19-00.png', fullPage: true })
  record('TC-62', log)
})

test('TC-79: a valid group of 2 submits a join request to an open post (AC-37)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('f08-post')
  await clock(request, `${D}T10:00:00+07:00`)
  const dir = shots('tc-79')
  const P = postId()
  log.push(`pre: D=${D}, clock 10:00:00; P ${await postState(request, P)}; no request; Player E is Above Average`)
  await logIn(page, 'playere')
  await page.goto(`/matches/${P}`)
  await page.getByLabel('Số người trong nhóm, tính cả bạn').fill('2')
  await page.getByLabel('Trình độ thấp nhất (không bắt buộc)').selectOption('3')
  await page.getByLabel('Trình độ cao nhất (không bắt buộc)').selectOption('4')
  await page.getByLabel('Lời nhắn cho chủ kèo (không bắt buộc)').fill('We play doubles')
  await page.screenshot({ path: dir + '1-join-form.png', fullPage: true })
  await page.getByRole('button', { name: 'Gửi yêu cầu' }).click()
  await expect(page).toHaveURL(/\/my-matches\?tab=requests/)
  const mine = oneLine((await page.getByRole('table', { name: 'Danh sách yêu cầu đã gửi' }).getByRole('row').allInnerTexts()).slice(1).join(' | '))
  log.push(`Player E's M-05 after submitting: ${mine}`)
  expect(mine).toContain('Chờ duyệt')
  await page.screenshot({ path: dir + '2-requester-sees-pending.png', fullPage: true })
  const row = sql("select j.group_size, j.group_skill_min, j.group_skill_max, j.message, j.status from public.join_requests j join auth.users u on u.id = j.requester_id where u.email = 'playere@padminton.vn'")
  log.push(`database: size|min|max|message|status = ${row}; P ${await postState(request, P)}`)
  expect(row).toBe('2|3|4|We play doubles|pending')
  expect(await postState(request, P)).toContain('q=0 r=2')

  await logOut(page) // the host sees the group skill range and the message
  await logIn(page, 'playera')
  await page.goto(`/my-matches/${P}`)
  const host = await hostRow(page, 'Hoang Thi Em')
  await expect(host).toContainText('We play doubles')
  await expect(host).toContainText('Mức 3 – Trung bình (TB) đến Mức 4 – Trung bình khá (TB+)')
  await expect(host).toContainText('2 người')
  log.push(`host M-04 row: "${oneLine(await host.innerText())}"`)
  await page.screenshot({ path: dir + '3-host-sees-range-and-message.png', fullPage: true })

  await logOut(page) // other players see neither
  await logIn(page, 'playerc')
  await page.goto(`/matches/${P}`)
  await expect(page.locator('main')).toContainText('Post P - Friday doubles')
  await expect(page.locator('body')).not.toContainText('We play doubles')
  await page.screenshot({ path: dir + '4-other-player-sees-nothing.png', fullPage: true })
  const list = await api(request, 'playerc', 'GET', `/posts/${P}/join-requests`)
  const pub = await api(request, 'playerc', 'GET', `/posts/${P}`)
  const board = await api(request, 'guest', 'GET', `/posts?date=${D}`)
  log.push(`Player C: M-02 has no message; GET request list -> HTTP ${list.status} ${err(list)}; GET /posts/${P} and the board contain the message or range: ${[pub.text, board.text].some((t) => t.includes('We play doubles') || t.includes('group_skill'))}`)
  expect(list.status).toBe(403)
  expect([pub.text, board.text].some((t) => t.includes('We play doubles') || t.includes('group_skill'))).toBe(false)
  record('TC-79', log)
})

test('TC-80: approving the group that fills the post makes it Full and the other requests Invalid (AC-39, AC-42, AC-44)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-80')
  await clock(request, `${D}T11:00:00+07:00`)
  const dir = shots('tc-80')
  const P = postId()
  const holdBefore = claims()
  await logIn(page, 'playera') // step 1
  await page.goto(`/my-matches/${P}`)
  const table = page.getByRole('table', { name: 'Yêu cầu vào kèo' })
  await expect(table.getByText('Chờ duyệt', { exact: true })).toHaveCount(3)
  log.push(`step 1: M-04: ${(await table.getByRole('row').allInnerTexts()).slice(1).map((t) => oneLine(t, 90)).join(' | ')}; P ${await postState(request, P)}`)
  expect(await postState(request, P)).toBe('held/recruiting q=0 r=2')
  await page.screenshot({ path: dir + '1-three-pending.png', fullPage: true })
  await page.getByRole('button', { name: 'Duyệt Le Minh Khoa' }).click() // step 2
  await expect(page.getByText('Đã duyệt nhóm của Le Minh Khoa.')).toBeVisible()
  await expect(await hostRow(page, 'Le Minh Khoa')).toContainText('Đã duyệt') // step 3
  await expect(await hostRow(page, 'Tran Thi Cuc')).toContainText('Không còn hiệu lực')
  await expect(await hostRow(page, 'Pham Van Duc')).toContainText('Không còn hiệu lực')
  const state = await postState(request, P)
  log.push(`steps 2-3: approve R1; M-04: ${(await table.getByRole('row').allInnerTexts()).slice(1).map((t) => oneLine(t, 110)).join(' | ')}; P ${state}; requests ${requests().join(' ; ')}`)
  expect(state).toBe('held/full q=2 r=0')
  await page.screenshot({ path: dir + '2-approved-post-full.png', fullPage: true })
  for (const who of ['playerc', 'playerd']) { // step 4
    await logOut(page)
    await logIn(page, who)
    const mine = await myRequestStatus(page)
    log.push(`step 4: ${who}'s M-05: ${mine}`)
    expect(mine).toContain('Không còn hiệu lực')
    await page.screenshot({ path: dir + `3-${who}-sees-invalid.png`, fullPage: true })
  }
  const slots = await publicSlots(request, D, 2) // step 5
  log.push(`step 5: Court 2 19:00=${slots['19:00']} 20:00=${slots['20:00']}; bookings ${bookingCount()}; claims unchanged ${JSON.stringify(claims()) === JSON.stringify(holdBefore)}`)
  expect([slots['19:00'], slots['20:00']]).toEqual(['held/recruitment_hold', 'held/recruitment_hold'])
  expect(bookingCount()).toBe('0')
  expect(claims()).toEqual(holdBefore)
  await logOut(page) // step 6 (11:00, before 19:00)
  await logIn(page, 'playera')
  await page.goto(`/my-matches/${P}`)
  await expect(await hostRow(page, 'Le Minh Khoa')).toContainText(PHONE.playerb)
  await expect(page.locator('body')).not.toContainText(PHONE.playerc)
  await page.screenshot({ path: dir + '4-a-sees-b-phone.png', fullPage: true })
  await logOut(page)
  await logIn(page, 'playerb')
  await page.goto(`/matches/${P}`)
  await expect(page.locator('section[aria-labelledby="join-title"]')).toContainText(`Liên hệ chủ kèo · ${PHONE.playera}`)
  await page.screenshot({ path: dir + '5-b-sees-a-phone.png', fullPage: true })
  await logOut(page)
  await logIn(page, 'playerc')
  await page.goto(`/matches/${P}`)
  await expect(page.locator('main')).toContainText('Post P - Friday doubles')
  for (const phone of [PHONE.playera, PHONE.playerb]) await expect(page.locator('body')).not.toContainText(phone)
  log.push(`step 6: A sees B's ${PHONE.playerb} on M-04; B sees "Liên hệ chủ kèo · ${PHONE.playera}" on M-02; C sees neither on M-02`)
  await page.screenshot({ path: dir + '6-c-sees-no-phone.png', fullPage: true })
  record('TC-80', log)
})

test('TC-81: the host rejects a Pending request; q and r are unchanged (AC-41)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-80')
  await clock(request, `${D}T11:00:00+07:00`)
  const dir = shots('tc-81')
  const P = postId()
  log.push(`pre: D=${D}, clock 11:00:00; P ${await postState(request, P)}; requests ${requests().join(' ; ')}`)
  await logIn(page, 'playera')
  await page.goto(`/my-matches/${P}`)
  await expect(await hostRow(page, 'Le Minh Khoa')).toContainText('2 người')
  await page.screenshot({ path: dir + '1-pending-group-of-2.png', fullPage: true })
  await page.getByRole('button', { name: 'Từ chối Le Minh Khoa' }).click()
  await expect(page.getByText('Yêu cầu của Le Minh Khoa đã bị từ chối.')).toBeVisible()
  await expect(await hostRow(page, 'Le Minh Khoa')).toContainText('Bị từ chối')
  const state = await postState(request, P)
  log.push(`host rejects R1 (Player B, 2 people): "Yêu cầu của Le Minh Khoa đã bị từ chối."; requests ${requests().join(' ; ')}; P ${state}`)
  expect(requests()).toContain('playerb@padminton.vn|2|3-3|rejected')
  expect(state).toBe('held/recruiting q=0 r=2')
  await page.screenshot({ path: dir + '2-rejected.png', fullPage: true })
  await logOut(page)
  await logIn(page, 'playerb')
  await page.goto(`/matches/${P}`)
  await expect(page.locator('section[aria-labelledby="join-title"]')).toContainText('Bị từ chối')
  log.push(`Player B's M-02: "${oneLine(await page.locator('section[aria-labelledby="join-title"]').innerText(), 160)}"`)
  await page.screenshot({ path: dir + '3-b-sees-rejected.png', fullPage: true })
  record('TC-81', log)
})
