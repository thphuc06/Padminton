import { Link } from 'react-router'

import type { Post } from '../api/posts'
import { closedReason } from '../lib/posts'
import { myMatchUrl } from '../routes'

/**
 * The side card of M-02. F07 decides what is offered: nothing once the post is Full or Closed
 * (UC-09 E1), the management page for the host. F08 replaces the last branch with the
 * join-request form (UC-10).
 */
export function JoinPanel({ post }: { post: Post }) {
  if (post.is_host) {
    return (
      <section className="card" aria-labelledby="join-title">
        <h2 id="join-title" className="card__title">
          Đây là kèo của bạn
        </h2>
        <p className="muted join-panel__text">Sửa kèo và xem yêu cầu tham gia ở trang quản lý.</p>
        <Link className="button button--primary button--block" to={myMatchUrl(post.id)}>
          Quản lý kèo
        </Link>
      </section>
    )
  }

  if (post.recruitment_status !== 'recruiting') {
    return (
      <section className="card" aria-labelledby="join-title">
        <h2 id="join-title" className="card__title">
          {post.recruitment_status === 'full' ? 'Kèo đã đủ người' : 'Kèo đã đóng'}
        </h2>
        <p className="muted join-panel__text">
          {post.recruitment_status === 'full' ? 'Kèo không nhận thêm yêu cầu tham gia.' : closedReason(post)}
        </p>
      </section>
    )
  }

  return (
    <section className="card placeholder" aria-labelledby="join-title">
      <h2 id="join-title" className="card__title">
        Xin vào kèo
      </h2>
      <p className="placeholder__tag">M-02 · F08</p>
      <p>Bạn sẽ gửi một yêu cầu cho cả nhóm; chủ kèo duyệt hoặc từ chối.</p>
      <p className="muted">Phần này đang được phát triển và sẽ có trong bản cập nhật tới.</p>
    </section>
  )
}
