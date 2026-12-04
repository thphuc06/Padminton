import { Link } from 'react-router'

import { useAuth } from '../auth/context'
import { homeFor } from '../routes'
import { usePageTitle } from '../lib/usePageTitle'

/** Shown when a signed-in user opens a screen of another role (FR-05, NFR-11). */
export function ForbiddenPage() {
  const { profile } = useAuth()
  usePageTitle('Không có quyền truy cập')
  return (
    <section className="page page--narrow">
      <h1 className="page__title">Không có quyền truy cập</h1>
      <p>Tài khoản của bạn không được phép mở trang này.</p>
      <Link className="button button--primary" to={profile ? homeFor(profile.role) : '/'}>
        Về trang chính
      </Link>
    </section>
  )
}
