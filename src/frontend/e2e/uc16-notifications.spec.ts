import { test } from '@playwright/test'

import {
  createMatch, expect, freeInterval, FRIDAY_DOUBLES, horizontalOverflow, logIn, registerPlayer,
} from './f06-support.ts'

test('UC-16 AC-49: open a private approval notification and follow it to the match', async ({
  page: host, browser, request,
}) => {
  test.setTimeout(90_000)
  const hostEmail = await registerPlayer(request)
  const playerEmail = await registerPlayer(request, 'Minh Khoa')
  await logIn(host, hostEmail)
  const postId = await createMatch(host, await freeInterval(request), {
    ...FRIDAY_DOUBLES,
    title: 'F10 Doubles',
  })
  const detail = '/matches/' + postId

  const context = await browser.newContext({ viewport: { width: 360, height: 760 } })
  try {
    const player = await context.newPage()
    await logIn(player, playerEmail, detail)
    await player.getByRole('button', { name: 'Gửi yêu cầu' }).click()
    await expect(player).toHaveURL(/\/my-matches\?tab=requests$/)

    await host.reload()
    const reviews = host.getByRole('table', { name: 'Yêu cầu vào kèo' })
    await reviews.getByRole('button', { name: 'Duyệt Minh Khoa' }).click()
    await expect(reviews).toContainText('Đã duyệt')
    await host.goto('/notifications')
    await expect(host.getByText('Bạn chưa có thông báo nào.')).toBeVisible()

    // The header bell counts the unread notification (FR-52).
    await player.reload()
    await expect(player.getByRole('link', { name: 'Thông báo: 1 chưa đọc' })).toBeVisible()
    await player.getByRole('button', { name: 'Minh Khoa' }).click()
    await player.getByRole('link', { name: 'Thông báo', exact: true }).click()
    const notice = player.getByRole('button', { name: /Đã duyệt yêu cầu tham gia/ })
    await expect(notice).toContainText('Chưa đọc')
    expect(await horizontalOverflow(player)).toBe(0)
    await notice.click()
    const dialog = player.getByRole('dialog', { name: 'Đã duyệt yêu cầu tham gia' })
    await expect(dialog).toContainText('F10 Doubles')
    await expect(player.getByRole('link', { name: 'Thông báo: không có thông báo mới' })).toBeAttached()
    await dialog.getByRole('link', { name: 'Xem kèo', exact: true }).click()
    await expect(player).toHaveURL(detail)

    await player.goto('/notifications')
    await expect(notice).toContainText('Đã đọc')
  } finally {
    await context.close()
  }
})
