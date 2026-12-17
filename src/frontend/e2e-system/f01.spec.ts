// F01 Accounts: acceptance runs of PA4 TC-70-TC-72 and TC-84 on the local stack (#175).
// These cases have no Section 4.2 specification: the steps and expected results follow the
// acceptance criteria named in Table 4.1 (AC-01, AC-03, AC-04a, AC-05, AC-51).
import { test } from '@playwright/test'

import { api, expect, logIn, PLAYER_PW, READY, record, reset, shots, sql } from './support.ts'

test.describe.configure({ mode: 'serial', timeout: 180_000 })
test.use({ viewport: { width: 1280, height: 900 } })

test.beforeAll(() => {
  expect(READY, 'TEST_PLAYER_PASSWORD, TEST_ADMIN_PASSWORD and SUPABASE_ANON_KEY are needed').toBe(true)
})

const sessions = (email: string) =>
  sql(`select count(*) from auth.sessions s join auth.users u on u.id = s.user_id where u.email = '${email}'`)

test('TC-70: registration succeeds with valid fields and an 8-character password (AC-01)', async ({ page }) => {
  const log: string[] = []
  const D = reset()
  const dir = shots('tc-70')
  const email = `tc70-${Date.now()}@test.invalid` // team rule for test registrations (PR #203)
  const password = 'caulong1' // exactly 8 characters, letters and digits (Table 3.1)
  log.push(`pre: D=${D}; ${email} not registered: ${sql(`select count(*) from auth.users where email = '${email}'`)}`)

  await page.goto('/register')
  await page.getByLabel('Họ và tên').fill('Vo Thi Hoa')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Số điện thoại').fill('0912 345 678')
  await page.getByLabel('Mật khẩu').fill(password)
  await page.getByRole('combobox', { name: /Trình độ/ }).selectOption('3')
  await page.screenshot({ path: dir + '1-register-form.png' })
  await page.getByRole('button', { name: 'Tạo tài khoản' }).click()

  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByText('Đăng ký thành công. Hãy đăng nhập để tiếp tục.')).toBeVisible()
  await expect(page.getByLabel('Email')).toHaveValue(email)
  log.push('UI: redirected to /login with "Đăng ký thành công. Hãy đăng nhập để tiếp tục." and the e-mail kept')
  await page.screenshot({ path: dir + '2-registered.png' })

  const profile = sql(
    `select p.role, p.display_name, p.phone, p.skill_level from public.user_profiles p join auth.users u on u.id = p.id where u.email = '${email}'`,
  )
  log.push(`database: user_profiles role|name|phone|skill = ${profile}`)
  expect(profile).toBe('player|Vo Thi Hoa|0912 345 678|3')

  await page.getByLabel('Mật khẩu').fill(password)
  await page.getByRole('button', { name: 'Đăng nhập' }).click()
  await expect(page.getByRole('button', { name: /Vo Thi Hoa/ })).toBeVisible()
  log.push('the new account logs in with the 8-character password')
  record('TC-70', log)
})

test('TC-71: a player and an administrator log in; a wrong password creates no session (AC-03, AC-04a)', async ({ page }) => {
  const log: string[] = []
  const D = reset()
  const dir = shots('tc-71')
  log.push(`pre: D=${D}`)

  await logIn(page, 'playera') // step 1: player
  await expect(page).toHaveURL(/\/$/)
  log.push('player A: logged in, lands on G-01 (/) with the account menu "Nguyen Van An"')
  await page.screenshot({ path: dir + '1-player-logged-in.png' })
  await page.context().clearCookies()
  await page.evaluate('localStorage.clear()')

  await logIn(page, 'admin1') // step 2: administrator
  await expect(page).toHaveURL(/\/admin$/)
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  log.push(`admin 1: logged in, lands on A-01 (/admin): "${await page.getByRole('heading', { level: 1 }).innerText()}"`)
  await page.screenshot({ path: dir + '2-admin-logged-in.png' })
  await page.context().clearCookies()
  await page.evaluate('localStorage.clear()')

  const before = sessions('playerc@padminton.vn') // step 3: wrong password
  await page.goto('/login')
  await page.getByLabel('Email').fill('playerc@padminton.vn')
  await page.getByLabel('Mật khẩu').fill(`${PLAYER_PW}x`)
  await page.getByRole('button', { name: 'Đăng nhập' }).click()
  await expect(page.getByRole('alert')).toContainText('Email hoặc mật khẩu không đúng.')
  await expect(page.getByRole('banner').getByRole('link', { name: 'Đăng nhập' })).toBeVisible()
  const after = sessions('playerc@padminton.vn')
  log.push(`wrong password: alert "Email hoặc mật khẩu không đúng."; header still shows "Đăng nhập"; auth.sessions of Player C ${before} -> ${after}`)
  expect(after).toBe(before)
  await page.screenshot({ path: dir + '3-wrong-password.png' })
  await page.goto('/my-bookings')
  await expect(page).toHaveURL(/\/login\?next=%2Fmy-bookings$/)
  log.push('/my-bookings then asks for log-in: no session in the browser')
  record('TC-71', log)
})

test('TC-72: after logout, My Bookings asks the user to log in again (AC-05)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset()
  const dir = shots('tc-72')
  log.push(`pre: D=${D}`)

  await logIn(page, 'playera')
  await page.goto('/my-bookings')
  await expect(page.getByRole('heading', { name: 'Lịch đặt của tôi', level: 1 })).toBeVisible()
  const token = await page.evaluate(() => {
    const key = Object.keys(localStorage).find((k) => k.includes('auth-token'))
    return key ? (JSON.parse(localStorage.getItem(key)!).access_token as string) : ''
  })
  log.push(`logged in: P-04 "Lịch đặt của tôi" is shown; a session token is stored (${token ? 'yes' : 'no'})`)

  await page.getByRole('button', { name: /Nguyen Van An/ }).click()
  await page.getByRole('button', { name: 'Đăng xuất' }).click()
  await expect(page.getByRole('banner').getByRole('link', { name: 'Đăng nhập' })).toBeVisible()
  log.push('logout: the header shows "Đăng nhập"')
  await page.screenshot({ path: dir + '1-logged-out.png' })

  await page.goto('/my-bookings')
  await expect(page).toHaveURL(/\/login\?next=%2Fmy-bookings$/)
  await expect(page.getByRole('heading', { name: 'Lịch đặt của tôi', level: 1 })).toHaveCount(0)
  log.push('then /my-bookings redirects to /login?next=%2Fmy-bookings without showing any booking')
  await page.screenshot({ path: dir + '2-my-bookings-asks-log-in.png' })
  const stored = await page.evaluate(() => Object.keys(localStorage).filter((k) => k.includes('auth-token')).length)
  log.push(`stored session tokens after logout: ${stored}`)
  expect(stored).toBe(0)
  const guest = await api(request, 'guest', 'GET', '/bookings/me')
  log.push(`GET /bookings/me without a token: HTTP ${guest.status}`)
  expect(guest.status).toBe(401)
  record('TC-72', log)
})

test('TC-84: a player saves a new contact phone number on the profile (AC-51)', async ({ page }) => {
  const log: string[] = []
  const D = reset()
  const dir = shots('tc-84')
  const phoneOf = () => sql(
    "select p.phone from public.user_profiles p join auth.users u on u.id = p.id where u.email = 'playera@padminton.vn'",
  )
  const original = phoneOf()
  log.push(`pre: D=${D}; Player A's phone ${original}`)

  try {
    await logIn(page, 'playera')
    await page.goto('/profile')
    await expect(page.getByRole('heading', { name: 'Hồ sơ', level: 1 })).toBeVisible()
    await expect(page.getByLabel('Số điện thoại')).toHaveValue(original)
    await page.getByLabel('Số điện thoại').fill('0911 222 333')
    await page.getByRole('button', { name: 'Lưu thay đổi' }).click()
    await expect(page.getByText('Đã lưu hồ sơ.')).toBeVisible()
    log.push('P-02: new phone 0911 222 333 saved, message "Đã lưu hồ sơ."')
    await page.screenshot({ path: dir + '1-saved.png' })

    await page.reload()
    await expect(page.getByLabel('Số điện thoại')).toHaveValue('0911 222 333')
    const saved = phoneOf()
    log.push(`after reload: the field shows 0911 222 333; database phone ${saved}`)
    expect(saved).toBe('0911 222 333')
    await page.screenshot({ path: dir + '2-after-reload.png' })
  } finally {
    sql(`update public.user_profiles set phone = '${original}' where id = (select id from auth.users where email = 'playera@padminton.vn')`)
    log.push(`post: Player A's phone set back to ${phoneOf()}`)
    record('TC-84', log)
  }
})
