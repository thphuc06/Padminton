import { expect, test } from '@playwright/test'

import { addDays, venueToday } from '../src/lib/format.ts'

const API_BASE_URL = process.env.API_BASE_URL ?? 'http://localhost:8000'

test('UC-12, UC-17 and UC-06: enter, review and cancel an external booking', async ({ page, request }, info) => {
  const password = process.env.TEST_ADMIN_PASSWORD ?? ''
  test.skip(!password, 'Seed the admin account and set TEST_ADMIN_PASSWORD')
  test.setTimeout(60_000)
  if (info.project.name === 'webkit') await page.setViewportSize({ width: 360, height: 800 })

  await page.goto('/login')
  await page.getByLabel('Email').fill('admin1@padminton.vn')
  await page.getByLabel('Mật khẩu').fill(password)
  await page.getByRole('button', { name: 'Đăng nhập' }).click()
  await expect(page.getByRole('heading', { name: 'Quản lý sân' })).toBeVisible()
  await expect(page.getByRole('table', { name: 'Danh sách sân' })).toBeVisible()
  await page.getByRole('link', { name: 'Giờ mở cửa' }).click()
  await expect(page.getByLabel('Mở cửa', { exact: true })).toHaveValue('05:00')
  await page.getByRole('link', { name: 'Bảng giá' }).click()
  await expect(page.getByRole('table', { name: 'Bảng giá sân' })).toBeVisible()

  const day = addDays(venueToday(), 1400 + info.parallelIndex * 100 + Math.floor(Math.random() * 90))
  await page.goto('/admin/schedule?date=' + day)
  const add = page.getByRole('button', { name: 'Thêm lịch đặt', exact: true })
  const modal = page.getByRole('dialog', { name: 'Thêm lịch đặt cho khách' })
  await expect(page.getByText('Không có lịch đặt hoặc lượt giữ sân cho ngày và sân đã chọn.')).toBeVisible()

  async function continueWithInterval() {
    await add.click()
    await modal.getByLabel('Giờ bắt đầu').selectOption({ label: '18:00' })
    await modal.getByLabel('Giờ kết thúc').selectOption({ label: '19:00' })
    await modal.getByRole('button', { name: 'Tiếp tục' }).click()
    await expect(modal.getByLabel('Tên khách')).toBeFocused()
    await expect(modal.getByText(/Tổng tiền 150.000 đ/)).toBeVisible()
  }

  async function publicStatus() {
    const response = await request.get(API_BASE_URL + '/schedule', { params: { date: day } })
    expect(response.ok()).toBe(true)
    const data = await response.json()
    return data.courts.find((item: { court: { name: string } }) => item.court.name === 'Court 1')
      .slots.find((slot: { start: string }) => slot.start.includes('T18:00')).status
  }

  await continueWithInterval()
  expect(await publicStatus()).toBe('held')
  await page.keyboard.press('Escape')
  await expect(modal).toBeHidden()
  expect(await publicStatus()).toBe('available')

  await continueWithInterval()
  await modal.getByLabel('Tên khách').fill('Khách thử F05')
  await modal.getByLabel('Liên hệ (không bắt buộc)').fill('0912345678')
  await modal.getByLabel('Nguồn').selectOption('counter')
  await modal.getByRole('button', { name: 'Xác nhận đặt sân' }).click()
  const details = page.getByRole('dialog', { name: 'Court 1 · 18:00–19:00' })
  await expect(details.getByText('0912345678', { exact: true })).toBeVisible()
  await expect(details.getByText('Tại quầy', { exact: true })).toBeVisible()
  expect(await publicStatus()).toBe('booked')
  await details.getByRole('button', { name: 'Hủy lịch đặt', exact: true }).click()
  await page.getByRole('dialog', { name: 'Hủy lịch đặt này?' })
    .getByRole('button', { name: 'Hủy lịch đặt', exact: true }).click()
  await expect(page.getByText(/Đã hủy lịch đặt #B-/)).toBeVisible()

  await page.getByRole('button', { name: /^#B-\d+ · Khách thử F05$/ }).click()
  await expect(details.getByText('Đã hủy', { exact: true })).toBeVisible()
  await expect(details.getByText('Người hủy', { exact: true })).toBeVisible()
  expect(await publicStatus()).toBe('available')
})
