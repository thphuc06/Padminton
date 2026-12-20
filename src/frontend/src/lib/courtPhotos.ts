// Court photos taken by the team, in public/court-photos/: card/<n>.webp (2:1, G-01) and
// hero/<n>.webp (3:1, G-02). A court gets the photo of the number at the end of its name
// ("Sân 3" → 3), so the list and the details page always show the same photo. A court
// without a matching photo keeps the drawn court icon.

const COURT_PHOTO_COUNT = 12

export type CourtPhoto = { card: string; hero: string }

export function courtPhoto(name: string): CourtPhoto | null {
  const match = /(\d+)\s*$/.exec(name)
  if (!match) return null
  const number = Number(match[1])
  if (!Number.isInteger(number) || number < 1 || number > COURT_PHOTO_COUNT) return null
  const base = `${import.meta.env.BASE_URL}court-photos`
  return { card: `${base}/card/${number}.webp`, hero: `${base}/hero/${number}.webp` }
}
