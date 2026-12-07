import { useState, type FormEvent, type ReactNode } from 'react'

import { ApiError } from '../api/client'
import type { Court, PriceRule, Venue } from '../api/courts'
import {
  fetchCourtSettings, saveCourt, saveHours, savePrices,
} from '../api/facility'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { Dialog } from '../components/Dialog'
import { FormMessage, SelectField, TextAreaField, TextField } from '../components/Field'
import { LoadError } from '../components/LoadError'
import { LoadingState } from '../components/LoadingState'
import { formatVnd } from '../lib/format'
import { generalMessage } from '../lib/messages'
import { usePageTitle } from '../lib/usePageTitle'

const HOURS = Array.from({ length: 24 }, (_, i) => String(i).padStart(2, '0') + ':00')
const MAX_PRICE = 2_147_483_647

function useSettings() {
  const { getToken, profile } = useAuth()
  return useApiData(profile?.id ?? '', async (signal) => fetchCourtSettings(await getToken(), signal))
}

function AdminHeader({ title, children, action }: { title: string; children: ReactNode; action?: ReactNode }) {
  return (
    <div className="admin-heading">
      <div>
        <h1 className="page__title page__title--tight">{title}</h1>
        <p className="muted page__lead">{children}</p>
      </div>
      {action}
    </div>
  )
}

function settingsMessage(error: unknown): string {
  if (error instanceof ApiError) {
    const issue = error.fields[0]
    switch (issue?.code) {
      case 'court_name_taken': return 'Đã có sân trùng tên.'
      case 'whole_hour': return 'Giờ mở và đóng cửa phải là giờ tròn.'
      case 'hours_order': return 'Giờ kết thúc phải sau giờ bắt đầu.'
      case 'overlapping_prices': return 'Các khung giờ cao điểm không được trùng nhau.'
      case 'daily_total_too_large': return 'Tổng tiền của một ngày vượt giới hạn cho phép.'
    }
  }
  return generalMessage(error)
}

export function AdminCourtsPage() {
  usePageTitle('Quản lý sân')
  const { data, error, loading, reload } = useSettings()
  const [edit, setEdit] = useState<Court | 'new' | null>(null)
  const [toggle, setToggle] = useState<Court | null>(null)
  const [notice, setNotice] = useState('')

  function changed(message: string) {
    setEdit(null)
    setToggle(null)
    setNotice(message)
    reload()
  }

  const venue = data?.venue
  const prices = venue ? HOURS.filter((hour) => hour >= venue.opening_time && hour < venue.closing_time)
    .map((hour) => venue.price_rules.find((r) => r.start <= hour && hour < r.end)?.price ?? venue.base_price) : []
  const low = Math.min(...prices)
  const high = Math.max(...prices)
  const range = low === high ? formatVnd(low) : formatVnd(low).replace(/ đ$/, '') + '–' + formatVnd(high)
  return (
    <section>
      <AdminHeader title="Quản lý sân" action={data && (
        <button type="button" className="button button--primary" onClick={() => setEdit('new')}>Thêm sân</button>
      )}>
        {data && data.courts.length + ' sân · '}Mọi sân dùng chung bảng giá
      </AdminHeader>
      {loading && <LoadingState label="Đang tải danh sách sân…" />}
      {error != null && <LoadError error={error} what="danh sách sân" onRetry={reload} />}
      {notice && <FormMessage kind="success">{notice}</FormMessage>}
      {data && <div className="booking-table-wrap">
        <table className="booking-table" role="table" aria-label="Danh sách sân">
          <thead><tr role="row">
            {['Sân', 'Trạng thái', 'Khoảng giá', 'Lịch sắp tới', 'Thao tác'].map((label) => (
              <th key={label} scope="col" role="columnheader">{label}</th>
            ))}
          </tr></thead>
          <tbody>{data.courts.map((court) => (
            <tr key={court.id} role="row">
              <td role="cell" data-label="Sân"><strong>{court.name}</strong>{court.description && <small className="admin-cell-note">{court.description}</small>}</td>
              <td role="cell" data-label="Trạng thái"><span className={'admin-tag admin-tag--' + court.status}>
                {court.status === 'active' ? 'Hoạt động' : 'Tạm ngưng'}
              </span></td>
              <td role="cell" data-label="Khoảng giá">{range}/giờ</td>
              <td role="cell" data-label="Lịch sắp tới">{data.upcoming[court.id] ?? 0}</td>
              <td role="cell" data-label="Thao tác"><div className="admin-inline-actions">
                <button type="button" className="link-button" aria-label={'Sửa ' + court.name} onClick={() => setEdit(court)}>Sửa</button>
                <button type="button" className="link-button" onClick={() => setToggle(court)}>
                  {court.status === 'active' ? 'Tạm ngưng' : 'Mở lại'}
                </button>
              </div></td>
            </tr>
          ))}</tbody>
        </table>
        {!data.courts.length && <p className="admin-empty muted">Chưa có sân.</p>}
      </div>}
      {edit && <CourtForm court={edit === 'new' ? null : edit} onClose={() => setEdit(null)} onSaved={changed} />}
      {toggle && <CourtStatusDialog court={toggle} onClose={() => setToggle(null)} onSaved={changed} />}
    </section>
  )
}

function CourtForm({ court, onClose, onSaved }: {
  court: Court | null; onClose: () => void; onSaved: (message: string) => void
}) {
  const { getToken } = useAuth()
  const [name, setName] = useState(court?.name ?? '')
  const [description, setDescription] = useState(court?.description ?? '')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (pending || !name.trim()) return
    setPending(true)
    setError('')
    try {
      const saved = await saveCourt(court?.id ?? null, {
        name, description, status: court?.status ?? 'active',
      }, await getToken())
      onSaved((court ? 'Đã lưu ' : 'Đã thêm ') + saved.name + '.')
    } catch (failure) {
      setError(settingsMessage(failure))
    } finally {
      setPending(false)
    }
  }

  return (
    <Dialog open wide locked={pending} title={court ? 'Sửa ' + court.name : 'Thêm sân'} onClose={onClose}>
      <form className="admin-form" onSubmit={submit}>
        <TextField id="court-name" label="Tên sân" data-autofocus value={name} onChange={(e) => setName(e.target.value)}
          maxLength={50} required error={error || undefined} disabled={pending} />
        <TextAreaField id="court-description" label="Mô tả" value={description}
          onChange={(e) => setDescription(e.target.value)} maxLength={500} rows={3} disabled={pending} />
        <div className="booking-actions">
          <button type="button" className="button button--ghost" onClick={onClose} disabled={pending}>Hủy</button>
          <button type="submit" className="button button--primary" disabled={pending || !name.trim()}>Lưu thay đổi</button>
        </div>
      </form>
    </Dialog>
  )
}

function CourtStatusDialog({ court, onClose, onSaved }: {
  court: Court; onClose: () => void; onSaved: (message: string) => void
}) {
  const { getToken } = useAuth()
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const suspend = court.status === 'active'
  const action = suspend ? 'Tạm ngưng' : 'Mở lại'

  async function confirm() {
    if (pending) return
    setPending(true)
    setError('')
    try {
      await saveCourt(court.id, {
        name: court.name, description: court.description, status: suspend ? 'suspended' : 'active',
      }, await getToken())
      onSaved('Đã ' + action.toLowerCase() + ' ' + court.name + '.')
    } catch (failure) {
      setError(settingsMessage(failure))
    } finally {
      setPending(false)
    }
  }

  return (
    <Dialog open locked={pending} title={action + ' ' + court.name + '?'} onClose={onClose}>
      <p>{suspend
        ? 'Sân sẽ ngừng nhận lịch đặt và lượt giữ mới. Lịch đã xác nhận và lượt giữ còn hiệu lực vẫn được giữ.'
        : 'Sân sẽ nhận lịch mới ở các khung còn trống trong giờ mở cửa.'}</p>
      {error && <FormMessage kind="error">{error}</FormMessage>}
      <div className="booking-actions">
        <button type="button" className="button button--ghost" data-autofocus onClick={onClose} disabled={pending}>Quay lại</button>
        <button type="button" className={'button ' + (suspend ? 'button--danger' : 'button--primary')} disabled={pending} onClick={confirm}>{action}</button>
      </div>
    </Dialog>
  )
}

export function AdminHoursPage() {
  usePageTitle('Giờ mở cửa')
  const { data, error, loading, reload } = useSettings()
  if (data) return <HoursForm venue={data.venue} />
  return (
    <section>
      <AdminHeader title="Giờ mở cửa">Giờ Việt Nam (UTC+7) · Áp dụng cho mọi ngày, mọi sân</AdminHeader>
      {loading && <LoadingState label="Đang tải giờ mở cửa…" />}
      {error != null && <LoadError error={error} what="giờ mở cửa" onRetry={reload} />}
    </section>
  )
}

function HoursForm({ venue }: { venue: Venue }) {
  const { getToken } = useAuth()
  const [saved, setSaved] = useState(venue)
  const [opens, setOpens] = useState(venue.opening_time)
  const [closes, setCloses] = useState(venue.closing_time)
  const [pending, setPending] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState<unknown>(null)
  const conflicts = error instanceof ApiError ? error.fields.filter((field) => field.code === 'occupied_interval') : []

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (pending || opens >= closes) return
    setPending(true)
    setNotice('')
    setError(null)
    try {
      setSaved(await saveHours({ opening_time: opens, closing_time: closes }, await getToken()))
      setNotice('Đã lưu giờ mở cửa.')
    } catch (failure) {
      setError(failure)
    } finally {
      setPending(false)
    }
  }

  return (
    <form onSubmit={submit}>
      <AdminHeader title="Giờ mở cửa" action={
        <button className="button button--primary" type="submit" disabled={
          pending || opens >= closes || (opens === saved.opening_time && closes === saved.closing_time)
        }>Lưu thay đổi</button>
      }>Giờ Việt Nam (UTC+7) · Áp dụng cho mọi ngày, mọi sân</AdminHeader>
      {notice && <FormMessage kind="success">{notice}</FormMessage>}
      {conflicts.length ? <FormMessage kind="error">
        Giờ mở cửa mới ảnh hưởng đến các lượt đặt hoặc giữ sân sau.
        <ul>{conflicts.map((conflict, index) => <li key={index}>{conflict.message}</li>)}</ul>
      </FormMessage> : error != null && <FormMessage kind="error">{settingsMessage(error)}</FormMessage>}
      <div className="card admin-form admin-hours">
        <SelectField id="opening-time" label="Mở cửa" value={opens} disabled={pending}
          onChange={(e) => { setOpens(e.target.value); setError(null); setNotice('') }}>
          {HOURS.slice(0, -1).map((hour) => <option key={hour}>{hour}</option>)}
        </SelectField>
        <SelectField id="closing-time" label="Đóng cửa" value={closes} disabled={pending}
          error={opens >= closes ? 'Giờ đóng cửa phải sau giờ mở cửa.' : undefined}
          onChange={(e) => { setCloses(e.target.value); setError(null); setNotice('') }}>
          {HOURS.slice(1).map((hour) => <option key={hour}>{hour}</option>)}
        </SelectField>
      </div>
    </form>
  )
}

type PriceEdit = 'base' | 'new' | number

export function AdminPricesPage() {
  usePageTitle('Bảng giá')
  const { data, error, loading, reload } = useSettings()
  if (data) return <PricesTable initial={data.venue} />
  return (
    <section>
      <AdminHeader title="Bảng giá">Mọi sân dùng chung bảng giá</AdminHeader>
      {loading && <LoadingState label="Đang tải bảng giá…" />}
      {error != null && <LoadError error={error} what="bảng giá" onRetry={reload} />}
    </section>
  )
}

function PricesTable({ initial }: { initial: Venue }) {
  const [venue, setVenue] = useState(initial)
  const [edit, setEdit] = useState<PriceEdit | null>(null)
  const [removing, setRemoving] = useState(false)
  const [notice, setNotice] = useState('')
  return (
    <section>
      <AdminHeader title="Bảng giá" action={
        <button type="button" className="button button--primary" onClick={() => setEdit('new')}>Thêm mức giá</button>
      }>Mọi sân dùng chung bảng giá · Giá cao điểm áp dụng theo khung giờ</AdminHeader>
      {notice && <FormMessage kind="success">{notice}</FormMessage>}
      <div className="booking-table-wrap">
        <table className="booking-table" role="table" aria-label="Bảng giá sân">
          <thead><tr role="row">
            {['Quy tắc', 'Khung giờ', 'Giá (đ/giờ)', 'Thao tác'].map((label) => (
              <th key={label} scope="col" role="columnheader">{label}</th>
            ))}
          </tr></thead>
          <tbody>
            <tr role="row">
              <td role="cell" data-label="Quy tắc">Giá mặc định</td><td role="cell" data-label="Khung giờ">Các giờ còn lại</td>
              <td role="cell" data-label="Giá">{formatVnd(venue.base_price)}</td>
              <td role="cell" data-label="Thao tác"><button className="link-button" onClick={() => setEdit('base')}>Sửa giá mặc định</button></td>
            </tr>
            {venue.price_rules.map((rule, i) => (
              <tr role="row" key={rule.start}>
                <td role="cell" data-label="Quy tắc">Cao điểm</td>
                <td role="cell" data-label="Khung giờ">{rule.start}–{rule.end}</td>
                <td role="cell" data-label="Giá">{formatVnd(rule.price)}</td>
                <td role="cell" data-label="Thao tác"><div className="admin-inline-actions">
                  <button type="button" className="link-button" aria-label={'Sửa giá từ ' + rule.start} onClick={() => setEdit(i)}>Sửa</button>
                  <button type="button" className="link-button" aria-label={'Xóa giá từ ' + rule.start}
                    onClick={() => { setEdit(i); setRemoving(true) }}>Xóa</button>
                </div></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {edit !== null && <PriceDialog edit={edit} venue={venue} removing={removing}
        onClose={() => { setEdit(null); setRemoving(false) }}
        onSaved={(result) => { setVenue(result); setNotice('Đã lưu bảng giá.'); setEdit(null); setRemoving(false) }} />}
    </section>
  )
}

function PriceDialog({ edit, removing, venue, onClose, onSaved }: {
  edit: PriceEdit; removing: boolean; venue: Venue; onClose: () => void; onSaved: (venue: Venue) => void
}) {
  const { getToken } = useAuth()
  const rule = typeof edit === 'number' ? venue.price_rules[edit] : null
  const [start, setStart] = useState(rule?.start ?? venue.opening_time)
  const [end, setEnd] = useState(rule?.end ?? venue.closing_time)
  const [price, setPrice] = useState(String(rule?.price ?? venue.base_price))
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const isBase = edit === 'base'
  const valid = removing || (Number.isInteger(Number(price)) && Number(price) >= 1 && Number(price) <= MAX_PRICE && (isBase || start < end))

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (pending || !valid) return
    const remaining = venue.price_rules.filter((_, index) => index !== edit)
    const rules: PriceRule[] = isBase || removing ? remaining : [...remaining, { start, end, price: Number(price) }]
    setPending(true)
    setError('')
    try {
      onSaved(await savePrices({ base_price: isBase ? Number(price) : venue.base_price, price_rules: rules }, await getToken()))
    } catch (failure) {
      setError(settingsMessage(failure))
    } finally {
      setPending(false)
    }
  }

  const title = removing ? 'Xóa mức giá cao điểm?' : isBase ? 'Sửa giá mặc định' : edit === 'new' ? 'Thêm mức giá' : 'Sửa mức giá'
  return (
    <Dialog open locked={pending} title={title} onClose={onClose}>
      <form className="admin-form" onSubmit={submit}>
        {removing ? <p>Khung {rule?.start}–{rule?.end} sẽ trở về giá mặc định. Lịch đã xác nhận giữ nguyên giá.</p> : <>
          {!isBase && <div className="admin-form-grid">
            <SelectField id="price-start" label="Từ giờ" value={start} onChange={(e) => setStart(e.target.value)} disabled={pending}>
              {HOURS.map((hour) => <option key={hour}>{hour}</option>)}
            </SelectField>
            <SelectField id="price-end" label="Đến giờ" value={end} onChange={(e) => setEnd(e.target.value)} disabled={pending}
              error={end <= start ? 'Giờ kết thúc phải sau giờ bắt đầu.' : undefined}>
              {[...HOURS.slice(1), '24:00'].map((hour) => <option key={hour}>{hour}</option>)}
            </SelectField>
          </div>}
          <TextField id="slot-price" label="Giá (đ/giờ)" type="number" min={1} max={MAX_PRICE} step={1}
            value={price} onChange={(e) => setPrice(e.target.value)} required disabled={pending} />
        </>}
        {error && <FormMessage kind="error">{error}</FormMessage>}
        <div className="booking-actions">
          <button type="button" className="button button--ghost" onClick={onClose} disabled={pending}>Hủy</button>
          <button type="submit" className={'button ' + (removing ? 'button--danger' : 'button--primary')} disabled={!valid || pending}>
            {removing ? 'Xóa mức giá' : 'Lưu thay đổi'}
          </button>
        </div>
      </form>
    </Dialog>
  )
}
