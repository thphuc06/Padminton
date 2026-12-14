// F06 Recruitment posts: system and acceptance runs of PA4 TC-54-TC-57, TC-77 and TC-88 on the
// local stack (#175). TC-54 and TC-77 follow specifications 4.2.11 and 4.2.17; the other cases
// have no 4.2 specification, so their steps and expected results follow the acceptance criteria
// named in Table 4.1 (PA2 Section 5.4: AC-30, AC-32, AC-33, AC-31 and AC-34).
import { test, type APIRequestContext, type Page } from '@playwright/test'

import {
  API_BASE_URL, api, claims, clock, expect, logIn, logOut, plusDays, publicSlots, READY, record, reset, shots, slot, sql, tokenOf,
} from './support.ts'

test.describe.configure({ mode: 'serial', timeout: 300_000 })
test.use({ viewport: { width: 1280, height: 900 } })

test.beforeAll(() => {
  expect(READY, 'TEST_PLAYER_PASSWORD, TEST_ADMIN_PASSWORD and SUPABASE_ANON_KEY are needed').toBe(true)
})

const oneLine = (text: string, max = 260) => text.replace(/\s+/g, ' ').trim().slice(0, max)
const err = (r: { status: number; body: { error?: { code?: string; fields?: { code: string }[] } } | null }) =>
  `HTTP ${r.status} ${r.body?.error?.code ?? ''}${r.body?.error?.fields?.length ? ' ' + r.body.error.fields.map((f) => f.code).join(',') : ''}`.trim()
const postId = (title = 'Post P - Friday doubles') => Number(sql(`select id from public.recruitment_posts where title = '${title}'`))
/** email|status|skill snapshot of every join request, ordered by e-mail. */
const requests = () => sql(
  "select u.email, j.status, j.skill_snapshot from public.join_requests j join auth.users u on u.id = j.requester_id order by u.email, j.id",
).split('\n').filter(Boolean)
/** The stored post row, its hold and its images: compared before and after a rejected edit. */
const stored = (id: number) => sql(
  `select p.title, coalesce(p.description, '-'), p.skill_min, p.skill_max, p.host_group_headcount, p.additional_places, p.approved_headcount, c.court_id, lower(c.period), upper(c.period), c.expires_at, (select count(*) from public.post_images i where i.post_id = p.id) from public.recruitment_posts p join public.court_claims c on c.id = p.claim_id where p.id = ${id}`,
)

async function state(request: APIRequestContext, id: number) {
  const p = (await api(request, 'guest', 'GET', `/posts/${id}`)).body
  return `${p.court_status}/${p.recruitment_status} h=${p.host_group_headcount} a=${p.additional_places} q=${p.approved_headcount} r=${p.remaining} deadline=${p.hold_expires_at?.slice(11, 19) ?? '-'}`
}

/** PATCH /posts/{id} as a test account, with form fields and optional image files (UC-18). */
async function editPost(
  request: APIRequestContext, who: string, id: number, fields: Record<string, string>,
  file?: { name: string; mimeType: string; buffer: Buffer },
) {
  const multipart: Record<string, string | { name: string; mimeType: string; buffer: Buffer }> = { ...fields }
  if (file) multipart.images = file
  const r = await request.fetch(`${API_BASE_URL}/posts/${id}`, {
    method: 'PATCH', headers: { Authorization: 'Bearer ' + (await tokenOf(request, who)) }, multipart,
  })
  const text = await r.text()
  let body = null
  try { body = JSON.parse(text) } catch { /* not JSON */ }
  return { status: r.status(), body }
}

async function onBoard(request: APIRequestContext, D: string, id: number) {
  const list = (await api(request, 'guest', 'GET', `/posts?date=${D}`)).body as { id: number }[]
  return list.some((p) => p.id === id)
}

/** Opens M-03 from G-02 for consecutive slots of a court, as UC-08 steps 1-2. */
async function openNewMatch(page: Page, court: number, day: string, starts: string[]) {
  await page.goto(`/courts/${court}?date=${day}`)
  for (const start of starts) await slot(page, start).click()
  await page.getByRole('link', { name: 'Tạo kèo' }).click()
  await expect(page.getByRole('heading', { name: 'Tạo kèo', level: 1 })).toBeVisible()
}

async function fillMatch(page: Page) {
  await page.getByLabel('Tiêu đề').fill('Friday doubles')
  await page.getByLabel('Mô tả (không bắt buộc)').fill('')
  await page.getByLabel('Từ mức').selectOption('3')
  await page.getByLabel('Đến mức').selectOption('5')
  await page.getByLabel('Nhóm của bạn').fill('4')
  await page.getByLabel('Cần tuyển thêm').fill('2')
}

const GIF = { name: 'photo.gif', mimeType: 'image/gif', buffer: Buffer.concat([Buffer.from('GIF89a'), Buffer.alloc(64, 1)]) }

test('TC-54: join requests and approvals fail once the post\'s hold has expired (AC-29)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-54')
  await clock(request, `${D}T12:59:59+07:00`)
  const dir = shots('tc-54')
  const P = postId()
  log.push(`pre: D=${D}, clock 12:59:59; P ${await state(request, P)}; requests ${requests().join(' ; ')}`)

  await page.goto(`/matches?date=${D}`) // step 1
  await expect(page.getByRole('heading', { name: 'Post P - Friday doubles' })).toBeVisible()
  const listed = await onBoard(request, D, P)
  const before = (await publicSlots(request, D, 2))['19:00']
  log.push(`step 1 (12:59:59): P on the board: ${listed}; Court 2 19:00 = ${before}`)
  expect([listed, before]).toEqual([true, 'held/recruitment_hold'])
  await page.screenshot({ path: dir + '1-board-12-59-59.png', fullPage: true })

  await clock(request, `${D}T13:00:00+07:00`) // step 2
  log.push('step 2: clock 13:00:00')

  await logIn(page, 'playera') // step 3
  await page.goto(`/my-matches/${P}`)
  await expect(page.getByRole('heading', { name: 'Post P - Friday doubles', level: 1 })).toBeVisible()
  const approveButtons = await page.getByRole('button', { name: /^Duyệt / }).count()
  log.push(`step 3: M-04 shows ${approveButtons} "Duyệt" button(s); page: "${oneLine(await page.locator('main').innerText(), 220)}"`)
  await page.screenshot({ path: dir + '2-host-m04-13-00.png', fullPage: true })
  const r2 = Number(sql("select j.id from public.join_requests j join auth.users u on u.id = j.requester_id where u.email = 'playerc@padminton.vn'"))
  const approve = await api(request, 'playera', 'POST', `/posts/${P}/join-requests/${r2}/decision`, { decision: 'approve' })
  log.push(`step 3: Player A approves R2 (API): HTTP ${approve.status}, R2 returned as "${approve.body?.status}"; requests ${requests().join(' ; ')}; P ${await state(request, P)}`)
  // The approval is not granted: the API answers with R2 as it now is (Invalid, AC-43 persists
  // the expiry on this read) instead of an error code. The specification names no HTTP code.
  expect(approve.body?.status).toBe('invalid')
  expect(approveButtons).toBe(0)
  expect(requests()).toEqual(['playerb@padminton.vn|approved|3', 'playerc@padminton.vn|invalid|3'])
  expect(await state(request, P)).toContain('q=1')

  await logOut(page) // step 4
  await logIn(page, 'playerd')
  await page.goto(`/matches/${P}`)
  const form = await page.getByRole('button', { name: 'Gửi yêu cầu' }).count()
  const join = await api(request, 'playerd', 'POST', `/posts/${P}/join-requests`, { group_size: 1 })
  log.push(`step 4: M-02 offers "Gửi yêu cầu": ${form > 0}; Player D's request (API): ${err(join)}; requests of D: ${sql("select count(*) from public.join_requests j join auth.users u on u.id = j.requester_id where u.email = 'playerd@padminton.vn'")}`)
  expect(join.status).toBe(409)
  expect(join.body.error.code).toBe('recruitment_unavailable')
  await page.screenshot({ path: dir + '3-player-d-m02.png', fullPage: true })

  await logOut(page) // step 5
  await page.goto(`/matches?date=${D}`)
  await expect(page.getByRole('heading', { name: 'Post P - Friday doubles' })).toHaveCount(0)
  const after = (await publicSlots(request, D, 2))['19:00']
  log.push(`step 5: P on the board: ${await onBoard(request, D, P)}; Court 2 19:00 = ${after}`)
  expect(await onBoard(request, D, P)).toBe(false)
  expect(after).toBe('available')
  await page.screenshot({ path: dir + '4-board-13-00.png', fullPage: true })

  await logIn(page, 'playerb') // step 6
  await page.goto(`/matches/${P}`)
  await expect(page.getByText('Hết hạn giữ sân').first()).toBeVisible()
  await expect(page.getByText('Đã đóng').first()).toBeVisible()
  await expect(page.getByText('Kèo không còn sân: hạn giữ sân đã qua mà chưa xác nhận đặt sân.')).toBeVisible()
  log.push(`step 6: Player B sees P as "Hết hạn giữ sân", "Đã đóng" and "Kèo không còn sân…"; P ${await state(request, P)}; bookings ${sql('select count(*) from public.bookings')}`)
  expect(await state(request, P)).toContain('hold_expired/closed')
  expect(sql('select count(*) from public.bookings')).toBe('0')
  await page.screenshot({ path: dir + '5-player-b-m02.png', fullPage: true })
  record('TC-54', log)
})

test('TC-55: a third post fails when the host already has two valid holds (AC-30)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-55')
  await clock(request, `${D}T10:30:00+07:00`)
  const dir = shots('tc-55')
  const P = postId()
  const before = claims()
  log.push(`pre: D=${D}, clock 10:30; claims ${before.join(' ; ')}`)

  await logIn(page, 'playera')
  await openNewMatch(page, 4, D, ['19:00', '20:00'])
  const notice = page.getByRole('alert').filter({ hasText: 'Bạn đang giữ tạm 2/2 sân' })
  await expect(notice).toBeVisible()
  log.push(`M-03 for Court 4, 19:00–21:00: "${oneLine(await notice.innerText())}"`)
  await page.screenshot({ path: dir + '1-limit-notice.png', fullPage: true })
  const third = await api(request, 'playera', 'POST', '/posts', undefined, {
    court_id: '4', start: `${D}T19:00:00+07:00`, end: `${D}T21:00:00+07:00`, title: 'Third post',
    skill_min: '3', skill_max: '5', host_group_headcount: '4', additional_places: '2',
  })
  log.push(`third post (API): ${err(third)}; claims unchanged: ${JSON.stringify(claims()) === JSON.stringify(before)}`)
  expect(third.status).toBe(409)
  expect(third.body.error.code).toBe('hold_limit_reached')
  expect(claims()).toEqual(before)

  const deadline = sql(`select c.expires_at from public.recruitment_posts p join public.court_claims c on c.id = p.claim_id where p.id = ${P}`)
  await page.goto(`/my-matches/${P}`) // refresh the post
  await page.reload()
  const png = { name: 'new.png', mimeType: 'image/png', buffer: await page.screenshot({ type: 'png', clip: { x: 0, y: 0, width: 48, height: 36 } }) }
  const edited = await editPost(request, 'playera', P, { title: 'Post P - Friday doubles' }, png)
  const after = sql(`select c.expires_at from public.recruitment_posts p join public.court_claims c on c.id = p.claim_id where p.id = ${P}`)
  log.push(`refresh and image edit of P: ${err(edited)}; deadline ${deadline} -> ${after}; P ${await state(request, P)}`)
  expect(edited.status).toBe(200)
  expect(after).toBe(deadline)
  await page.reload()
  await page.screenshot({ path: dir + '2-p-after-edit.png', fullPage: true })
  record('TC-55', log)
})

test('TC-56: an edit that breaks a rule is rejected as a whole (AC-32)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('f09-hold') // P: h = 4, a = q = 2 (Players B and C Approved)
  await clock(request, `${D}T10:30:00+07:00`)
  const dir = shots('tc-56')
  const P = postId()
  const before = stored(P)
  const people = requests()
  log.push(`pre: D=${D}, clock 10:30; P ${await state(request, P)}; stored ${before}`)

  const cases: [string, () => Promise<{ status: number; body: unknown }>, number, string][] = [
    ['not the host (Player B)', () => editPost(request, 'playerb', P, { title: 'Hijacked' }), 403, 'forbidden'],
    ['a = 1 < q = 2', () => editPost(request, 'playera', P, { additional_places: '1', title: 'Smaller' }), 422, 'below_approved'],
    ['h = 0', () => editPost(request, 'playera', P, { host_group_headcount: '0', title: 'No host group' }), 422, ''],
    ['GIF image', () => editPost(request, 'playera', P, { title: 'With a GIF' }, GIF), 415, ''],
    ['court change', () => editPost(request, 'playera', P, { court_id: '3', title: 'Other court' }), 422, ''],
    ['time change', () => editPost(request, 'playera', P, { start: `${D}T17:00:00+07:00`, title: 'Other time' }), 422, ''],
  ]
  for (const [name, run, status, code] of cases) {
    const r = await run()
    const unchanged = stored(P) === before && JSON.stringify(requests()) === JSON.stringify(people)
    log.push(`${name}: ${err(r as never)}; post, hold and requests unchanged: ${unchanged}`)
    expect(r.status === status || (status === 415 && [413, 415, 422].includes(r.status))).toBe(true)
    if (code) expect(JSON.stringify(r.body)).toContain(code)
    expect(unchanged).toBe(true)
  }

  await logIn(page, 'playera') // the same a < q rule in the M-04 edit dialog
  await page.goto(`/my-matches/${P}`)
  await page.getByRole('button', { name: 'Sửa kèo' }).click()
  const dialog = page.getByRole('dialog', { name: 'Sửa kèo' })
  await dialog.getByLabel('Cần tuyển thêm').fill('1')
  await dialog.getByRole('button', { name: 'Lưu thay đổi' }).click()
  await expect(dialog.getByText('Số người cần tuyển không được ít hơn số người đã được duyệt.')).toBeVisible()
  log.push('M-04 edit dialog with a = 1: "Số người cần tuyển không được ít hơn số người đã được duyệt."')
  await page.screenshot({ path: dir + '1-below-approved.png' })
  await dialog.getByRole('button', { name: 'Hủy' }).click()

  await clock(request, `${D}T13:00:00+07:00`) // a Closed post (the hold expired)
  const closed = await editPost(request, 'playera', P, { title: 'After the deadline' })
  log.push(`Closed post at 13:00: ${err(closed)}; P ${await state(request, P)}; stored unchanged: ${stored(P) === before}`)
  expect(closed.status).toBe(409)
  expect(closed.body.error.code).toBe('post_not_editable')
  expect(stored(P)).toBe(before)
  await page.reload()
  await expect(page.getByRole('button', { name: 'Sửa kèo' })).toHaveCount(0)
  await page.screenshot({ path: dir + '2-closed-post.png', fullPage: true })
  log.push('M-04 at 13:00 offers no "Sửa kèo"')
  record('TC-56', log)
})

test('TC-57: narrowing the skill range makes a Pending request Invalid (AC-33)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-54') // B Approved (Average), C Pending (Average)
  await clock(request, `${D}T10:30:00+07:00`)
  const dir = shots('tc-57')
  const P = postId()
  log.push(`pre: D=${D}, clock 10:30; P ${await state(request, P)}; requests ${requests().join(' ; ')}`)

  await logIn(page, 'playera')
  await page.goto(`/my-matches/${P}`)
  await page.getByRole('button', { name: 'Sửa kèo' }).click()
  const dialog = page.getByRole('dialog', { name: 'Sửa kèo' })
  await dialog.getByLabel('Từ mức').selectOption('4')
  await page.screenshot({ path: dir + '1-edit-range.png' })
  await dialog.getByRole('button', { name: 'Lưu thay đổi' }).click()
  await expect(page.getByText('Đã lưu thay đổi của kèo.')).toBeVisible()
  const after = requests()
  log.push(`host saves [Above Average, Good]: P ${await state(request, P)}; requests ${after.join(' ; ')}`)
  expect(after).toEqual(['playerb@padminton.vn|approved|3', 'playerc@padminton.vn|invalid|3'])
  expect(await state(request, P)).toContain('q=1 r=1')
  await page.screenshot({ path: dir + '2-after-save.png', fullPage: true })

  const average = await api(request, 'playerd', 'POST', `/posts/${P}/join-requests`, { group_size: 1 })
  const above = await api(request, 'playere', 'POST', `/posts/${P}/join-requests`, { group_size: 1 })
  log.push(`new requests: Player D (Average) ${err(average)}; Player E (Above Average) HTTP ${above.status} ${above.body?.status ?? ''}`)
  expect(average.status).toBeGreaterThanOrEqual(400)
  expect(above.status).toBe(201)
  record('TC-57', log)
})

test('TC-77: a player publishes a post with a court hold (AC-26; BR-07, BR-10)', async ({ page, request }) => {
  const log: string[] = []
  const dir = shots('tc-77')
  const runs: [string, number, string[], string | null][] = [
    ['run 1: 19:00–21:00 on D, no image', 0, ['19:00', '20:00'], null],
    ['run 2: 19:00–21:00 on D, one JPG', 0, ['19:00', '20:00'], 'jpg'],
    ['run 3: 20:00–22:00 on D + 3, no image', 3, ['20:00', '21:00'], null],
  ]
  for (const [index, [name, offset, starts, image]] of runs.entries()) {
    const D = reset() // step 1: each run is independent
    await clock(request, `${D}T10:00:00+07:00`)
    const day = plusDays(D, offset)
    await logIn(page, 'playera')
    await openNewMatch(page, 2, day, starts) // step 2
    for (const label of ['Tiêu đề', 'Từ mức', 'Đến mức', 'Nhóm của bạn', 'Cần tuyển thêm']) {
      await expect(page.getByLabel(label)).toBeVisible()
    }
    await expect(page.getByText(/Giữ sân tạm đến/)).toBeVisible()
    await fillMatch(page) // step 3
    if (image) {
      const jpg = await page.screenshot({ type: 'jpeg', quality: 60, clip: { x: 0, y: 0, width: 64, height: 48 } })
      await page.locator('input[type="file"]').setInputFiles([{ name: 'court.jpg', mimeType: 'image/jpeg', buffer: jpg }])
    }
    await page.getByRole('button', { name: 'Đăng kèo và giữ sân' }).click() // step 4
    await expect(page).toHaveURL(/\/my-matches\/\d+$/)
    const id = Number(new URL(page.url()).pathname.split('/').pop())
    await expect(page.getByText('Đang giữ sân – chưa đặt sân').first()).toBeVisible()
    await page.screenshot({ path: dir + `${index + 1}-run-${index + 1}.png`, fullPage: true })
    const p = (await api(request, 'guest', 'GET', `/posts/${id}`)).body // step 5
    const schedule = (await publicSlots(request, day, 2))[starts[0]]
    const holds = sql("select count(*) from public.court_claims c join auth.users u on u.id = c.owner_id where u.email = 'playera@padminton.vn' and c.kind = 'temporary_hold' and c.status = 'active'")
    log.push(`${name}: post ${id} ${p.court_status}/${p.recruitment_status}, deadline ${p.hold_expires_at}, N=${p.planned_total}, r=${p.remaining}, images ${p.images.length}; G-02 ${starts[0]} = ${schedule}; valid holds of A ${holds}`)
    const deadline = offset === 3 ? `${plusDays(D, 2)}T10:00:00+07:00` : `${D}T13:00:00+07:00`
    expect([p.hold_expires_at, p.planned_total, p.remaining, p.images.length, schedule, holds]).toEqual(
      [deadline, 6, 2, image ? 1 : 0, 'held/recruitment_hold', '1'],
    )
    expect(`${p.court_status}/${p.recruitment_status}`).toBe('held/recruiting')
    await logOut(page)
  }
  record('TC-77', log)
})

test('TC-88: the host raises the target of a Full post, which reopens (AC-31, AC-34)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('tc-88') // Full: h = 4, a = q = 2; Player D's request Invalid
  await clock(request, `${D}T10:30:00+07:00`)
  const dir = shots('tc-88')
  const P = postId()
  const deadline = (await api(request, 'guest', 'GET', `/posts/${P}`)).body.hold_expires_at
  log.push(`pre: D=${D}, clock 10:30; P ${await state(request, P)}; requests ${requests().join(' ; ')}`)
  expect(await state(request, P)).toContain('held/full')

  await logIn(page, 'playera')
  await page.goto(`/my-matches/${P}`)
  await page.getByRole('button', { name: 'Sửa kèo' }).click()
  const dialog = page.getByRole('dialog', { name: 'Sửa kèo' })
  await dialog.getByLabel('Cần tuyển thêm').fill('3')
  await expect(dialog.getByText('Tổng số người dự kiến: 7 người')).toBeVisible()
  await page.screenshot({ path: dir + '1-edit-target.png' })
  await dialog.getByRole('button', { name: 'Lưu thay đổi' }).click()
  await expect(page.getByText('Đã lưu thay đổi của kèo.')).toBeVisible()
  await page.screenshot({ path: dir + '2-recruiting-again.png', fullPage: true })

  const p = (await api(request, 'guest', 'GET', `/posts/${P}`)).body
  log.push(`after a = 3: P ${await state(request, P)}; requests ${requests().join(' ; ')}; on the board: ${await onBoard(request, D, P)}`)
  expect([p.recruitment_status, p.additional_places, p.approved_headcount, p.remaining, p.planned_total, p.hold_expires_at]).toEqual(
    ['recruiting', 3, 2, 1, 7, deadline],
  )
  expect(requests()).toEqual(['playerb@padminton.vn|approved|3', 'playerc@padminton.vn|approved|3', 'playerd@padminton.vn|invalid|3'])
  expect(await onBoard(request, D, P)).toBe(true)
  record('TC-88', log)
})
