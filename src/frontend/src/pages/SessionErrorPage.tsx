import { useAuth } from '../auth/context'
import { usePageTitle } from '../lib/usePageTitle'

/** The session exists but the profile could not be loaded (network): offer a retry. */
export function SessionErrorPage() {
  const { retry, signOut } = useAuth()
  usePageTitle('Không tải được tài khoản')
  return (
    <section className="page page--narrow">
      <h1 className="page__title">Không tải được tài khoản</h1>
      <p role="alert">Không kết nối được máy chủ. Vui lòng kiểm tra mạng và thử lại.</p>
      <div className="button-row">
        <button type="button" className="button button--primary" onClick={retry}>
          Thử lại
        </button>
        <button type="button" className="button button--ghost" onClick={() => void signOut()}>
          Đăng xuất
        </button>
      </div>
    </section>
  )
}
