import { useEffect, useId, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from 'react'
import { Link, useLocation, useNavigate, useNavigationType } from 'react-router'

import type { Profile } from '../api/accounts'
import { useAuth } from '../auth/context'
import { initials } from '../lib/format'
import { PATHS } from '../routes'
import { BellIcon, CalendarIcon, ChevronDownIcon, CourtIcon, LogOutIcon, UserIcon } from './Icons'

function menuItems(panel: HTMLElement | null): HTMLElement[] {
  return Array.from(panel?.querySelectorAll<HTMLElement>('.account-menu__item') ?? [])
}

/**
 * P-05 Account menu (UC-03), keyboard support of the WAI-ARIA menu-button pattern:
 * - Enter/Space on the button opens the menu and moves focus to the first item;
 * - Arrow Up/Down, Home and End move between the items (also in Safari, where Tab skips links
 *   by default), Tab leaves the menu in document order;
 * - Escape closes the menu and returns focus to the button; navigating closes it too.
 */
export function AccountMenu({ profile }: { profile: Profile }) {
  const { signOut } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const navigationType = useNavigationType()
  const here = location.pathname + location.search
  const [open, setOpen] = useState(false)
  const [openedAt, setOpenedAt] = useState({ key: location.key, here })
  const [focusFirstItem, setFocusFirstItem] = useState(false)
  const rootRef = useRef<HTMLDivElement>(null)
  const buttonRef = useRef<HTMLButtonElement>(null)
  const panelRef = useRef<HTMLDivElement>(null)
  const menuId = useId()

  // Close the menu when the user navigates (derived from the location, no effect needed). A
  // page that only replaces its own history state (M-04 and P-04 drop a one-time notice right
  // after loading) is not a navigation: closing then would swallow a click on the menu.
  if (open && openedAt.key !== location.key) {
    if (navigationType === 'REPLACE' && openedAt.here === here) setOpenedAt({ key: location.key, here })
    else setOpen(false)
  }

  useEffect(() => {
    // Runs after the panel is visible: a keyboard user lands on the first item.
    if (open && focusFirstItem) menuItems(panelRef.current)[0]?.focus()
  }, [open, focusFirstItem])

  function handlePanelKeyDown(event: ReactKeyboardEvent<HTMLDivElement>) {
    const list = menuItems(panelRef.current)
    if (list.length === 0) return
    const index = list.indexOf(document.activeElement as HTMLElement)
    const target = {
      ArrowDown: list[(index + 1) % list.length],
      ArrowUp: list[(index - 1 + list.length) % list.length],
      Home: list[0],
      End: list[list.length - 1],
    }[event.key]
    if (target) {
      event.preventDefault()
      target.focus()
    }
  }

  useEffect(() => {
    if (!open) return
    function onPointerDown(event: PointerEvent) {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false)
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setOpen(false)
        buttonRef.current?.focus()
      }
    }
    document.addEventListener('pointerdown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('pointerdown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [open])

  async function handleSignOut() {
    setOpen(false)
    await signOut()
    navigate(PATHS.home, { replace: true }) // UC-03 step 3: back to a public page
  }

  const isPlayer = profile.role === 'player'

  return (
    <div className="account-menu" ref={rootRef}>
      <button
        ref={buttonRef}
        type="button"
        className="account-menu__button"
        aria-expanded={open}
        aria-controls={menuId}
        onClick={(event) => {
          setOpenedAt({ key: location.key, here })
          // detail is 0 when Enter or Space "clicked" the button: move focus into the menu.
          setFocusFirstItem(event.detail === 0)
          setOpen((value) => !value)
        }}
      >
        <span className="avatar" aria-hidden="true">
          {initials(profile.display_name)}
        </span>
        <span className="account-menu__name">{profile.display_name}</span>
        <span className="visually-hidden">: mở menu tài khoản</span>
        <ChevronDownIcon className="account-menu__chevron" />
      </button>

      <div
        id={menuId}
        ref={panelRef}
        className="account-menu__panel"
        hidden={!open}
        onKeyDown={handlePanelKeyDown}
      >
        <div className="account-menu__who">
          <strong>{profile.display_name}</strong>
          <span>{profile.email}</span>
          {!isPlayer && <span className="badge">Quản trị viên</span>}
        </div>
        <ul className="account-menu__list">
          {isPlayer && (
            <>
              <li>
                <Link to={PATHS.profile} className="account-menu__item" onClick={() => setOpen(false)}>
                  <UserIcon /> Hồ sơ
                </Link>
              </li>
              <li>
                <Link to={PATHS.myBookings} className="account-menu__item" onClick={() => setOpen(false)}>
                  <CalendarIcon /> Lịch đặt của tôi
                </Link>
              </li>
              <li>
                <Link to={PATHS.myMatches} className="account-menu__item" onClick={() => setOpen(false)}>
                  <CourtIcon /> Kèo của tôi
                </Link>
              </li>
              <li>
                <Link to={PATHS.notifications} className="account-menu__item" onClick={() => setOpen(false)}>
                  <BellIcon /> Thông báo
                </Link>
              </li>
            </>
          )}
          <li>
            <button type="button" className="account-menu__item" onClick={() => void handleSignOut()}>
              <LogOutIcon /> Đăng xuất
            </button>
          </li>
        </ul>
      </div>
    </div>
  )
}
