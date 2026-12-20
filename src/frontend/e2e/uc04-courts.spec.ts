import { expect, test, type Page } from '@playwright/test'

// F02 in the browser: UC-04 View courts and availability (FR-07–FR-09), the G-03 sign-in modal
// and the hand-over of the chosen interval to P-03 (UC-02 A1). Labels of held and booked slots
// (AC-07, AC-08) need claims, which no merged API can create yet: they are covered by the
// backend tests (tests/integration/test_courts_api.py) against the same endpoint.
//
// The tests read a day far in the future, so no claim from another test is on it and every slot
// is Available whatever the server time is, and a past day, where every slot is past. They never
// move the shared test clock.

const CREDENTIAL = 'caulong1'

test.describe.configure({ timeout: 60_000 })

function venueDate(offsetDays: number): string {
  const today = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Ho_Chi_Minh',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date())
  const [year, month, day] = today.split('-').map(Number)
  return new Date(Date.UTC(year, month - 1, day + offsetDays)).toISOString().slice(0, 10)
}

const FUTURE = venueDate(45)
const YESTERDAY = venueDate(-1)

function slot(page: Page, start: string) {
  return page.getByRole('group', { name: /Khung giờ của Court 1/ }).getByRole('button', { name: new RegExp(`^${start}–`) })
}

async function openCourt1(page: Page, date = FUTURE) {
  await page.goto(`/?date=${date}`)
  await page.getByRole('link', { name: 'Xem chi tiết Court 1' }).click()
  await expect(page).toHaveURL(new RegExp(`/courts/\\d+\\?date=${date}$`))
  await expect(page.getByRole('heading', { name: 'Court 1', level: 1 })).toBeVisible()
}

test('date, session and availability filters align without clipping the date (G-01)', async ({ page }) => {
  await page.setViewportSize({ width: 960, height: 800 })
  await page.goto(`/?date=${FUTURE}`)
  const filters = page.getByRole('search', { name: 'Lọc sân' })
  const date = filters.getByLabel('Ngày', { exact: true })
  const session = filters.getByLabel('Buổi', { exact: true })
  const toggle = filters.getByText('Chỉ hiện sân còn trống', { exact: true })
  await expect(date).toBeVisible()
  const [dateBox, sessionBox, toggleBox] = await Promise.all([
    date.boundingBox(), session.boundingBox(), toggle.boundingBox(),
  ])
  if (!dateBox || !sessionBox || !toggleBox) throw new Error('Court filters were not visible')
  expect(dateBox.width).toBeGreaterThanOrEqual(176)
  expect(Math.abs(dateBox.y - sessionBox.y)).toBeLessThanOrEqual(1)
  expect(Math.abs(dateBox.y + dateBox.height / 2 - toggleBox.y - toggleBox.height / 2)).toBeLessThanOrEqual(1)

  await page.setViewportSize({ width: 720, height: 800 })
  const tabletDate = await date.boundingBox()
  const tabletToggle = await toggle.boundingBox()
  if (!tabletDate || !tabletToggle) throw new Error('Court filters were not visible on a tablet')
  expect(tabletDate.width).toBeGreaterThanOrEqual(176)
  expect(tabletToggle.y).toBeGreaterThan(tabletDate.y + tabletDate.height)
})

test('a guest sees the courts, the address, the opening hours and the prices (FR-07)', async ({ page }) => {
  await page.goto(`/?date=${FUTURE}`)
  await expect(page.getByRole('heading', { name: 'Đặt sân cầu lông', level: 1 })).toBeVisible()
  const venue = page.getByRole('list', { name: 'Thông tin cơ sở' })
  await expect(venue).toContainText('Mở cửa hằng ngày 05:00–22:00')
  await expect(venue).toContainText('123 Sample Street, Ward 1, Ho Chi Minh City')
  await expect(venue).not.toContainText('fictional address')
  const prices = venue.getByRole('term')
  await expect(prices).toHaveText([/^Giờ thường\s*05:00–17:00, 21:00–22:00$/, /^Cao điểm\s*17:00–21:00$/])
  await expect(venue.getByRole('definition')).toHaveText(['120.000 đ/giờ', '150.000 đ/giờ'])
  await expect(venue).toContainText('Thanh toán tại sân')

  // Base configuration (PA4 Table 2.5d): Courts 1-4, 17 free one-hour slots on a future day.
  const court1 = page.getByRole('listitem').filter({ has: page.getByRole('heading', { name: 'Court 1' }) })
  await expect(court1).toContainText('120.000–150.000 đ/giờ')
  await expect(court1).toContainText('Còn 17 khung giờ trống')
  for (const name of ['Court 2', 'Court 3', 'Court 4']) {
    await expect(page.getByRole('link', { name: `Xem chi tiết ${name}` })).toBeVisible()
  }

  // The evening (17:00-22:00) has 5 slots; the filter is kept in the URL.
  await page.getByLabel('Buổi').selectOption('evening')
  await expect(court1).toContainText('Còn 5 khung giờ trống')
  await expect(page).toHaveURL(/part=evening/)
})

// The natural width of a loaded image, or 0 while it is still loading.
function loaded(img: unknown): number {
  const image = img as { complete: boolean; naturalWidth: number }
  return image.complete ? image.naturalWidth : 0
}

test('each court shows its own photo on the list and on its details page (G-01, G-02)', async ({ page }) => {
  // Photos are matched by the number at the end of the court name ("Court 1" → 1).
  await page.goto(`/?date=${FUTURE}`)
  const court1 = page.getByRole('listitem').filter({ has: page.getByRole('heading', { name: 'Court 1' }) })
  const card = court1.locator('.court-card__visual--photo img')
  await expect(card).toHaveAttribute('src', '/court-photos/card/1.webp')
  await expect(card).toHaveAttribute('alt', '')
  await card.scrollIntoViewIfNeeded()
  await expect.poll(() => card.evaluate(loaded)).toBe(800)

  await openCourt1(page)
  const hero = page.locator('.court-hero img')
  await expect(hero).toHaveAttribute('src', '/court-photos/hero/1.webp')
  await expect.poll(() => hero.evaluate(loaded)).toBe(1500)
})

test('a guest chooses consecutive slots, logs in and continues to the booking (UC-04, G-03)', async ({ page }, info) => {
  // P-03 now acquires a real lock. Avoid sharing this date with read-only cases or other browsers.
  const day = venueDate(50 + info.parallelIndex)
  await openCourt1(page, day)

  // FR-07 on G-02: the same price list for every court, base and peak periods.
  await expect(page.getByRole('region', { name: 'Giá theo giờ' })).toContainText('05:00–17:00, 21:00–22:00')
  await expect(page.getByRole('region', { name: 'Giá theo giờ' })).toContainText('150.000 đ')

  // FR-09: one label and one price per slot, 05:00-22:00.
  await expect(page.getByRole('group', { name: /Khung giờ của Court 1/ }).getByRole('button')).toHaveCount(17)
  await expect(slot(page, '16:00')).toContainText('Còn trống')
  await expect(slot(page, '16:00')).toContainText('120.000 đ')
  await expect(slot(page, '17:00')).toContainText('150.000 đ')

  // Consecutive slots: extend, then shrink from the end; the total does not depend on headcount.
  await slot(page, '18:00').click()
  await slot(page, '19:00').click()
  await slot(page, '20:00').click()
  await expect(page.getByText(/Đã chọn 3 khung giờ/)).toBeVisible()
  await slot(page, '20:00').click()
  await expect(slot(page, '18:00')).toHaveAttribute('aria-pressed', 'true')
  await expect(slot(page, '19:00')).toHaveAttribute('aria-pressed', 'true')
  await expect(slot(page, '20:00')).toHaveAttribute('aria-pressed', 'false')
  await expect(page.getByText(/Đã chọn 2 khung giờ · Court 1 · .* · 18:00–20:00/)).toBeVisible()
  await expect(page.getByText(/Tổng 300\.000 đ/)).toBeVisible()

  // The choice is in the URL: a reload keeps it.
  await page.reload()
  await expect(slot(page, '19:00')).toHaveAttribute('aria-pressed', 'true')

  // G-03: a guest is asked to log in; focus starts on "Đăng nhập", Escape closes the dialog.
  await page.getByRole('button', { name: 'Đặt sân ngay' }).click()
  const dialog = page.getByRole('dialog', { name: /Đăng nhập để đặt Court 1, 18:00–20:00/ })
  await expect(dialog).toBeVisible()
  await expect(dialog.getByRole('link', { name: 'Đăng nhập' })).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(dialog).toBeHidden()

  // Register from the dialog, log in, and come back to the same slots (UC-01, UC-02 A1).
  await page.getByRole('button', { name: 'Tạo kèo' }).click()
  await page.getByRole('dialog').getByRole('link', { name: 'Tạo tài khoản' }).click()
  const email = `e2e-f02-${Date.now()}-${Math.floor(Math.random() * 1e6)}@test.invalid`
  await page.getByLabel('Họ và tên').fill('Lan Anh')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Số điện thoại').fill('0912 345 678')
  await page.getByLabel('Mật khẩu').fill(CREDENTIAL)
  await page.getByRole('combobox', { name: /Trình độ/ }).selectOption('3')
  await page.getByRole('button', { name: 'Tạo tài khoản' }).click()
  await expect(page).toHaveURL(/\/login\?next=/)
  await page.getByLabel('Mật khẩu').fill(CREDENTIAL)
  await page.getByRole('button', { name: 'Đăng nhập' }).click()

  await expect(page).toHaveURL(new RegExp(`/courts/\\d+\\?.*date=${day}`))
  await expect(slot(page, '18:00')).toHaveAttribute('aria-pressed', 'true')
  await page.getByRole('link', { name: 'Đặt sân ngay' }).click()
  await expect(page).toHaveURL(/\/bookings\/new\?court_id=\d+&start=.*T18%3A00%3A00%2B07%3A00&end=.*T20%3A00%3A00%2B07%3A00/)
  await expect(page.getByRole('heading', { name: 'Xác nhận đặt sân', level: 1 })).toBeVisible()
  await page.getByRole('button', { name: 'Quay lại' }).click()
  await expect(slot(page, '18:00')).toContainText('Còn trống')
})

test('the slot grid works with the keyboard only (NFR-05)', async ({ page }) => {
  await openCourt1(page)
  await slot(page, '05:00').focus()
  await page.keyboard.press('ArrowRight')
  await expect(slot(page, '06:00')).toBeFocused()
  await page.keyboard.press('Space')
  await page.keyboard.press('ArrowRight')
  await page.keyboard.press('Space')
  await expect(page.getByText(/Đã chọn 2 khung giờ · Court 1 · .* · 06:00–08:00/)).toBeVisible()
  await page.keyboard.press('End')
  await expect(slot(page, '21:00')).toBeFocused()
  await page.keyboard.press('Home')
  await expect(slot(page, '05:00')).toBeFocused()
})

test('rapid selections keep both consecutive slots (UC-04)', async ({ page }) => {
  await openCourt1(page)
  await expect(slot(page, '07:00')).toContainText('Còn trống')
  // Deliver both actions before the router has finished rendering the first URL change.
  await page.evaluate(`{
    const slots = document.querySelectorAll('.slot-grid .slot')
    slots[1].click()
    slots[2].click()
  }`)
  await expect(slot(page, '06:00')).toHaveAttribute('aria-pressed', 'true')
  await expect(slot(page, '07:00')).toHaveAttribute('aria-pressed', 'true')
})

test('a past day is shown as past and another day is suggested (FR-09, UC-04 A1)', async ({ page }) => {
  await openCourt1(page)
  const url = new URL(page.url())
  url.searchParams.set('date', YESTERDAY)
  await page.goto(url.pathname + url.search)

  const buttons = page.getByRole('group', { name: /Khung giờ của Court 1/ }).getByRole('button')
  await expect(buttons).toHaveCount(17)
  await expect(buttons.filter({ hasText: 'Đã qua' })).toHaveCount(17)
  await expect(page.getByText(/không còn khung giờ trống/)).toBeVisible()
  // A past slot cannot be chosen (it is aria-disabled, so the click is forced).
  await expect(slot(page, '18:00')).toHaveAttribute('aria-disabled', 'true')
  await slot(page, '18:00').click({ force: true })
  await expect(page.getByText(/Đã chọn/)).toHaveCount(0)
})

test('an unknown court shows a not-found page', async ({ page }) => {
  await page.goto('/courts/999999')
  await expect(page.getByRole('heading', { name: 'Không tìm thấy sân', level: 1 })).toBeVisible()
  // Only digits form an id: "0x1" is not court 1.
  await page.goto('/courts/0x1')
  await expect(page.getByRole('heading', { name: 'Không tìm thấy sân', level: 1 })).toBeVisible()
})

test.describe('at 360 px (NFR-12)', () => {
  test.use({ viewport: { width: 360, height: 780 } })

  test('the court list and the court details need no horizontal scrolling', async ({ page }) => {
    // A string expression: the e2e folder is type-checked without the DOM library.
    const overflow = () =>
      page.evaluate<number>('document.documentElement.scrollWidth - document.documentElement.clientWidth')
    await page.goto(`/?date=${FUTURE}`)
    await expect(page.getByRole('link', { name: 'Xem chi tiết Court 1' })).toBeVisible()
    expect(await overflow()).toBeLessThanOrEqual(0)

    await openCourt1(page)
    await slot(page, '18:00').click()
    await expect(page.getByRole('button', { name: 'Đặt sân ngay' })).toBeVisible()
    expect(await overflow()).toBeLessThanOrEqual(0)
  })
})
