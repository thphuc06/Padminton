// Non-functional checks of #175 on the local stack. TC-69 (NFR-10, NFR-15): passwords are stored
// only as salted bcrypt hashes with a cost of at least 10, and never appear in the database,
// the logs of the API and Supabase containers, or any API response. TC-69 has no Section 4.2
// specification; its steps follow the verification method of NFR-10 (SRS Table 3.3). The
// production part is a read-only SQL query run by Phúc (docs/test/runs-175.md).
import { randomBytes } from 'node:crypto'
import { execSync } from 'node:child_process'

import { test, type Response } from '@playwright/test'

import { API_BASE_URL, expect, READY, record, reset, shots, sql } from './support.ts'

test.describe.configure({ mode: 'serial', timeout: 300_000 })
test.use({ viewport: { width: 1280, height: 900 } })

test.beforeAll(() => {
  expect(READY, 'TEST_PLAYER_PASSWORD, TEST_ADMIN_PASSWORD and SUPABASE_ANON_KEY are needed').toBe(true)
})

const CONTAINERS = ['padminton-api-1', 'supabase_auth_padminton', 'supabase_kong_padminton', 'supabase_rest_padminton', 'supabase_db_padminton', 'supabase_storage_padminton']
const BCRYPT = /^\$2[aby]\$(\d\d)\$[./A-Za-z0-9]{53}$/

test('TC-69: passwords are stored only as bcrypt hashes and never appear in logs or responses (NFR-10, NFR-15)', async ({ page, request }) => {
  const log: string[] = []
  const D = reset()
  const since = new Date().toISOString()
  const dir = shots('tc-69')
  const stamp = Date.now()
  // Marked passwords: unique per run, so a match anywhere can only come from this run.
  // Generated at run time, never stored: letters and digits, 18 characters.
  const marked = ['tc69', randomBytes(6).toString('hex'), 'q7'].join('')
  const weak = marked.replace(/\d/g, 'x') // letters only: rejected by FR-02
  const wrong = marked + 'Z9'
  const marks = [marked, weak, wrong]
  const email = `tc69-${stamp}@test.invalid`
  const twin = `tc69-${stamp}-b@test.invalid`
  log.push(`pre: D=${D}; marked passwords: 3 strings of 18-20 characters, unique to this run (not recorded); logs read since ${since}`)

  const bodies: Promise<string>[] = [] // every response the browser receives (API and Supabase Auth)
  const seen: string[] = []
  page.on('response', (r: Response) => {
    const url = r.url()
    if (!url.includes(':8000') && !url.includes(':54321')) return
    seen.push(`${r.request().method()} ${new URL(url).pathname} ${r.status()}`)
    bodies.push(r.text().then((t) => `${url}\n${t}`).catch(() => ''))
  })

  await page.goto('/register') // step 1: registration in the UI
  await page.getByLabel('Họ và tên').fill('Tc69 Tester')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Số điện thoại').fill('0912 000 069')
  await page.getByLabel('Mật khẩu').fill(marked)
  await page.getByRole('combobox', { name: /Trình độ/ }).selectOption('3')
  await page.getByRole('button', { name: 'Tạo tài khoản' }).click()
  await expect(page.getByText('Đăng ký thành công. Hãy đăng nhập để tiếp tục.')).toBeVisible()

  await page.getByLabel('Mật khẩu').fill(wrong) // step 2: a wrong password, then the right one
  await page.getByRole('button', { name: 'Đăng nhập' }).click()
  await expect(page.getByText('Email hoặc mật khẩu không đúng.')).toBeVisible()
  await page.getByLabel('Mật khẩu').fill(marked)
  await page.getByRole('button', { name: 'Đăng nhập' }).click()
  await expect(page.getByRole('button', { name: /Tc69 Tester/ })).toBeVisible()
  await page.goto('/profile')
  await expect(page.getByLabel('Số điện thoại')).toHaveValue('0912 000 069')
  await page.screenshot({ path: dir + '1-profile-after-log-in.png', fullPage: true })

  const direct: string[] = [] // step 3: direct API calls, including rejected ones
  const register = async (mail: string, pw: string) => {
    const r = await request.post(`${API_BASE_URL}/auth/register`, {
      data: { email: mail, password: pw, display_name: 'Tc69 Tester', phone: '0912 000 069', skill_level: 3 },
    })
    const text = await r.text()
    direct.push(`${r.status()} ${text}`)
    const fields = (JSON.parse(text) as { error?: { fields?: { field: string; code: string }[] } }).error?.fields ?? []
    return `${r.status()}${fields.map((f) => ` ${f.field}:${f.code}`).join('')}`
  }
  const statuses = [await register(email, marked), await register(`tc69-${stamp}-c@test.invalid`, weak), await register(twin, marked)]
  log.push(`browser responses checked: ${seen.length} (${[...new Set(seen.map((s) => s.replace(/ \d+$/, '').replace(/\/\d+/g, '/{id}')))].join(', ')})`)
  log.push(`direct registrations: same e-mail HTTP ${statuses[0]}, letters-only password HTTP ${statuses[1]}, second account with the same password HTTP ${statuses[2]}`)
  expect(statuses.map((s) => s.slice(0, 3))).toEqual(['422', '422', '201'])

  const responses = (await Promise.all(bodies)).concat(direct).join('\n') // step 4: responses
  const inResponses = marks.filter((m) => responses.includes(m)).length
  log.push(`responses: ${bodies.length + direct.length} bodies, ${responses.length} characters; marked passwords found: ${inResponses}`)
  expect(inResponses).toBe(0)
  expect(responses.includes(email)).toBe(true) // control: the scan does find a value that is there

  const rows = sql(`select email, encrypted_password from auth.users where email in ('${email}', '${twin}') order by email`) // step 5: storage
    .split('\n').map((line) => line.split('|'))
  const costs = rows.map(([, hash]) => Number(BCRYPT.exec(hash)?.[1] ?? 0))
  const verified = sql(`select count(*) from auth.users where email in ('${email}', '${twin}') and encrypted_password = extensions.crypt('${marked}', encrypted_password)`)
  log.push(`auth.users: ${rows.length} new accounts; hash prefixes ${rows.map(([, h]) => h.slice(0, 7)).join(', ')} (60 characters, bcrypt), costs ${costs.join(', ')}; the two hashes of the same password differ (salted): ${rows[0][1] !== rows[1][1]}; crypt(password, hash) = hash for ${verified} of 2`)
  expect(costs.every((c) => c >= 10)).toBe(true)
  expect(rows[0][1]).not.toBe(rows[1][1])
  expect(verified).toBe('2')
  const all = sql("select count(*) || '|' || count(*) filter (where encrypted_password ~ '^[$]2[aby][$][0-9]{2}[$][./A-Za-z0-9]{53}$') || '|' || min(substring(encrypted_password from '^[$]2[aby][$]([0-9]{2})'))::int from auth.users")
  log.push(`all accounts: total|bcrypt|lowest cost = ${all}`)
  expect(all.split('|')[0]).toBe(all.split('|')[1])

  const dump = execSync('docker exec supabase_db_padminton pg_dump -U postgres --data-only postgres', { encoding: 'utf-8', maxBuffer: 256 * 1024 * 1024 })
  const inDatabase = marks.filter((m) => dump.includes(m)).length
  log.push(`database: full data dump of ${Math.round(dump.length / 1024)} KB (every schema, auth included); marked passwords found: ${inDatabase}`)
  expect(inDatabase).toBe(0)
  expect(dump.includes(email)).toBe(true) // control

  const logs = CONTAINERS.map((name) => { // step 6: logs
    const text = execSync(`docker logs --since ${since} ${name} 2>&1`, { encoding: 'utf-8', maxBuffer: 256 * 1024 * 1024 })
    return { name, lines: text.split('\n').filter(Boolean).length, found: marks.filter((m) => text.includes(m)).length, control: text.includes('/auth/register') || text.includes('/token') }
  })
  log.push(`logs since the start of the run: ${logs.map((l) => `${l.name} ${l.lines} lines, ${l.found} found`).join('; ')}`)
  log.push(`controls: the e-mail is found in the responses (${responses.includes(email)}) and in the dump (${dump.includes(email)}); the register or token requests are found in the logs of ${logs.filter((l) => l.control).map((l) => l.name).join(', ')}`)
  expect(logs.filter((l) => l.control).length).toBeGreaterThan(0)
  expect(logs.every((l) => l.found === 0)).toBe(true)
  expect(logs.find((l) => l.name === 'supabase_auth_padminton')!.lines).toBeGreaterThan(0)
  record('TC-69', log)
})
