import type { Post } from '../api/posts'

/** "3 / 6 người · còn 3 chỗ": h + q of N = h + a, and r = a - q (BR-10). The bar only repeats
    the text. */
export function PlacesMeter({ post }: { post: Post }) {
  const joined = post.planned_total - post.remaining
  return (
    <div className="places">
      <p className="places__text">
        <strong>
          {joined} / {post.planned_total} người
        </strong>{' '}
        <span className="muted">{post.remaining > 0 ? `· còn ${post.remaining} chỗ` : '· đã đủ'}</span>
      </p>
      <div className="places__bar" aria-hidden="true">
        <span style={{ width: `${(joined / post.planned_total) * 100}%` }} />
      </div>
    </div>
  )
}
