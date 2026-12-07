import { test } from '@playwright/test'

import {
  createMatch,
  expect,
  freeInterval,
  FRIDAY_DOUBLES,
  hhmm,
  horizontalOverflow,
  logIn,
  registerPlayer,
} from './f06-support.ts'

// F09 in the browser: UC-15 Confirm court booking from a recruitment post (FR-47-FR-49; AC-45a,
// AC-45d; PA4 TC-86 and TC-63 run 3). The other DT-3 rules (another player, a partial interval,
// an expired hold, a changed price, a suspended court, a repeated submission) need direct API calls,
// the test clock or an administrator, and are covered by tests/integration/test_hold_conversion_api.py.

test.describe.configure({ timeout: 120_000 })

test('the host confirms the held court with p = h + q; the post becomes Court Secured (TC-86)', async ({
  page: host,
  browser,
  request,
}) => {
  const hostEmail = await registerPlayer(request)
  const playerEmail = await registerPlayer(request, 'Minh Khoa')
  const interval = await freeInterval(request)
  await logIn(host, hostEmail)
  const postId = await createMatch(host, interval, { ...FRIDAY_DOUBLES, title: 'F09 Doubles' }) // h = 4

  // q = 1: a group of one is approved (F08), so p is prefilled as h + q = 5.
  const context = await browser.newContext()
  const player = await context.newPage()
  await logIn(player, playerEmail, '/matches/' + postId)
  await player.getByLabel('Số người trong nhóm, tính cả bạn').fill('1')
  await player.getByRole('button', { name: 'Gửi yêu cầu' }).click()
  await expect(player).toHaveURL(/tab=requests$/)
  await host.reload()
  await host.getByRole('button', { name: 'Duyệt Minh Khoa' }).click()
  await expect(host.getByText('Đã duyệt nhóm của Minh Khoa.')).toBeVisible()
  // Wait until the post has reloaded with q = 1: the "Sân" card is then drawn again for the new
  // h + q, so a click before that would open the modal of the card that is being replaced.
  await expect(host.locator('.headcount__item').filter({ hasText: 'Đã duyệt' }).locator('dd')).toHaveText('1')

  // M-04 "Sân" card: time left by server time, the quote and the action (PA3 Figure 6.2i).
  const card = host.getByRole('region', { name: 'Sân' })
  await expect(card.getByText(/^Còn \d+ giờ \d+ phút$/)).toBeVisible()
  await expect(card).toContainText(`2 khung giờ · ${hhmm(interval.start)}–${hhmm(interval.end)}`)
  const total = new Intl.NumberFormat('vi-VN').format(interval.price) + ' đ'
  await expect(card).toContainText(total)

  const writes: string[] = []
  host.on('request', (r) => {
    if (r.method() === 'POST' && r.url().endsWith(`/posts/${postId}/booking`)) writes.push(r.url())
  })

  // TC-86 steps 1-2: the modal opens for the exact hold with p prefilled and the quote.
  await card.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  const modal = host.getByRole('dialog', { name: 'Xác nhận đặt sân?' })
  await expect(modal).toContainText(interval.courtName)
  await expect(modal).toContainText(`${hhmm(interval.start)}–${hhmm(interval.end)}`)
  await expect(modal).toContainText(total)
  const headcount = modal.getByLabel('Số người chơi')
  await expect(headcount).toHaveValue('5')
  await expect(headcount).toBeFocused()

  // TC-63 run 3, AC-45d: p < h + q is refused and nothing is sent.
  await headcount.fill('4')
  await modal.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  await expect(modal.getByText('Số người chơi phải ít nhất bằng nhóm của bạn cộng số người đã được duyệt.')).toBeVisible()
  expect(writes).toEqual([])

  // UC-15 A1: the host can leave without booking; the hold is unchanged.
  await modal.getByRole('button', { name: 'Quay lại' }).click()
  await expect(modal).toBeHidden()
  await card.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  await host.keyboard.press('Escape')
  await expect(modal).toBeHidden()
  expect(writes).toEqual([])

  // TC-86 step 3: accept the price and confirm.
  await card.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  await modal.getByLabel('Số người chơi').fill('5')
  await modal.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  await expect(modal).toBeHidden()
  await expect(host.getByText(/Đã đặt sân cho kèo: #B-\d+/)).toBeVisible()
  await expect(host.locator('.status-badge').filter({ hasText: 'Đã đặt sân' }).first()).toBeVisible()
  await expect(card).toContainText('Lịch đặt sân của kèo nằm trong Lịch đặt của tôi.')
  await expect(card.getByRole('button', { name: 'Xác nhận đặt sân' })).toHaveCount(0)
  expect(writes).toHaveLength(1)

  // TC-86 step 4: the public post and the schedule show the booked court; P-04 lists it.
  await player.goto('/matches/' + postId)
  await expect(player.locator('.status-badge').filter({ hasText: 'Đã đặt sân' }).first()).toBeVisible()
  await player.goto(`/courts/${interval.courtId}?date=${interval.date}`)
  const grid = player.getByRole('group', { name: new RegExp(`Khung giờ của ${interval.courtName}`) })
  await expect(grid.getByRole('button', { name: new RegExp(`^${hhmm(interval.start)}–.*Đã đặt`) })).toBeVisible()
  await host.getByRole('link', { name: 'Xem trong Lịch đặt của tôi' }).first().click()
  await expect(host).toHaveURL(/\/my-bookings$/)
  const row = host.getByRole('row').filter({ hasText: `${hhmm(interval.start)}–${hhmm(interval.end)}` })
  await expect(row).toContainText('Từ kèo')
  await expect(row).toContainText('5')
  await context.close()
})

test.describe('at 360 px (NFR-12)', () => {
  test.use({ viewport: { width: 360, height: 800 } })

  test('the court card and the Confirm court modal need no horizontal scrolling', async ({ page, request }) => {
    await logIn(page, await registerPlayer(request))
    await createMatch(page, await freeInterval(request))
    const card = page.getByRole('region', { name: 'Sân' })
    await expect(card.getByRole('button', { name: 'Xác nhận đặt sân' })).toBeVisible()
    expect(await horizontalOverflow(page)).toBe(0)
    await card.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
    await expect(page.getByRole('dialog', { name: 'Xác nhận đặt sân?' })).toBeVisible()
    expect(await horizontalOverflow(page)).toBe(0)
  })
})
