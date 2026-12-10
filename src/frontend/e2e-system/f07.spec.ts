// F07 Recruitment board filtering and sorting: acceptance run of PA4 TC-78 on the local stack
// (#176). TC-78 has no 4.2 specification, so its steps and expected results are taken from
// AC-35a and AC-35b (PA2 Section 5.4), with the board data of TC-33 (scenario `uc-09`).
import { test } from '@playwright/test'

import { api, claims, clock, expect, READY, record, reset, shots, sql } from './support.ts'

test.describe.configure({ mode: 'serial', timeout: 180_000 })
test.use({ viewport: { width: 1280, height: 900 } })

test.beforeAll(() => {
  expect(READY, 'TEST_PLAYER_PASSWORD, TEST_ADMIN_PASSWORD and SUPABASE_ANON_KEY are needed').toBe(true)
})

const letter = (title: string) => title.replace(/^Post (\w) - .*$/, '$1')

test('TC-78: the board sorts posts by playing time in ascending and descending order (AC-35a, AC-35b)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset('uc-09')
  await clock(request, `${D}T10:00:00+07:00`)
  const dir = shots('tc-78')
  const posts = () => sql("select p.id, p.title, p.approved_headcount, coalesce(p.updated_at::text, '-') from public.recruitment_posts p order by p.id").split('\n')
  const before = posts()
  const claimsBefore = claims()
  log.push(`pre: D=${D}, clock 10:00:00; guest; posts A 18:00 [Average, Good], B 20:00 [Weak, Average], C 19:00 [Above Average, Good], D 17:00 [Average, Above Average] on D, plus 3 hidden posts (Full, hold expired, started)`)

  await page.goto('/matches') // step 1: the board without filters
  const cards = page.locator('.match-list > li h2')
  await expect(cards).toHaveCount(4)
  const runs = [
    ['a', 'start-asc', 'Giờ chơi: sớm nhất trước', ['D', 'A', 'C', 'B']],
    ['b', 'start-desc', 'Giờ chơi: muộn nhất trước', ['B', 'C', 'A', 'D']],
  ] as const
  for (const [run, value, label, expected] of runs) {
    await page.locator('#board-sort').selectOption(value)
    await expect(page).toHaveURL(value === 'start-desc' ? /order=desc/ : /\/matches(\?(?!.*order=desc).*)?$/)
    await expect(cards.first()).toContainText(`Post ${expected[0]} -`)
    const shown = (await cards.allInnerTexts()).map(letter)
    const order = value === 'start-desc' ? 'desc' : 'asc'
    const viaApi = (await api(request, 'guest', 'GET', `/posts?sort=start&order=${order}`)).body
    const apiOrder = (viaApi.posts ?? viaApi.items ?? viaApi).map((p: { title: string }) => letter(p.title))
    log.push(`run ${run} (${label}): M-01 ${shown.join(' → ')}; GET /posts?sort=start&order=${order} ${apiOrder.join(' → ')}; URL ${page.url().replace(/^https?:\/\/[^/]+/, '')}`)
    expect(shown).toEqual([...expected])
    expect(apiOrder).toEqual([...expected])
    await page.screenshot({ path: dir + `${run === 'a' ? 1 : 2}-${value}.png`, fullPage: true })
  }
  const after = posts()
  log.push(`post: posts and claims unchanged by browsing: ${JSON.stringify(after) === JSON.stringify(before) && JSON.stringify(claims()) === JSON.stringify(claimsBefore)}`)
  expect(after).toEqual(before)
  expect(claims()).toEqual(claimsBefore)
  record('TC-78', log)
})
