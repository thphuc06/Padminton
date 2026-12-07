import { Link, NavLink, Outlet, useLocation } from 'react-router'

import { useApiHealth } from '../api/useApiHealth'
import { useAuth } from '../auth/context'
import { PATHS } from '../routes'
import { AccountMenu } from './AccountMenu'
import { HoldExpiryWarnings } from './HoldExpiryWarnings'
import { CalendarIcon, ClockIcon, CourtIcon, TagIcon } from './Icons'
import { NotificationBell } from './NotificationBell'

/**
 * `within`: deeper pages that belong to this item (G-02, P-03 and M-03 under "Sân", because they
 * are opened from a court; M-02 under "Kèo"; M-04 under "Kèo của tôi"). `except`: paths under
 * a `within` prefix that belong elsewhere.
 */
type NavItem = { to: string; label: string; end?: boolean; within?: string[]; except?: string[] }

const WAKING_BANNER_DELAY_S = 2

const PUBLIC_NAV: NavItem[] = [
  { to: PATHS.home, label: 'Sân', end: true, within: ['/courts/', '/bookings/', PATHS.newMatch] },
  { to: PATHS.matches, label: 'Kèo', end: true, within: [`${PATHS.matches}/`], except: [PATHS.newMatch] },
]

const PLAYER_NAV: NavItem[] = [
  ...PUBLIC_NAV,
  { to: PATHS.myBookings, label: 'Lịch đặt của tôi' },
  { to: PATHS.myMatches, label: 'Kèo của tôi', end: true, within: [`${PATHS.myMatches}/`] },
]

const ADMIN_NAV: NavItem[] = [
  { to: PATHS.admin, label: 'Quản lý sân', end: true },
  { to: PATHS.adminHours, label: 'Giờ mở cửa' },
  { to: PATHS.adminPrices, label: 'Bảng giá' },
  { to: PATHS.adminSchedule, label: 'Lịch sân' },
]

/** Shared frame of every screen: header (navigation, account), content, server status. */
export function Layout() {
  const { status, profile } = useAuth()
  const { pathname } = useLocation()
  const health = useApiHealth()
  const admin = profile?.role === 'admin'
  const nav = admin ? ADMIN_NAV : profile ? PLAYER_NAV : PUBLIC_NAV
  const icons = [CourtIcon, ClockIcon, TagIcon, CalendarIcon]

  return (
    <div className={admin ? 'app app--admin' : 'app'}>
      <a className="skip-link" href="#main">
        Bỏ qua đến nội dung chính
      </a>

      {/* NFR-09: while the free API wakes up, show a loading state instead of an error. Shown
          after 2 s only, so a warm server does not make the banner flash on every page load. */}
      {health.state === 'waking' && health.elapsedSeconds >= WAKING_BANNER_DELAY_S && (
        <div className="server-banner server-banner--waking">
          <span className="spinner" aria-hidden="true" />
          Đang khởi động máy chủ… Lần đầu sau một thời gian không dùng có thể mất đến 90 giây (
          {health.elapsedSeconds} giây).
        </div>
      )}
      {health.state === 'down' && (
        <div className="server-banner server-banner--down" role="alert">
          Không kết nối được máy chủ. Vui lòng tải lại trang sau ít phút.
        </div>
      )}

      <header className="site-header">
        <div className="site-header__inner">
          <Link to={admin ? PATHS.admin : PATHS.home} className="brand">
            <CourtIcon className="brand__icon" />
            <span>Padminton{admin && <small className="admin-brand-note">Quản trị</small>}</span>
          </Link>

          <nav className="main-nav" aria-label="Điều hướng chính">
            <ul>
              {nav.map((item, index) => {
                const Icon = icons[index]
                return (
                  <li key={item.to}>
                    {item.within?.some((prefix) => pathname.startsWith(prefix)) && !item.except?.includes(pathname) ? (
                      // A page inside this section: marked as the current location, not the page.
                      <Link to={item.to} className="main-nav__link" aria-current="location">
                        {item.label}
                      </Link>
                    ) : (
                      <NavLink to={item.to} end={item.end} className="main-nav__link">
                        {admin && <Icon className="admin-nav-icon" />}
                        {item.label}
                      </NavLink>
                    )}
                  </li>
                )
              })}
            </ul>
          </nav>

          <div className="site-header__account">
            {status === 'signed_in' && profile ? (
              <>
                <NotificationBell />
                <AccountMenu profile={profile} />
              </>
            ) : status === 'loading' ? null : (
              <>
                <Link to={PATHS.login} className="button button--text">
                  Đăng nhập
                </Link>
                <Link to={PATHS.register} className="button button--primary">
                  Đăng ký
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main id="main" className="site-main" tabIndex={-1}>
        <HoldExpiryWarnings />
        <Outlet />
      </main>

      <footer className="site-footer">
        <span>Padminton · Thanh toán tại sân, không thanh toán online</span>
        <span className={`server-status server-status--${health.state}`} role="status">
          <span className="server-status__dot" aria-hidden="true" />
          {health.state === 'up'
            ? 'Máy chủ đang hoạt động'
            : health.state === 'waking'
              ? 'Đang kết nối máy chủ…'
              : 'Mất kết nối máy chủ'}
        </span>
      </footer>
    </div>
  )
}
