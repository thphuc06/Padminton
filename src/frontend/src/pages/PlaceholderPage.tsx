import { usePageTitle } from '../lib/usePageTitle'

/**
 * A screen of a feature that is not merged yet. It keeps the navigation and routes of the
 * whole app in place, so each feature only replaces its own page (PA3 Section 6.1).
 */
export function PlaceholderPage({
  title,
  screen,
  feature,
  description,
}: {
  title: string
  screen: string
  feature: string
  description: string
}) {
  usePageTitle(title)
  return (
    <section className="page">
      <h1 className="page__title">{title}</h1>
      <div className="placeholder card">
        <p className="placeholder__tag">
          {screen} · {feature}
        </p>
        <p>{description}</p>
        <p className="muted">Màn hình này đang được phát triển và sẽ có trong bản cập nhật tới.</p>
      </div>
    </section>
  )
}
