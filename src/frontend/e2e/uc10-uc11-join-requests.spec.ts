import { test } from '@playwright/test'

import {
  createMatch, expect, freeInterval, FRIDAY_DOUBLES, horizontalOverflow, logIn, registerPlayer,
} from './f06-support.ts'

test('UC-10 and UC-11: send a group request, approve it and show contact only to the pair', async ({
  page: host, browser, request,
}) => {
  test.setTimeout(90_000)
  const hostEmail = await registerPlayer(request)
  const playerEmail = await registerPlayer(request, 'Minh Khoa')
  const interval = await freeInterval(request)
  await logIn(host, hostEmail)
  const postId = await createMatch(host, interval, { ...FRIDAY_DOUBLES, title: 'F08 Doubles' })
  const detail = '/matches/' + postId
  await expect(host.getByText('Chưa có yêu cầu tham gia.')).toBeVisible()

  const context = await browser.newContext({ viewport: { width: 360, height: 760 } })
  try {
    const player = await context.newPage()
    await logIn(player, playerEmail, detail)
    await expect(player.getByLabel('Trình độ (không bắt buộc)', { exact: true })).toBeVisible()
    await player.getByLabel('Số người trong nhóm, tính cả bạn').fill('2')
    await player.getByLabel('Trình độ thấp nhất').selectOption('3')
    await player.getByLabel('Trình độ cao nhất').selectOption('4')
    await player.getByLabel('Lời nhắn cho chủ kèo').fill('Hai người, sẵn sàng đánh đôi.')
    expect(await horizontalOverflow(player)).toBe(0)
    await player.getByRole('button', { name: 'Gửi yêu cầu' }).click()
    await expect(player).toHaveURL(/\/my-matches\?tab=requests$/)
    const own = player.getByRole('table', { name: 'Danh sách yêu cầu đã gửi' })
    await expect(own).toContainText('Chờ duyệt')
    await expect(own).not.toContainText('0912 345 678')

    await host.reload()
    const reviews = host.getByRole('table', { name: 'Yêu cầu vào kèo' })
    await expect(reviews).toContainText('Hai người, sẵn sàng đánh đôi.')
    await expect(reviews).not.toContainText('0912 345 678')
    await host.setViewportSize({ width: 360, height: 760 })
    expect(await horizontalOverflow(host)).toBe(0)
    await reviews.getByRole('button', { name: 'Duyệt Minh Khoa' }).click()
    await expect(reviews).toContainText('Đã duyệt')
    await expect(reviews).toContainText('0912 345 678')

    await player.reload()
    await expect(own).toContainText('Đã duyệt')
    await expect(own).toContainText('0912 345 678')
    await own.getByRole('link', { name: 'Xem kèo F08 Doubles' }).click()
    await expect(player.getByRole('region', { name: 'Yêu cầu của bạn' })).toContainText('0912 345 678')
    const publicDetail = await request.get((process.env.API_BASE_URL ?? 'http://localhost:8000') + '/posts/' + postId)
    expect(publicDetail.ok()).toBe(true)
    expect(await publicDetail.text()).not.toContain('0912 345 678')
  } finally {
    await context.close()
  }
})

test('AC-38: a message above 200 characters is refused with a length error; 200 are accepted', async ({
  page: host, browser, request,
}) => {
  test.setTimeout(90_000)
  const hostEmail = await registerPlayer(request)
  const playerEmail = await registerPlayer(request, 'Minh Khoa')
  await logIn(host, hostEmail)
  const postId = await createMatch(host, await freeInterval(request), { ...FRIDAY_DOUBLES, title: 'F08 Message' })

  const context = await browser.newContext()
  try {
    const player = await context.newPage()
    await logIn(player, playerEmail, '/matches/' + postId)
    const sent: string[] = []
    player.on('request', (r) => {
      if (r.method() === 'POST' && r.url().endsWith(`/posts/${postId}/join-requests`)) sent.push(r.url())
    })
    const message = player.getByLabel('Lời nhắn cho chủ kèo')
    const field = player.locator('.field').filter({ has: message })
    await expect(field).toContainText('0/200 ký tự')

    // A line break counts as one character, as on the server.
    await message.fill('a\nb')
    await expect(field).toContainText('3/200 ký tự')

    // 201 characters: nothing is cut, the counter shows it and the request is not sent.
    await message.fill('x'.repeat(201))
    await expect(message).toHaveValue('x'.repeat(201))
    await expect(field).toContainText('201/200 ký tự')
    await player.getByRole('button', { name: 'Gửi yêu cầu' }).click()
    await expect(field).toContainText('Lời nhắn tối đa 200 ký tự.')
    await expect(message).toHaveAttribute('aria-invalid', 'true')
    expect(sent).toEqual([])

    // 200 characters, each a code point outside the BMP: counted as the server counts them.
    await message.fill('🏸'.repeat(200))
    await expect(field).toContainText('200/200 ký tự')
    await expect(field).not.toContainText('Lời nhắn tối đa 200 ký tự.')
    await player.getByRole('button', { name: 'Gửi yêu cầu' }).click()
    await expect(player).toHaveURL(/\/my-matches\?tab=requests$/)
    expect(sent).toHaveLength(1)
  } finally {
    await context.close()
  }
})
