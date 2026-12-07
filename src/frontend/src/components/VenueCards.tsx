import type { Venue } from '../api/courts'
import { formatVnd } from '../lib/format'
import { priceRows, slotUnit, venueAddress } from '../lib/venue'
import { ClockIcon, MapPinIcon, TagIcon } from './Icons'

/** "Giá theo giờ" of G-02: base and peak prices by time of day, the same for every court (FR-07). */
export function PriceCard({ venue }: { venue: Venue }) {
  return (
    <section className="card venue-card" aria-labelledby="price-card-title">
      <h2 id="price-card-title" className="card__title">
        Giá theo {slotUnit(venue)}
      </h2>
      <dl className="price-list">
        {priceRows(venue).map((row) => (
          <div key={`${row.kind}-${row.price}`} className="price-list__row">
            <dt>
              <span className="price-list__name">
                {row.kind === 'base' ? (
                  'Giờ thường'
                ) : (
                  <>
                    Cao điểm{' '}
                    <span className="badge badge--peak">
                      <TagIcon className="badge__icon" /> Cao điểm
                    </span>
                  </>
                )}
              </span>
              <span className="price-list__periods">{row.periods.join(', ')}</span>
            </dt>
            <dd>{formatVnd(row.price)}</dd>
          </div>
        ))}
      </dl>
      <p className="venue-card__note">
        Mọi sân cùng một bảng giá. Mỗi khung giờ tính theo giá của khung đó, không phụ thuộc số người.
        Thanh toán tại sân.
      </p>
    </section>
  )
}

/** "Giờ mở cửa" of G-02, with the address of the venue (FR-07, BR-02). */
export function HoursCard({ venue }: { venue: Venue }) {
  return (
    <section className="card venue-card" aria-labelledby="hours-card-title">
      <h2 id="hours-card-title" className="card__title">
        Giờ mở cửa
      </h2>
      <dl className="price-list">
        <div className="price-list__row">
          <dt>
            <span className="price-list__name">
              <ClockIcon className="inline-icon" /> Hằng ngày
            </span>
          </dt>
          <dd>
            {venue.opening_time} – {venue.closing_time}
          </dd>
        </div>
      </dl>
      <p className="venue-card__address">
        <MapPinIcon className="inline-icon" />
        <span>
          {venue.name} · {venueAddress(venue)}
        </span>
      </p>
    </section>
  )
}
