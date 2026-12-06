import { test } from '@playwright/test'

import {
  createMatch,
  CREDENTIAL,
  expect,
  freeInterval,
  FRIDAY_DOUBLES,
  logIn,
  pngImage,
  registerPlayer,
} from './f06-support.ts'

// F06 in the browser: UC-18 Edit recruitment post on M-04 (FR-35; AC-31, AC-32; NFR-11). The
// edits that need approved requests, a linked booking or an expired hold (a < q, AC-33, AC-34,
// BR-18, a Closed post) are covered by the backend tests against the same endpoint.

test.describe.configure({ timeout: 90_000 })

test('the host edits a match; the court, time and hold deadline never change (UC-18, AC-31)', async ({
  page,
  request,
}) => {
  // TC-88
  const email = await registerPlayer(request)
  await logIn(page, email)
  const interval = await freeInterval(request)
  await createMatch(page, interval, FRIDAY_DOUBLES, [pngImage('old.png', [200, 40, 40])])
  const deadline = await page.locator('.notice').filter({ hasText: 'Sân chưa được đặt.' }).locator('strong').nth(1).textContent()
  const oldImage = await page.getByRole('img', { name: 'Ảnh 1 của kèo Friday doubles' }).getAttribute('src')

  const writes: string[] = []
  page.on('request', (r) => {
    if (r.method() === 'PATCH') writes.push(r.url())
  })

  // A1: cancelling sends nothing and keeps the post as it was.
  await page.getByRole('button', { name: 'Sửa kèo' }).click()
  let dialog = page.getByRole('dialog', { name: 'Sửa kèo' })
  await expect(dialog.getByRole('button', { name: 'Lưu thay đổi' })).toBeDisabled() // nothing changed yet
  // Typing the same text again (with its line break) is not a change.
  await dialog.getByLabel('Mô tả (không bắt buộc)').fill(FRIDAY_DOUBLES.description ?? '')
  await expect(dialog.getByRole('button', { name: 'Lưu thay đổi' })).toBeDisabled()
  await dialog.getByLabel('Tiêu đề').fill('Not saved')
  await expect(dialog.getByRole('button', { name: 'Lưu thay đổi' })).toBeEnabled()

  // Selecting text and releasing the mouse on the backdrop keeps the form open.
  const box = await dialog.getByLabel('Tiêu đề').boundingBox()
  if (!box) throw new Error('no title field')
  await page.mouse.move(box.x + 20, box.y + box.height / 2)
  await page.mouse.down()
  await page.mouse.move(5, 5, { steps: 5 })
  await page.mouse.up()
  await expect(dialog).toBeVisible()
  await expect(dialog.getByLabel('Tiêu đề')).toHaveValue('Not saved')
  // A real click on the backdrop closes it, like "Hủy" and Escape.
  await page.mouse.click(5, 5)
  await expect(dialog).toBeHidden()
  await page.getByRole('button', { name: 'Sửa kèo' }).click()
  await dialog.getByRole('button', { name: 'Đóng' }).click()
  await expect(dialog).toBeHidden()
  await page.getByRole('button', { name: 'Sửa kèo' }).click()
  await dialog.getByLabel('Tiêu đề').fill('Not saved')
  await dialog.getByRole('button', { name: 'Hủy' }).click()
  await expect(dialog).toBeHidden()
  await expect(page.getByRole('heading', { name: 'Friday doubles', level: 1 })).toBeVisible()
  expect(writes).toEqual([])

  // UC-18 step 1: the current values are shown; court, time and deadline are read-only.
  await page.getByRole('button', { name: 'Sửa kèo' }).click()
  dialog = page.getByRole('dialog', { name: 'Sửa kèo' })
  await expect(dialog.getByLabel('Tiêu đề')).toHaveValue('Friday doubles')
  await expect(dialog.getByLabel('Cần tuyển thêm')).toHaveValue('2')
  const fixed = dialog.locator('.readonly-box')
  await expect(fixed).toContainText(interval.courtName)
  await expect(fixed).toContainText(deadline ?? '')
  await expect(dialog.getByLabel('Sân')).toHaveCount(0) // not an editable field

  // AC-31: more places, a new title, no description, and the image replaced, in one save.
  await dialog.getByLabel('Tiêu đề').fill('Friday doubles – 7 people')
  await dialog.getByLabel('Mô tả (không bắt buộc)').fill('')
  await dialog.getByLabel('Cần tuyển thêm').fill('3')
  await expect(dialog.getByText('Tổng số người dự kiến: 7 người')).toBeVisible()
  await dialog.getByRole('button', { name: 'Xoá ảnh 1 đã đăng' }).click()
  await expect(dialog.getByText('Sẽ bị xoá khi lưu')).toBeVisible()
  await expect(dialog.getByText('0/3 ảnh')).toBeVisible()
  await dialog.getByRole('button', { name: 'Giữ lại ảnh 1 đã đăng' }).click() // undo
  await expect(dialog.getByText('Sẽ bị xoá khi lưu')).toHaveCount(0)
  await expect(dialog.getByText('1/3 ảnh')).toBeVisible()
  await dialog.getByRole('button', { name: 'Xoá ảnh 1 đã đăng' }).click()
  await dialog.locator('input[type="file"]').setInputFiles([pngImage('new.png', [40, 40, 200])])
  await dialog.getByRole('button', { name: 'Lưu thay đổi' }).click()

  await expect(dialog).toBeHidden()
  await expect(page.getByText('Đã lưu thay đổi của kèo.')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Friday doubles – 7 people', level: 1 })).toBeVisible()
  const count = (term: string) => page.locator('.headcount__item').filter({ hasText: term }).getByRole('definition')
  await expect(count('Cần tuyển')).toHaveText('3')
  await expect(count('Tổng dự kiến')).toHaveText('7')
  await expect(count('Còn trống')).toHaveText('3')
  await expect(page.getByRole('heading', { name: 'Mô tả' })).toHaveCount(0) // the description was removed
  const newImage = page.getByRole('img', { name: 'Ảnh 1 của kèo Friday doubles – 7 people' })
  await expect(newImage).not.toHaveAttribute('src', oldImage ?? '')
  await expect(newImage).toHaveJSProperty('naturalWidth', 48)
  // AC-30, BR-22: editing never moves the hold deadline.
  await expect(page.locator('.notice').filter({ hasText: 'Sân chưa được đặt.' })).toContainText(deadline ?? '')
  expect(writes).toHaveLength(1)

  // The removed image is deleted from Storage after the edit is committed.
  await expect.poll(async () => (await request.get(oldImage ?? '')).status()).not.toBe(200)

  // The edit is stored: a reload shows it.
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Friday doubles – 7 people', level: 1 })).toBeVisible()
})

test('an edit made stale by another tab is explained and can be saved again', async ({ page, request }) => {
  const email = await registerPlayer(request)
  await logIn(page, email)
  await createMatch(page, await freeInterval(request), FRIDAY_DOUBLES, [pngImage('one.png', [90, 30, 30])])
  const path = new URL(page.url()).pathname

  // Tab 1 starts an edit: a new title and the image marked for removal.
  await page.getByRole('button', { name: 'Sửa kèo' }).click()
  const dialog = page.getByRole('dialog', { name: 'Sửa kèo' })
  await dialog.getByLabel('Tiêu đề').fill('Edited in tab 1')
  await dialog.getByRole('button', { name: 'Xoá ảnh 1 đã đăng' }).click()

  // Tab 2 (same session) removes the same image first and changes the description.
  const other = await page.context().newPage()
  await other.goto(path)
  await other.getByRole('button', { name: 'Sửa kèo' }).click()
  const otherDialog = other.getByRole('dialog', { name: 'Sửa kèo' })
  await otherDialog.getByRole('button', { name: 'Xoá ảnh 1 đã đăng' }).click()
  await otherDialog.getByLabel('Mô tả (không bắt buộc)').fill('Changed in tab 2')
  await otherDialog.getByRole('button', { name: 'Lưu thay đổi' }).click()
  await expect(other.getByText('Đã lưu thay đổi của kèo.')).toBeVisible()
  await other.close()

  // Tab 1 is told and the post is loaded again: the images and the description it did not touch
  // show the current values, its title change is kept, and only that change is saved.
  await dialog.getByRole('button', { name: 'Lưu thay đổi' }).click()
  await expect(dialog.getByText(/Ảnh cần xoá không còn trong kèo/)).toBeVisible()
  await expect(dialog.getByRole('img', { name: 'Ảnh 1 đã đăng' })).toHaveCount(0) // reloaded
  await expect(dialog.getByText('0/3 ảnh')).toBeVisible()
  await expect(dialog.getByLabel('Mô tả (không bắt buộc)')).toHaveValue('Changed in tab 2')
  await expect(dialog.getByLabel('Tiêu đề')).toHaveValue('Edited in tab 1')
  await dialog.getByRole('button', { name: 'Lưu thay đổi' }).click()
  await expect(dialog).toBeHidden()
  await expect(page.getByRole('heading', { name: 'Edited in tab 1', level: 1 })).toBeVisible()
  await expect(page.locator('.match-details__description')).toHaveText('Changed in tab 2')
  await expect(page.getByRole('heading', { name: 'Ảnh' })).toHaveCount(0)
})

test('the Edit match modal stays open while an edit is sent, and keeps the form if it fails', async ({
  page,
  request,
}) => {
  const email = await registerPlayer(request)
  await logIn(page, email)
  await createMatch(page, await freeInterval(request))

  await page.getByRole('button', { name: 'Sửa kèo' }).click()
  const dialog = page.getByRole('dialog', { name: 'Sửa kèo' })
  await dialog.getByLabel('Tiêu đề').fill('Saved slowly')

  // The edit is held back until the test lets it fail, as a lost connection would.
  let release: () => void = () => {}
  const released = new Promise<void>((resolve) => {
    release = resolve
  })
  await page.route(/\/posts\/\d+$/, async (route) => {
    if (route.request().method() !== 'PATCH') return route.fallback()
    await released
    await route.abort('failed')
  })

  await dialog.getByRole('button', { name: 'Lưu thay đổi' }).click()
  await expect(dialog.getByRole('button', { name: 'Đang lưu…' })).toBeDisabled()
  // Escape (twice: a browser may force the second one), the backdrop and "Đóng" keep it open.
  await page.keyboard.press('Escape')
  await page.keyboard.press('Escape')
  await page.mouse.click(5, 5)
  await expect(dialog.getByRole('button', { name: 'Đóng' })).toBeDisabled()
  await expect(dialog.getByRole('button', { name: 'Hủy' })).toBeDisabled()
  await expect(dialog).toBeVisible()

  release()
  await expect(dialog.getByText('Không kết nối được máy chủ. Vui lòng kiểm tra mạng và thử lại.')).toBeVisible()
  await expect(dialog.getByLabel('Tiêu đề')).toHaveValue('Saved slowly') // nothing typed is lost
  await expect(dialog.getByRole('button', { name: 'Đóng' })).toBeEnabled()

  // Once the request is over, the modal closes again as usual, and the next save goes through.
  await page.unroute(/\/posts\/\d+$/)
  await page.keyboard.press('Escape')
  await expect(dialog).toBeHidden()
  await page.getByRole('button', { name: 'Sửa kèo' }).click()
  await dialog.getByLabel('Tiêu đề').fill('Saved slowly')
  await dialog.getByRole('button', { name: 'Lưu thay đổi' }).click()
  await expect(dialog).toBeHidden()
  await expect(page.getByRole('heading', { name: 'Saved slowly', level: 1 })).toBeVisible()
})

test('only the host manages a match (NFR-11); a guest logs in and comes back', async ({ page, request }) => {
  const host = await registerPlayer(request)
  const other = await registerPlayer(request, 'Minh Khoa')
  await logIn(page, host)
  const postId = await createMatch(page, await freeInterval(request))
  const path = `/my-matches/${postId}`

  // Another player gets a 403 page, not the host's controls.
  await page.getByRole('button', { name: /Lan Anh/ }).click()
  await page.getByRole('button', { name: 'Đăng xuất' }).click()
  await logIn(page, other)
  await page.goto(path)
  await expect(page.getByRole('heading', { name: 'Không có quyền truy cập', level: 1 })).toBeVisible()
  await expect(page).toHaveTitle('Không có quyền truy cập · Padminton') // not the post's title
  await expect(page.getByRole('button', { name: 'Sửa kèo' })).toHaveCount(0)

  // A guest is sent to log in and lands on the same match afterwards (UC-02 A1).
  await page.getByRole('button', { name: /Minh Khoa/ }).click()
  await page.getByRole('button', { name: 'Đăng xuất' }).click()
  await page.goto(path)
  await expect(page).toHaveURL(/\/login\?next=%2Fmy-matches%2F\d+$/)
  await page.getByLabel('Email').fill(host)
  await page.getByLabel('Mật khẩu').fill(CREDENTIAL)
  await page.getByRole('button', { name: 'Đăng nhập' }).click()
  await expect(page).toHaveURL(new RegExp(`${path}$`))
  await expect(page.getByRole('button', { name: 'Sửa kèo' })).toBeEnabled()
  await expect(page).toHaveTitle('Friday doubles · Padminton')

  // An unknown post is a not-found page.
  await page.goto('/my-matches/999999999')
  await expect(page.getByRole('heading', { name: 'Không tìm thấy kèo', level: 1 })).toBeVisible()
  await expect(page).toHaveTitle('Không tìm thấy kèo · Padminton')
})
