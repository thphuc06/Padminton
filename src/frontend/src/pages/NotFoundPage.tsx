import { Link } from 'react-router'

import { PATHS } from '../routes'
import { usePageTitle } from '../lib/usePageTitle'

export function NotFoundPage() {
  usePageTitle('Không tìm thấy trang')
  return (
    <section className="page page--narrow">
      <h1 className="page__title">Không tìm thấy trang</h1>
      <p>Đường dẫn này không tồn tại hoặc đã thay đổi.</p>
      <Link className="button button--primary" to={PATHS.home}>
        Xem danh sách sân
      </Link>
    </section>
  )
}
