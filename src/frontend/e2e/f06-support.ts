import { deflateSync } from 'node:zlib'

import { expect as baseExpect, type APIRequestContext, type Page } from '@playwright/test'

// Shared steps of the F06 end-to-end tests (UC-08, UC-18).
//
// The tests run in parallel on three browsers against one database, with the real server clock
// (they never move the shared test clock). So every test registers its own player, and every
// match is created on a random day 60–360 days ahead, on two consecutive slots that GET /schedule
// reports Available at that moment. That keeps them apart from each other, from earlier runs
// (a hold blocks its slots for up to 48 hours) and from the F02 tests, which need day + 45 empty.

// Creating a post locks the venue and the host's account and may upload images; with three
// browsers in parallel against one local API, a step can take longer than the default 5 s.
export const expect = baseExpect.configure({ timeout: 15_000 })

export const API_BASE_URL = (process.env.API_BASE_URL ?? 'http://localhost:8000').replace(/\/+$/, '')
export const CREDENTIAL = 'caulong1'

export type Interval = { courtId: number; courtName: string; date: string; start: string; end: string; price: number }

type Slot = { start: string; end: string; status: string; price: number }
type DaySchedule = { courts: { court: { id: number; name: string; status: string }; slots: Slot[] }[] }

/** The venue date `days` after today (Asia/Ho_Chi_Minh), as YYYY-MM-DD. */
export function venueDate(days: number): string {
  const today = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Ho_Chi_Minh',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date())
  const [year, month, day] = today.split('-').map(Number)
  return new Date(Date.UTC(year, month - 1, day + days)).toISOString().slice(0, 10)
}

/** "19:00" of an ISO instant in the venue time zone. */
export function hhmm(iso: string): string {
  return new Intl.DateTimeFormat('en-GB', {
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
    timeZone: 'Asia/Ho_Chi_Minh',
  }).format(new Date(iso))
}

/** Register a player through the API (UC-01 has its own UI tests) and return the e-mail. */
export async function registerPlayer(request: APIRequestContext, name = 'Lan Anh'): Promise<string> {
  const email = `e2e-f06-${Date.now()}-${Math.floor(Math.random() * 1e6)}@test.invalid`
  const response = await request.post(`${API_BASE_URL}/auth/register`, {
    data: { email, password: CREDENTIAL, display_name: name, phone: '0912 345 678', skill_level: 3 },
  })
  expect(response.status(), await response.text()).toBe(201)
  return email
}

export async function logIn(page: Page, email: string, next?: string) {
  await page.goto(next ? `/login?next=${encodeURIComponent(next)}` : '/login')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Mật khẩu').fill(CREDENTIAL)
  await page.getByRole('button', { name: 'Đăng nhập' }).click()
  await expect(page.getByRole('button', { name: /Lan Anh|Minh Khoa/ })).toBeVisible()
}

/** Two consecutive Available slots of an active court on a random far day. */
export async function freeInterval(request: APIRequestContext): Promise<Interval> {
  for (let attempt = 0; attempt < 10; attempt += 1) {
    const date = venueDate(60 + Math.floor(Math.random() * 300))
    const response = await request.get(`${API_BASE_URL}/schedule`, { params: { date } })
    expect(response.ok()).toBe(true)
    const schedule = (await response.json()) as DaySchedule
    // Every pair of consecutive Available slots of every active court; one is picked at random,
    // so tests that run at the same moment rarely ask for the same interval.
    const pairs: Interval[] = []
    for (const { court, slots } of schedule.courts.filter((c) => c.court.status === 'active')) {
      for (let s = 0; s + 1 < slots.length; s += 1) {
        if (slots[s].status === 'available' && slots[s + 1].status === 'available') {
          pairs.push({
            courtId: court.id,
            courtName: court.name,
            date,
            start: slots[s].start,
            end: slots[s + 1].end,
            price: slots[s].price + slots[s + 1].price,
          })
        }
      }
    }
    if (pairs.length > 0) return pairs[Math.floor(Math.random() * pairs.length)]
  }
  throw new Error('No two consecutive available slots found')
}

/** G-02: select the interval's two slots and continue with "Tạo kèo" (UC-04 → UC-08). */
export async function openNewMatch(page: Page, interval: Interval) {
  await page.goto(`/courts/${interval.courtId}?date=${interval.date}`)
  const grid = page.getByRole('group', { name: new RegExp(`Khung giờ của ${interval.courtName}`) })
  await grid.getByRole('button', { name: new RegExp(`^${hhmm(interval.start)}–`) }).click()
  const second = new Date(new Date(interval.start).getTime() + 3_600_000).toISOString()
  await grid.getByRole('button', { name: new RegExp(`^${hhmm(second)}–`) }).click()
  await page.getByRole('link', { name: 'Tạo kèo' }).click()
  await expect(page).toHaveURL(/\/matches\/new\?court_id=\d+&start=.+&end=.+/)
  await expect(page.getByRole('heading', { name: 'Tạo kèo', level: 1 })).toBeVisible()
  await expect(page.getByText(/Giữ sân tạm đến/)).toBeVisible()
}

export type MatchFields = { title: string; description?: string; low: string; high: string; group: string; places: string }

export const FRIDAY_DOUBLES: MatchFields = {
  title: 'Friday doubles',
  description: 'Đánh đôi, xoay cặp.\nMang nước nhé.',
  low: '3',
  high: '5',
  group: '4',
  places: '2',
}

export async function fillMatch(page: Page, fields: MatchFields) {
  await page.getByLabel('Tiêu đề').fill(fields.title)
  await page.getByLabel('Mô tả (không bắt buộc)').fill(fields.description ?? '')
  await page.getByLabel('Từ mức').selectOption(fields.low)
  await page.getByLabel('Đến mức').selectOption(fields.high)
  await page.getByLabel('Nhóm của bạn').fill(fields.group)
  await page.getByLabel('Cần tuyển thêm').fill(fields.places)
}

/** UC-08 through the UI; returns the new post id from the M-04 URL. */
export async function createMatch(page: Page, interval: Interval, fields = FRIDAY_DOUBLES, images: ImageFile[] = []) {
  await openNewMatch(page, interval)
  await fillMatch(page, fields)
  if (images.length > 0) await page.locator('input[type="file"]').setInputFiles(images)
  await page.getByRole('button', { name: 'Đăng kèo và giữ sân' }).click()
  await expect(page).toHaveURL(/\/my-matches\/\d+$/)
  return Number(new URL(page.url()).pathname.split('/').pop())
}

export type ImageFile = { name: string; mimeType: string; buffer: Buffer }

// The e2e folder is type-checked without the DOM library: the page reads values through strings.

/** Pixels the page is wider than the viewport (NFR-12: must be 0 at 360 px). */
export function horizontalOverflow(page: Page): Promise<number> {
  return page.evaluate<number>('document.documentElement.scrollWidth - document.documentElement.clientWidth')
}

function crc32(bytes: Buffer): number {
  let crc = 0xffffffff
  for (const byte of bytes) {
    crc ^= byte
    for (let bit = 0; bit < 8; bit += 1) crc = crc & 1 ? 0xedb88320 ^ (crc >>> 1) : crc >>> 1
  }
  return (crc ^ 0xffffffff) >>> 0
}

function pngChunk(type: string, data: Buffer): Buffer {
  const length = Buffer.alloc(4)
  length.writeUInt32BE(data.length)
  const body = Buffer.concat([Buffer.from(type, 'ascii'), data])
  const crc = Buffer.alloc(4)
  crc.writeUInt32BE(crc32(body))
  return Buffer.concat([length, body, crc])
}

/** A real PNG of one colour, so the browser can decode and show it. */
export function pngImage(name: string, [red, green, blue]: [number, number, number]): ImageFile {
  const width = 48
  const height = 36
  const header = Buffer.alloc(13)
  header.writeUInt32BE(width, 0)
  header.writeUInt32BE(height, 4)
  header[8] = 8 // bit depth
  header[9] = 2 // truecolour
  const row = Buffer.concat([Buffer.from([0]), Buffer.alloc(width * 3)])
  for (let x = 0; x < width; x += 1) row.set([red, green, blue], 1 + x * 3)
  const pixels = Buffer.concat(Array.from({ length: height }, () => row))
  const buffer = Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    pngChunk('IHDR', header),
    pngChunk('IDAT', deflateSync(pixels)),
    pngChunk('IEND', Buffer.alloc(0)),
  ])
  return { name, mimeType: 'image/png', buffer }
}
