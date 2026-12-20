import { randomUUID } from 'node:crypto'
import { expect, test } from '@playwright/test'

import { addDays, venueToday } from '../src/lib/format.ts'

test('UC-05: a player releases a soft lock, then confirms a two-slot booking', async ({ page }, info) => {
  test.setTimeout(60_000)
  await page.setViewportSize({ width: 360, height: 800 })
  const email = 'e2e-f03-' + Date.now() + '-' + Math.floor(Math.random() * 1e6) + '@test.invalid'
  const password = 'caulong1'
  await page.goto('/register')
  await page.getByLabel('Họ và tên').fill('Lan Anh')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Số điện thoại').fill('0912 345 678')
  await page.getByLabel('Mật khẩu').fill(password)
  await page.getByRole('combobox', { name: /Trình độ/ }).selectOption('3')
  await page.getByRole('button', { name: 'Tạo tài khoản' }).click()
  await expect(page).toHaveURL(/\/login/)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Mật khẩu').fill(password)
  await page.getByRole('button', { name: 'Đăng nhập' }).click()
  await expect(page.getByRole('link', { name: 'Lịch đặt của tôi' }).first()).toBeAttached()

  // Each project and retry writes its own future interval.
  const day = addDays(venueToday(), 400 + 100 * info.parallelIndex + Math.floor(Math.random() * 90))
  await page.goto('/?date=' + day)
  await page.getByRole('link', { name: 'Xem chi tiết Court 1' }).click()
  const first = page.getByRole('button', { name: /^16:00–/ })
  const second = page.getByRole('button', { name: /^17:00–/ })
  async function start() {
    await first.click()
    await second.click()
    await page.getByRole('link', { name: 'Đặt sân ngay' }).click()
    await expect(page.getByRole('timer')).toContainText('Giữ chỗ còn')
  }

  await start()
  const attemptUrl = page.url()
  await page.reload()
  await expect(page.getByRole('timer')).toContainText('Giữ chỗ còn')
  await expect(page).toHaveURL(attemptUrl)

  const competitor = await page.context().newPage()
  const conflictUrl = new URL(attemptUrl)
  conflictUrl.searchParams.set('operation', randomUUID())
  await competitor.goto(conflictUrl.toString())
  const conflict = competitor.getByRole('dialog', { name: 'Không đặt được sân' })
  await expect(conflict).toBeVisible()
  const refreshedSchedule = conflict.getByRole('link', { name: 'Xem lịch sân mới nhất' })
  await expect(refreshedSchedule).toBeFocused()
  await refreshedSchedule.click()
  await expect(competitor.getByRole('button', { name: /^16:00–/ })).toContainText('Đang được đặt')
  await competitor.close()

  await page.getByRole('button', { name: 'Quay lại' }).click()
  await expect(first).toContainText('Còn trống')

  await start()
  const headcount = page.getByLabel('Số người chơi')
  const confirm = page.getByRole('button', { name: 'Xác nhận đặt sân' })
  // BR-18: an integer of at least 1; the smallint limit is not shown as a range (#232).
  for (const value of ['1.5', '0']) {
    await headcount.fill(value)
    await expect(page.getByText('Nhập số nguyên từ 1 trở lên.')).toBeVisible()
    await expect(confirm).toBeDisabled()
  }
  await headcount.fill('32768')
  await expect(page.getByText('Số người chơi quá lớn.')).toBeVisible()
  await expect(confirm).toBeDisabled()
  await headcount.fill('4')
  await expect(page.getByText('Nhập số nguyên từ 1 trở lên.')).toHaveCount(0)
  await expect(page.getByRole('complementary', { name: 'Giá đặt sân' })).toContainText('270.000 đ')
  expect(await page.evaluate<number>('document.documentElement.scrollWidth')).toBeLessThanOrEqual(360)
  await page.route('**/booking-attempts/*/confirm', (route) => route.fulfill({
    status: 401,
    json: { error: { code: 'unauthorized', message: 'Expired session', fields: [] } },
  }), { times: 1 })
  const confirmUrl = page.url()
  await confirm.click()
  await expect(page).toHaveURL(/\/login\?next=/)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Mật khẩu').fill(password)
  await page.getByRole('button', { name: 'Đăng nhập' }).click()
  await expect(page).toHaveURL(confirmUrl)
  await headcount.fill('4')
  await confirm.click()
  await expect(page).toHaveURL(/\/my-bookings$/)
  await expect(page.getByText(/Đặt sân thành công: #B-\d+/)).toBeVisible()
  const booking = page.getByRole('row').filter({ hasText: '270.000 đ' })
  await expect(booking).toContainText('16:00–18:00')
  await expect(booking).toContainText('Đã xác nhận')
  await expect(booking.locator('[data-label="Số người"]')).toHaveText('4')
  await page.reload()
  await expect(page.getByText(/Đặt sân thành công: #B-/)).toHaveCount(0)
  await expect(booking).toContainText('Đã xác nhận')
  expect(await page.evaluate<number>('document.documentElement.scrollWidth')).toBeLessThanOrEqual(360)
})
