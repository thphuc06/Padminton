import { test } from '@playwright/test'

import {
  createMatch,
  expect,
  fillMatch,
  freeInterval,
  FRIDAY_DOUBLES,
  hhmm,
  horizontalOverflow,
  logIn,
  openNewMatch,
  pngImage,
  registerPlayer,
  venueDate,
} from './f06-support.ts'

// F06 in the browser: UC-08 Create recruitment post with court hold (FR-30–FR-34; AC-26–AC-28,
// AC-30; NFR-03, NFR-12) against the API, Supabase Auth and Supabase Storage. Rules that need the
// test clock or other features (hold expiry, a < q, approvals) are covered by the backend tests
// (src/backend/tests/integration/test_posts_api.py). See f06-support.ts for the test data.

test.describe.configure({ timeout: 90_000 })

const vnd = (amount: number) => `${new Intl.NumberFormat('vi-VN').format(amount)} đ`

test('a player creates a match with an image and the court is held for it (UC-08, AC-26, FR-32)', async ({
  page,
  request,
}) => {
  // TC-77
  const email = await registerPlayer(request)
  const interval = await freeInterval(request)
  await logIn(page, email)

  await openNewMatch(page, interval)
  // M-03 is opened from a court: "Sân" is the current section, not the M-01 match board.
  const nav = page.getByRole('navigation', { name: 'Điều hướng chính' })
  await expect(nav.getByRole('link', { name: 'Sân' })).toHaveAttribute('aria-current', 'location')
  await expect(nav.getByRole('link', { name: 'Kèo', exact: true })).not.toHaveAttribute('aria-current')
  // M-03 shows what will be held, by the server: court, time, price, deadline and the hold count.
  const summary = page.getByRole('complementary', { name: 'Khung giờ đã chọn' })
  await expect(summary).toContainText(interval.courtName)
  await expect(summary).toContainText(`${hhmm(interval.start)}–${hhmm(interval.end)}`)
  await expect(summary).toContainText(`Tiền sân dự kiến ${vnd(interval.price)}`)
  await expect(summary).toContainText('Bạn đang giữ 0/2 sân cho kèo')

  await fillMatch(page, FRIDAY_DOUBLES)
  await expect(page.getByText('Tổng số người dự kiến: 6 người')).toBeVisible() // N = h + a
  await page.locator('input[type="file"]').setInputFiles([pngImage('court.png', [15, 118, 110])])
  await expect(page.getByText('1/3 ảnh')).toBeVisible()
  await expect(page.getByRole('img', { name: 'Ảnh mới 1: court.png' })).toBeVisible()
  await page.getByRole('button', { name: 'Đăng kèo và giữ sân' }).click()

  // UC-08 step 6 / FR-32: the post says the court is held, not booked, until its deadline.
  await expect(page).toHaveURL(/\/my-matches\/\d+$/)
  await expect(page.getByText(/^✓ Đã đăng kèo\. Sân đang được giữ tạm cho kèo đến/)).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Friday doubles', level: 1 })).toBeVisible()
  await expect(nav.getByRole('link', { name: 'Kèo của tôi' })).toHaveAttribute('aria-current', 'location')
  const badges = page.locator('.status-badge')
  await expect(badges.filter({ hasText: 'Đang giữ sân – chưa đặt sân' })).toBeVisible()
  await expect(badges.filter({ hasText: 'Đang tuyển' })).toBeVisible()
  await expect(page.getByText('Sân chưa được đặt.')).toBeVisible()
  const count = (term: string) => page.locator('.headcount__item').filter({ hasText: term }).getByRole('definition')
  await expect(count('Còn trống')).toHaveText('2') // r = a - q
  await expect(count('Tổng dự kiến')).toHaveText('6') // N = h + a
  const image = page.getByRole('img', { name: 'Ảnh 1 của kèo Friday doubles' })
  await expect(image).toBeVisible()
  await expect(image).toHaveJSProperty('naturalWidth', 48) // decoded from Supabase Storage

  // The success message is shown once: a reload shows the post without it.
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Friday doubles', level: 1 })).toBeVisible()
  await expect(page.getByText(/Đã đăng kèo/)).toHaveCount(0)

  // G-02 now shows both slots held for a match (FR-09), without saying by whom (BR-16).
  await page.goto(`/courts/${interval.courtId}?date=${interval.date}`)
  const grid = page.getByRole('group', { name: new RegExp(`Khung giờ của ${interval.courtName}`) })
  await expect(grid.getByRole('button', { name: new RegExp(`^${hhmm(interval.start)}–.*Giữ cho kèo`) })).toBeVisible()

  // M-05 lists it with a link to manage it.
  await page.goto('/my-matches')
  const card = page.getByRole('listitem').filter({ hasText: 'Friday doubles' })
  await expect(card).toContainText('Còn 2/2 chỗ · tổng 6 người')
  await card.getByRole('link', { name: 'Quản lý kèo Friday doubles' }).click()
  await expect(page).toHaveURL(/\/my-matches\/\d+$/)
})

test('invalid fields and files are reported before anything is sent (AC-27, NFR-03)', async ({ page, request }) => {
  // TC-27 (title, description), TC-29 (GIF, over 5 MB), TC-30 (skill range), TC-37 (a = 0)
  const email = await registerPlayer(request)
  const interval = await freeInterval(request)
  await logIn(page, email)
  await openNewMatch(page, interval)

  const writes: string[] = []
  page.on('request', (r) => {
    if (r.method() !== 'GET' && r.url().includes('/posts')) writes.push(r.url())
  })

  // AC-27 d, e, g: every invalid field is reported at once; the first one gets the focus.
  await page.getByRole('button', { name: 'Đăng kèo và giữ sân' }).click()
  await expect(page.getByText('Vui lòng nhập tiêu đề (1–100 ký tự).')).toBeVisible()
  await expect(page.getByText('Vui lòng chọn trình độ thấp nhất.')).toBeVisible()
  await expect(page.getByText('Vui lòng chọn trình độ cao nhất.')).toBeVisible()
  await expect(page.getByLabel('Tiêu đề')).toBeFocused()
  await fillMatch(page, { ...FRIDAY_DOUBLES, title: 't'.repeat(101), low: '5', high: '3', places: '0' })
  await page.getByRole('button', { name: 'Đăng kèo và giữ sân' }).click()
  await expect(page.getByText('Tiêu đề tối đa 100 ký tự.')).toBeVisible()
  await expect(page.getByText('Trình độ thấp nhất không được cao hơn trình độ cao nhất.')).toBeVisible()
  await expect(page.getByText('Số người cần tuyển thêm là số nguyên từ 1 trở lên.')).toBeVisible()
  // N = h + a at most 32,767 (a linked booking stores h + q), reported on a as the API does.
  await page.getByLabel('Nhóm của bạn').fill('32767')
  await page.getByLabel('Cần tuyển thêm').fill('1')
  await page.getByRole('button', { name: 'Đăng kèo và giữ sân' }).click()
  await expect(page.getByText('Nhóm của bạn và số người cần tuyển thêm cộng lại tối đa 32.767 người.')).toBeVisible()
  await page.getByLabel('Nhóm của bạn').fill('32766')
  await page.getByRole('button', { name: 'Đăng kèo và giữ sân' }).click()
  await expect(page.getByText('Nhóm của bạn và số người cần tuyển thêm cộng lại tối đa 32.767 người.')).toHaveCount(0)

  // NFR-03: a GIF and a file over 5,242,880 bytes are refused; a fourth image is never added.
  const files = page.locator('input[type="file"]')
  await files.setInputFiles({ name: 'anim.gif', mimeType: 'image/gif', buffer: Buffer.from('GIF89a') })
  await expect(page.getByText('Chỉ nhận ảnh JPG hoặc PNG.')).toBeVisible()
  const big = pngImage('big.png', [1, 2, 3])
  await files.setInputFiles({ ...big, buffer: Buffer.concat([big.buffer, Buffer.alloc(5_242_881 - big.buffer.length)]) })
  await expect(page.getByText('Mỗi ảnh tối đa 5 MB.')).toBeVisible()
  await files.setInputFiles(['a', 'b', 'c', 'd'].map((n) => pngImage(`${n}.png`, [10, 20, 30])))
  await expect(page.getByText('Mỗi kèo có tối đa 3 ảnh.')).toBeVisible()
  await expect(page.getByText('3/3 ảnh')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Thêm ảnh' })).toBeDisabled()
  await page.getByRole('button', { name: 'Bỏ ảnh mới 3' }).click()
  await expect(page.getByText('2/3 ảnh')).toBeVisible()
  // "Thêm ảnh" opens the browser's file chooser (the file input itself is not a tab stop).
  const chooser = page.waitForEvent('filechooser')
  await page.getByRole('button', { name: 'Thêm ảnh' }).click()
  expect((await chooser).isMultiple()).toBe(true)

  // TC-27: a line break is one character, as the server counts it; 501 characters are refused.
  await page.getByLabel('Mô tả (không bắt buộc)').fill(`${'x'.repeat(499)}\ny`)
  await expect(page.getByText('501/500 ký tự')).toBeVisible()
  await page.getByRole('button', { name: 'Đăng kèo và giữ sân' }).click()
  await expect(page.getByText('Mô tả tối đa 500 ký tự.')).toBeVisible()

  // "Hủy" goes back to G-02 with the same slots still selected.
  await page.getByRole('link', { name: 'Hủy' }).click()
  await expect(page).toHaveURL(new RegExp(`/courts/${interval.courtId}\\?date=${interval.date}&from=.+&to=.+`))
  await expect(page.getByRole('link', { name: 'Tạo kèo' })).toBeVisible()

  expect(writes).toEqual([]) // nothing reached the server
})

test('the server checks the image bytes; a refused post keeps the form (NFR-03, 415)', async ({ page, request }) => {
  const email = await registerPlayer(request)
  await logIn(page, email)
  await openNewMatch(page, await freeInterval(request))

  // TC-28: 500 characters with a line break (sent as CR LF, counted once by the server): accepted.
  const description = `${'x'.repeat(498)}\ny`
  await fillMatch(page, { ...FRIDAY_DOUBLES, description })
  await expect(page.getByText('500/500 ký tự')).toBeVisible()
  // A GIF renamed to .png passes the browser's check (type from the name), not the server's.
  await page
    .locator('input[type="file"]')
    .setInputFiles({ name: 'renamed.png', mimeType: 'image/png', buffer: Buffer.from('GIF89a-not-a-png') })
  await expect(page.getByText('1/3 ảnh')).toBeVisible()
  await page.getByRole('button', { name: 'Đăng kèo và giữ sân' }).click()
  await expect(page.getByRole('alert').filter({ hasText: 'Chỉ nhận ảnh JPG hoặc PNG.' }).first()).toBeVisible()
  await expect(page).toHaveURL(/\/matches\/new\?/)
  await expect(page.getByLabel('Tiêu đề')).toHaveValue(FRIDAY_DOUBLES.title) // nothing typed is lost

  await page.getByRole('button', { name: 'Bỏ ảnh mới 1' }).click()
  await page.getByRole('button', { name: 'Đăng kèo và giữ sân' }).click()
  await expect(page).toHaveURL(/\/my-matches\/\d+$/)
  await expect(page.getByRole('heading', { name: 'Mô tả' })).toBeVisible()
  // Stored with LF (toHaveText would ignore the difference between CR LF and LF).
  await expect(page.locator('.match-details__description')).toHaveJSProperty('textContent', description)

  // Only that one post exists: the refused attempt left no post and no hold.
  await page.goto('/my-matches')
  await expect(page.getByText('1 kèo')).toBeVisible()
  // M-05: a player with no requests sees the empty state in the requested tab.
  await page.getByRole('link', { name: 'Yêu cầu đã gửi' }).click()
  await expect(page).toHaveURL(/\/my-matches\?tab=requests$/)
  await expect(page.getByText('Bạn chưa gửi yêu cầu tham gia nào.')).toBeVisible()
  await page.getByRole('link', { name: 'Kèo tôi làm chủ' }).click()
  await expect(page.getByText('1 kèo')).toBeVisible()
})

test('an interval that cannot be held is explained, with a way to choose again (UC-08 E2)', async ({
  page,
  request,
}) => {
  const email = await registerPlayer(request)
  await logIn(page, email)

  // A past interval: the server refuses it (UC-14), so no form is offered.
  const yesterday = venueDate(-1)
  const params = new URLSearchParams({
    court_id: '1',
    start: `${yesterday}T19:00:00+07:00`,
    end: `${yesterday}T20:00:00+07:00`,
  })
  await page.goto(`/matches/new?${params.toString()}`)
  await expect(page.getByRole('alert').filter({ hasText: 'Không thể giữ khung giờ này' })).toContainText(
    'Khung giờ này đã qua.',
  )
  await expect(page.getByRole('button', { name: 'Đăng kèo và giữ sân' })).toHaveCount(0)
  await page.getByRole('link', { name: 'Chọn khung giờ khác' }).click()
  await expect(page).toHaveURL(new RegExp(`/courts/1\\?date=${yesterday}$`))

  // A link without an interval asks the player to choose one first.
  await page.goto('/matches/new')
  await expect(page.getByText('Chưa có khung giờ nào được chọn.', { exact: false })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Chọn sân và khung giờ' })).toHaveAttribute('href', '/')
})

test('when another player takes the interval first, nothing is created (AC-28)', async ({ browser, request }) => {
  test.slow() // two browser contexts, two log-ins: the slowest test when many run in parallel
  const interval = await freeInterval(request)
  const [first, second] = await Promise.all([registerPlayer(request), registerPlayer(request, 'Minh Khoa')])
  const firstContext = await browser.newContext()
  const secondContext = await browser.newContext()
  const firstPage = await firstContext.newPage()
  const secondPage = await secondContext.newPage()
  try {
    await logIn(firstPage, first)
    await logIn(secondPage, second)
    await openNewMatch(firstPage, interval)
    await fillMatch(firstPage, FRIDAY_DOUBLES)

    // The other player publishes on the same interval while the first form is still open.
    await createMatch(secondPage, interval, { ...FRIDAY_DOUBLES, title: 'Taken first' })

    await firstPage.getByRole('button', { name: 'Đăng kèo và giữ sân' }).click()
    const blocked = firstPage.getByRole('alert').filter({ hasText: 'Không thể giữ khung giờ này' })
    await expect(blocked).toContainText('Khung giờ này vừa được người khác giữ hoặc đặt.')
    await expect(firstPage).toHaveURL(/\/matches\/new\?/)
    await firstPage.goto('/my-matches')
    await expect(firstPage.getByText('Bạn chưa tạo kèo nào.')).toBeVisible() // no post, no hold
    await firstPage.getByRole('link', { name: 'Chọn sân để tạo kèo' }).click()
    await expect(firstPage).toHaveURL(/\/$/)
  } finally {
    await firstContext.close()
    await secondContext.close()
  }
})

test('a host with two valid holds cannot hold a third court (AC-30, BR-09)', async ({ page, request }) => {
  // TC-55
  const email = await registerPlayer(request)
  await logIn(page, email)
  await createMatch(page, await freeInterval(request), { ...FRIDAY_DOUBLES, title: 'First match' })
  await createMatch(page, await freeInterval(request), { ...FRIDAY_DOUBLES, title: 'Second match' })

  await openNewMatch(page, await freeInterval(request))
  await expect(page.getByRole('alert').filter({ hasText: 'Bạn đang giữ tạm 2/2 sân' })).toBeVisible()
  await fillMatch(page, FRIDAY_DOUBLES)
  await expect(page.getByRole('button', { name: 'Đăng kèo và giữ sân' })).toBeDisabled()
  await page.getByRole('link', { name: 'Xem kèo của tôi' }).click()
  await expect(page.getByRole('listitem').filter({ hasText: /First match|Second match/ })).toHaveCount(2)
})

test.describe('at 360 px (NFR-12)', () => {
  test.use({ viewport: { width: 360, height: 800 } })

  test('creating and managing a match needs no horizontal scrolling', async ({ page, request }) => {
    const email = await registerPlayer(request)
    await logIn(page, email)
    const interval = await freeInterval(request)
    await openNewMatch(page, interval)
    expect(await horizontalOverflow(page)).toBeLessThanOrEqual(0)
    await fillMatch(page, FRIDAY_DOUBLES)
    await page.locator('input[type="file"]').setInputFiles([pngImage('court.png', [15, 118, 110])])
    await page.getByRole('button', { name: 'Đăng kèo và giữ sân' }).click()
    await expect(page.getByRole('heading', { name: 'Friday doubles', level: 1 })).toBeVisible()
    expect(await horizontalOverflow(page)).toBeLessThanOrEqual(0)
    await page.getByRole('button', { name: 'Sửa kèo' }).click()
    await expect(page.getByRole('dialog', { name: 'Sửa kèo' })).toBeVisible()
    expect(await horizontalOverflow(page)).toBeLessThanOrEqual(0)
    await page.keyboard.press('Escape')
    await page.goto('/my-matches')
    await expect(page.getByRole('heading', { name: 'Friday doubles', level: 2 })).toBeVisible()
    expect(await horizontalOverflow(page)).toBeLessThanOrEqual(0)
  })
})
