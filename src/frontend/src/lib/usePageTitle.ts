import { useEffect } from 'react'

/** Sets the document title of a screen: "<title> · Padminton" (WCAG 2.4.2 Page Titled). */
export function usePageTitle(title: string) {
  useEffect(() => {
    document.title = `${title} · Padminton`
  }, [title])
}
