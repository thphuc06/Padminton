import { expect, test, type Page } from '@playwright/test'

// F01 in the browser against the API and Supabase Auth: UC-01 register, UC-02 log in,
// UC-13 profile, UC-03 log out (AC-01, AC-02, AC-03, AC-04, AC-05, AC-51, AC-52).
// New accounts use @test.invalid addresses (team rule for test registrations, PR #203).

const CREDENTIAL = 'caulong1' // AC-01: 8 characters with letters and digits

// Multi-step journeys against the real Auth service: allow more than the default 30 s.
test.describe.configure({ timeout: 60_000 })

function uniqueEmail(): string {
  return `e2e-${Date.now()}-${Math.floor(Math.random() * 1e6)}@test.invalid`
}

async function register(page: Page, email: string, name = 'Lan Anh') {
  await page.goto('/register')
  await page.getByLabel('Họ và tên').fill(name)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Số điện thoại').fill('0912 345 678')
  await page.getByLabel('Mật khẩu').fill(CREDENTIAL)
  await page.getByRole('combobox', { name: /Trình độ/ }).selectOption('3')
  await page.getByRole('button', { name: 'Tạo tài khoản' }).click()
}

async function logIn(page: Page, email: string) {
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Mật khẩu').fill(CREDENTIAL)
  await page.getByRole('button', { name: 'Đăng nhập' }).click()
}

test('a guest registers, logs in, updates the profile and logs out', async ({ page }) => {
  const email = uniqueEmail()

  // UC-01 / AC-01: the account is created and the log-in form keeps the e-mail.
  await register(page, email)
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByText('Đăng ký thành công. Hãy đăng nhập để tiếp tục.')).toBeVisible()
  await expect(page.getByLabel('Email')).toHaveValue(email)

  // UC-02 / AC-03: a player lands on the court list, with the account menu in the header.
  await page.getByLabel('Mật khẩu').fill(CREDENTIAL)
  await page.getByRole('button', { name: 'Đăng nhập' }).click()
  await expect(page).toHaveURL(/\/$/)
  const accountButton = page.getByRole('button', { name: /Lan Anh/ })
  await expect(accountButton).toBeVisible()

  // UC-13 / AC-51: change the phone and the skill level, then reload to see them saved.
  await accountButton.click()
  await page.getByRole('link', { name: 'Hồ sơ' }).click()
  await expect(page.getByRole('heading', { name: 'Hồ sơ', level: 1 })).toBeVisible()
  await expect(page.getByLabel('Email')).toHaveValue(email)
  await page.getByLabel('Số điện thoại').fill('0988 777 666')
  await page.getByRole('combobox', { name: /Trình độ/ }).selectOption('5')
  await page.getByRole('button', { name: 'Lưu thay đổi' }).click()
  await expect(page.getByText('Đã lưu hồ sơ.')).toBeVisible()
  await page.reload()
  await expect(page.getByLabel('Số điện thoại')).toHaveValue('0988 777 666')
  await expect(page.getByRole('combobox', { name: /Trình độ/ })).toHaveValue('5')

  // AC-52: an empty phone is rejected beside the field and nothing changes.
  await page.getByLabel('Số điện thoại').fill('')
  await page.getByRole('button', { name: 'Lưu thay đổi' }).click()
  await expect(page.getByText('Vui lòng nhập số điện thoại liên hệ.')).toBeVisible()
  await page.reload()
  await expect(page.getByLabel('Số điện thoại')).toHaveValue('0988 777 666')

  // UC-03 / AC-05: after log-out a protected page asks for log-in again.
  await page.getByRole('button', { name: /Lan Anh/ }).click()
  await page.getByRole('button', { name: 'Đăng xuất' }).click()
  await expect(page.getByRole('banner').getByRole('link', { name: 'Đăng nhập' })).toBeVisible()
  await page.goto('/profile')
  await expect(page).toHaveURL(/\/login\?next=%2Fprofile$/)
  await expect(page.getByRole('heading', { name: 'Hồ sơ' })).toHaveCount(0)
})

test('registration and log-in errors are shown beside the fields', async ({ page }) => {
  // AC-02: an empty form reports every required field and creates nothing.
  await page.goto('/register')
  await page.getByRole('button', { name: 'Tạo tài khoản' }).click()
  await expect(page.getByText('Vui lòng nhập họ và tên (1–50 ký tự).')).toBeVisible()
  await expect(page.getByText('Vui lòng nhập email.')).toBeVisible()
  await expect(page.getByText('Vui lòng nhập số điện thoại liên hệ.')).toBeVisible()
  await expect(page.getByText('Vui lòng nhập mật khẩu.')).toBeVisible()
  await expect(page.getByText('Vui lòng chọn trình độ.')).toBeVisible()
  await expect(page.getByLabel('Họ và tên')).toBeFocused() // focus moves to the first error

  // AC-02c: a 7-character password is rejected and cleared.
  await page.getByLabel('Mật khẩu').fill('cau1234')
  await page.getByRole('button', { name: 'Tạo tài khoản' }).click()
  await expect(page.getByText('Mật khẩu cần ít nhất 8 ký tự, có cả chữ và số.')).toBeVisible()
  await expect(page.getByLabel('Mật khẩu')).toHaveValue('')

  // AC-02a: an e-mail already in use is reported by the server on the e-mail field.
  const email = uniqueEmail()
  await register(page, email)
  await expect(page).toHaveURL(/\/login$/)
  await register(page, email, 'Someone Else')
  await expect(page.getByText('Email này đã được dùng. Hãy đăng nhập hoặc dùng email khác.')).toBeVisible()
  await expect(page).toHaveURL(/\/register$/)

  // AC-04a: a wrong password gives one generic message and no session.
  await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Mật khẩu').fill('wrong-pass-123')
  await page.getByRole('button', { name: 'Đăng nhập' }).click()
  await expect(page.getByRole('alert')).toContainText('Email hoặc mật khẩu không đúng.')
  await expect(page.getByRole('banner').getByRole('link', { name: 'Đăng nhập' })).toBeVisible()
})

test('a guest who opens a protected page returns to it after log-in', async ({ page }) => {
  // UC-02 A1
  const email = uniqueEmail()
  await register(page, email)
  await expect(page).toHaveURL(/\/login$/)

  await page.goto('/profile')
  await expect(page).toHaveURL(/\/login\?next=%2Fprofile$/)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Mật khẩu').fill(CREDENTIAL)
  await page.getByRole('button', { name: 'Đăng nhập' }).click()
  await expect(page).toHaveURL(/\/profile$/)
  await expect(page.getByRole('heading', { name: 'Hồ sơ', level: 1 })).toBeVisible()
})

test('log-in and the account menu work with the keyboard only', async ({ page }) => {
  // NFR-05 / WCAG 2.1.1 Keyboard: no mouse from the log-in form to the profile page.
  const email = uniqueEmail()
  await register(page, email)
  await expect(page).toHaveURL(/\/login$/)

  await page.getByLabel('Mật khẩu').focus()
  await page.keyboard.type(CREDENTIAL)
  await page.keyboard.press('Enter') // submits the form
  await expect(page).toHaveURL(/\/$/) // the redirect after log-in is complete
  const accountButton = page.getByRole('button', { name: /Lan Anh/ })
  await expect(accountButton).toBeVisible()

  // The header also has a "Lịch đặt của tôi" link in its navigation: look inside the menu.
  const menu = page.locator('.account-menu__panel')
  const profileLink = menu.getByRole('link', { name: 'Hồ sơ' })
  const bookingsLink = menu.getByRole('link', { name: 'Lịch đặt của tôi' })
  const logOutButton = menu.getByRole('button', { name: 'Đăng xuất' })

  // Enter opens the menu with focus on the first item; Escape closes it and focus goes back.
  await accountButton.focus()
  await page.keyboard.press('Enter')
  await expect(profileLink).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(profileLink).toBeHidden()
  await expect(accountButton).toBeFocused()

  // Arrow keys move between the items and wrap around (works in every browser, incl. Safari).
  await page.keyboard.press('Enter')
  await page.keyboard.press('ArrowDown')
  await expect(bookingsLink).toBeFocused()
  await page.keyboard.press('End')
  await expect(logOutButton).toBeFocused()
  await page.keyboard.press('ArrowDown')
  await expect(profileLink).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { name: 'Hồ sơ', level: 1 })).toBeVisible()
})

test('the account menu closes on its items, also for the page already open', async ({ page }) => {
  const email = uniqueEmail()
  await register(page, email)
  await expect(page).toHaveURL(/\/login$/)
  await logIn(page, email)
  const button = page.getByRole('button', { name: /Lan Anh/ })
  await expect(button).toBeVisible() // logged in
  await page.goto('/my-bookings')
  await expect(page.getByRole('heading', { name: 'Lịch đặt của tôi', level: 1 })).toBeVisible()
  const menu = page.locator('.account-menu__panel')
  // A link to the page already open replaces the location without changing it: still closes.
  await button.click()
  await menu.getByRole('link', { name: 'Lịch đặt của tôi' }).click()
  await expect(menu).toBeHidden()
  await expect(button).toHaveAttribute('aria-expanded', 'false')
  // Another page: closes and navigates.
  await button.click()
  await menu.getByRole('link', { name: 'Hồ sơ' }).click()
  await expect(page).toHaveURL(/\/profile$/)
  await expect(menu).toBeHidden()
})

test('a return address that leads to another site is ignored', async ({ page }) => {
  const email = uniqueEmail()
  await register(page, email)
  await expect(page).toHaveURL(/\/login$/)

  // %09 is a tab. Browsers drop it, which turns "/<tab>/host" into "//host".
  await page.goto('/login?next=%2F%09%2Fevil.example')
  await logIn(page, email)

  await expect(page.getByRole('button', { name: /Lan Anh/ })).toBeVisible()
  await expect(page).toHaveURL('/')
})

test('an open tab follows a log-in with another account in a second tab', async ({ context }) => {
  const first = uniqueEmail()
  const second = uniqueEmail()
  const tabA = await context.newPage()
  await register(tabA, first, 'Lan Anh')
  await expect(tabA).toHaveURL(/\/login$/)
  await register(tabA, second, 'Minh Khoa')
  await expect(tabA).toHaveURL(/\/login$/)

  // Both tabs show the log-in form before anyone is signed in.
  const tabB = await context.newPage()
  await tabB.goto('/login')
  await logIn(tabA, first)
  await expect(tabA.getByRole('button', { name: /Lan Anh/ })).toBeVisible()
  await tabA.goto('/profile')
  await expect(tabA.getByLabel('Email')).toHaveValue(first)

  // The second tab replaces the stored session; the first tab must not keep the old profile,
  // because saving it would change the other account.
  await logIn(tabB, second)
  await expect(tabB.getByRole('button', { name: /Minh Khoa/ })).toBeVisible()

  await expect(tabA.getByRole('button', { name: /Minh Khoa/ })).toBeVisible()
  await expect(tabA.getByLabel('Email')).toHaveValue(second)
})
