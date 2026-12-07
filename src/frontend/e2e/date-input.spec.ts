import { test } from '@playwright/test'

import { expect } from './f06-support.ts'

// DateInput (G-01, G-02, M-01, A-05 and the external booking modal) shows dd/mm/yyyy whatever the
// browser's locale, over the native date input; keyboard users still type in the native fields
// (NFR-05). Other specs fill the field with getByLabel('Ngày'), which this keeps working.

test('keyboard users get the native date fields; leaving shows dd/mm/yyyy again', async ({ page, browserName }) => {
  await page.goto('/?date=2031-03-15')
  const input = page.getByLabel('Ngày', { exact: true })
  const wrapper = page.locator('.date-input').first()
  await expect(wrapper.locator('.date-input__text')).toHaveText('15/03/2031')
  await page.getByRole('button', { name: 'Ngày trước' }).focus()
  await page.keyboard.press('Tab')
  await expect(input).toBeFocused()
  await expect(wrapper).toHaveClass(/date-input--typing/)
  if (browserName !== 'webkit') {
    // WebKit on Windows has no native date fields: it shows a text field there, as before.
    await page.keyboard.press('ArrowUp')
    await expect(page).not.toHaveURL(/date=2031-03-15/)
  }
  const changed = await input.inputValue()
  // Tab moves between the day, month and year parts inside the field; leave it for good.
  await page.getByRole('button', { name: 'Ngày sau' }).focus()
  await expect(wrapper).not.toHaveClass(/date-input--typing/)
  const [y, m, d] = changed.split('-')
  await expect(wrapper.locator('.date-input__text')).toHaveText(`${d}/${m}/${y}`)
  // A click keeps the dd/mm/yyyy text (the browser's calendar opens instead).
  await input.click()
  await expect(wrapper).not.toHaveClass(/date-input--typing/)
})
