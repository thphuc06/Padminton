import { test, type APIRequestContext } from '@playwright/test'

import {
  API_BASE_URL,
  createMatch,
  expect,
  freeInterval,
  FRIDAY_DOUBLES,
  hhmm,
  horizontalOverflow,
  logIn,
  registerPlayer,
  venueDate,
  type Interval,
} from './f06-support.ts'

// F07 in the browser: UC-09 Browse recruiting sessions (FR-36–FR-38; AC-35, AC-36; NFR-05,
// NFR-12, NFR-15, NFR-16). The exact orders and boundaries of AC-35 need a board with known posts
// only, so they are covered by src/backend/tests/integration/test_board_api.py. Here the board is
// shared with the other tests: each test finds its own posts by a unique title.

test.describe.configure({ timeout: 120_000 })

const unique = (name: string) => `${name} ${Date.now()}-${Math.floor(Math.random() * 1e6)}`

/** Another free two-slot interval on the same day, starting at another time. */
async function sameDayInterval(request: APIRequestContext, first: Interval): Promise<Interval> {
  const response = await request.get(`${API_BASE_URL}/schedule`, { params: { date: first.date } })
  expect(response.ok()).toBe(true)
  const { courts } = (await response.json()) as {
    courts: { court: { id: number; name: string; status: string }; slots: { start: string; end: string; status: string; price: number }[] }[]
  }
  for (const { court, slots } of courts.filter((c) => c.court.status === 'active' && c.court.id !== first.courtId)) {
    for (let s = 0; s + 1 < slots.length; s += 1) {
      const [a, b] = [slots[s], slots[s + 1]]
      if (a.status === 'available' && b.status === 'available' && Date.parse(a.start) !== Date.parse(first.start)) {
        return { courtId: court.id, courtName: court.name, date: first.date, start: a.start, end: b.end, price: a.price + b.price }
      }
    }
  }
  throw new Error(`No second interval on ${first.date}`)
}

test('a guest filters, sorts and opens a post of the board (UC-09, FR-37, FR-38)', async ({ page, request, browser }) => {
  const email = await registerPlayer(request)
  const first = await freeInterval(request)
  const second = await sameDayInterval(request, first)
  const [early, late] = Date.parse(first.start) < Date.parse(second.start) ? [first, second] : [second, first]
  // The earlier session takes the higher levels, so the two sort criteria give opposite orders.
  const high = unique('Board high')
  const low = unique('Board low')
  await logIn(page, email)
  await createMatch(page, early, { ...FRIDAY_DOUBLES, title: high, low: '4', high: '5' })
  await createMatch(page, late, { ...FRIDAY_DOUBLES, title: low, low: '1', high: '2' })

  const guestContext = await browser.newContext()
  const guest = await guestContext.newPage()
  await guest.goto('/matches')
  await expect(guest.getByRole('heading', { name: 'Kèo đang tuyển', level: 1 })).toBeVisible()
  await guest.getByLabel('Ngày', { exact: true }).fill(first.date)
  await expect(guest).toHaveURL(new RegExp(`date=${first.date}`))

  const card = (title: string) =>
    guest.getByRole('listitem').filter({ has: guest.getByRole('heading', { name: title, exact: true }) })
  const mine = async () => {
    const titles = await guest.getByRole('heading', { level: 2 }).allTextContents()
    return titles.filter((title) => title === high || title === low)
  }

  // FR-36, FR-32: what a card tells a guest; levels are labeled self-reported (NFR-16).
  await expect(card(high)).toContainText('Chủ kèo: Lan Anh')
  await expect(card(high)).toContainText(`${hhmm(early.start)}–${hhmm(early.end)}`)
  await expect(card(high)).toContainText(early.courtName)
  await expect(card(high)).toContainText('(tự khai)')
  await expect(card(high)).toContainText('Giữ sân tạm đến')
  await expect(card(high)).toContainText('còn 2 chỗ')

  // FR-37: the time filters use the session's start time. Up to the earlier start keeps only it.
  await guest.getByLabel('Giờ bắt đầu đến', { exact: true }).selectOption(hhmm(early.start))
  await expect(guest).toHaveURL(new RegExp(`start_to=${encodeURIComponent(hhmm(early.start))}`))
  await expect(card(high)).toBeVisible()
  await expect(card(low)).toHaveCount(0)
  await guest.getByLabel('Giờ bắt đầu từ', { exact: true }).selectOption(hhmm(late.start))
  await expect(card(high)).toHaveCount(0) // from the later start: the end was before it, so it is cleared
  await expect(card(low)).toBeVisible()
  await guest.getByLabel('Giờ bắt đầu từ', { exact: true }).selectOption('')
  await expect(guest).not.toHaveURL(/start_/)

  await expect.poll(mine).toEqual([high, low]) // start time, earliest first (default)
  await guest.getByLabel('Sắp xếp', { exact: true }).selectOption('skill-asc')
  await expect(guest).toHaveURL(/sort=skill/)
  await expect.poll(mine).toEqual([low, high])
  await guest.getByLabel('Sắp xếp', { exact: true }).selectOption('skill-desc')
  await expect.poll(mine).toEqual([high, low])

  await guest.getByLabel('Trình độ', { exact: true }).selectOption('1')
  await expect(guest).toHaveURL(/skill=1/)
  await expect(card(low)).toBeVisible()
  await expect(card(high)).toHaveCount(0)

  // The filters live in the address, so a reload keeps them.
  await guest.reload()
  await expect(guest.getByLabel('Ngày', { exact: true })).toHaveValue(first.date)
  await expect(guest.getByLabel('Trình độ', { exact: true })).toHaveValue('1')
  await expect(guest.getByLabel('Sắp xếp', { exact: true })).toHaveValue('skill-desc')

  // M-02 (UC-09 step 5): public fields only, and the way back keeps the filters.
  await card(low).getByRole('link', { name: /Xem kèo/ }).click()
  await expect(guest).toHaveURL(/\/matches\/\d+$/)
  await expect(guest.getByRole('heading', { name: low, level: 1 })).toBeVisible()
  await expect(guest.getByRole('heading', { name: 'Xin vào kèo' })).toBeVisible()
  const main = guest.getByRole('main')
  await expect(main).toContainText('Chủ kèo: Lan Anh')
  await expect(main).toContainText('Sân đang giữ – chưa đặt chính thức.')
  await expect(main).not.toContainText(email) // NFR-15: no contact data
  await expect(main).not.toContainText('0912 345 678')
  await guest.getByRole('navigation', { name: 'Đường dẫn' }).getByRole('link', { name: 'Kèo' }).click()
  await expect(guest).toHaveURL(new RegExp(`/matches\\?.*skill=1`))
  await guestContext.close()
})

test('a board with no matching post says so and clears the filters (UC-09 A1, AC-36)', async ({ page }) => {
  // TC-35: no session of yesterday can be recruiting.
  await page.goto(`/matches?date=${venueDate(-1)}&skill=3&sort=skill`)
  await expect(page.getByRole('heading', { name: 'Không có kèo phù hợp' })).toBeVisible()
  await expect(page.getByRole('link', { name: /Xem kèo / })).toHaveCount(0)
  await page.getByRole('button', { name: 'Xóa bộ lọc' }).click()
  await expect(page).toHaveURL(/\/matches\?sort=skill$/) // the filters go, the order stays
  await expect(page.getByLabel('Trình độ', { exact: true })).toHaveValue('')
  await expect(page.getByLabel('Ngày', { exact: true })).toHaveValue('')
})

test('a load failure is an error, not an empty board (UC-09 E2)', async ({ page }) => {
  await page.route(
    (url) => url.origin === new URL(API_BASE_URL).origin && url.pathname === '/posts',
    (route) => route.abort(),
  )
  await page.goto('/matches')
  await expect(page.getByRole('button', { name: 'Thử lại' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Không có kèo phù hợp' })).toHaveCount(0)
})

test.describe('at 360 px', () => {
  test.use({ viewport: { width: 360, height: 740 } })

  test('the board and a post fit without horizontal scrolling (NFR-12, TC-38)', async ({ page, request }) => {
    const email = await registerPlayer(request)
    const interval = await freeInterval(request)
    const title = unique('Board phone')
    await logIn(page, email)
    await createMatch(page, interval, { ...FRIDAY_DOUBLES, title })

    await page.goto(`/matches?date=${interval.date}`)
    await expect(page.getByRole('heading', { name: title })).toBeVisible()
    expect(await horizontalOverflow(page)).toBe(0)

    await page.getByRole('link', { name: `Xem kèo ${title}` }).click()
    // The host reads their own post: the page offers its management instead of joining.
    await expect(page.getByRole('link', { name: 'Quản lý kèo' })).toBeVisible()
    expect(await horizontalOverflow(page)).toBe(0)
  })
})
