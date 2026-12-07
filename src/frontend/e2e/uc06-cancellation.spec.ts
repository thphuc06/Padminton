import { expect, test } from '@playwright/test'

import { addDays, venueToday } from '../src/lib/format.ts'

test('UC-06: keep a booking, then cancel it and free the court', async ({ page }, info) => {
  test.setTimeout(60_000)
  await page.setViewportSize({ width: 360, height: 800 })
  const email = 'e2e-f04-' + Date.now() + '-' + Math.floor(Math.random() * 1e6) + '@test.invalid'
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
  await expect(page.getByRole('link', { name: 'Lịch đặt của tôi' })).toBeVisible()

  const day = addDays(venueToday(), 1000 + 100 * info.parallelIndex + Math.floor(Math.random() * 90))
  await page.goto('/?date=' + day)
  await page.getByRole('link', { name: 'Xem chi tiết Court 1' }).click()
  const slot = page.getByRole('button', { name: /^18:00–/ })
  await slot.click()
  await page.getByRole('link', { name: 'Đặt sân ngay' }).click()
  await page.getByLabel('Số người chơi').fill('4')
  await page.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  await expect(page).toHaveURL(/\/my-bookings$/)

  const openCancel = page.getByRole('button', { name: /^Hủy lịch đặt #B-/ })
  const modal = page.getByRole('dialog', { name: 'Hủy lịch đặt này?' })
  const keep = modal.getByRole('button', { name: 'Giữ lịch đặt' })
  await openCancel.click()
  await expect(keep).toBeFocused()
  await expect(modal.getByText(/có thể hủy đến 12:00/)).toBeVisible()
  await keep.click()
  await expect(modal).toBeHidden()
  await expect(page.getByRole('row').filter({ hasText: '18:00–19:00' })).toContainText('Đã xác nhận')

  await openCancel.click()
  await modal.getByRole('button', { name: 'Hủy lịch đặt', exact: true }).click()
  await expect(page.getByText(/Đã hủy lịch đặt #B-/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Đã qua & đã hủy' })).toHaveAttribute('aria-pressed', 'true')
  const canceled = page.getByRole('row').filter({ hasText: '18:00–19:00' })
  await expect(canceled).toContainText('Đã hủy')
  await canceled.getByRole('link', { name: 'Court 1' }).click()
  await expect(slot).toContainText('Còn trống')
})
