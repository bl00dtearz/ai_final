// A location's painted art (or the SVG fallback) plus rain, film grain and vignette.
import type { ReactNode } from 'react'
import { LocationArt, type Place } from './LocationArt'
import styles from './SceneBackground.module.css'

/** Places that have painted art in /assets/locations/<id>.jpg. The rest use the SVG art. */
const PAINTED = new Set<string>(['interrogation', 'control_room', 'vale_office', 'tape_archive', 'front_desk'])

export const hasPaintedArt = (place: string) => PAINTED.has(place)

/**
 * A 16:9 box that covers the screen like `object-fit: cover`. The art and the hotspot
 * markers both live in it, so markers (in %) stay on their objects at any window size.
 */
export function CoverFrame({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`${styles.cover} ${className}`}>{children}</div>
}

export function SceneBackground({
  dim = false,
  place = 'control_room',
  image,
}: {
  dim?: boolean
  place?: Place
  /** a painting that is not a case location (e.g. the title screen) */
  image?: string
}) {
  const painted = image !== undefined || hasPaintedArt(place)
  return (
    <div className={styles.root} data-dim={dim}>
      <CoverFrame>
        {painted ? (
          <img className={styles.painting} src={image ?? `/assets/locations/${place}.jpg`} alt="" draggable={false} />
        ) : (
          <div className={styles.svgArt}>
            <LocationArt place={place} />
          </div>
        )}
      </CoverFrame>
      <div className={styles.rain} />
      <div className={styles.grain} />
      <div className={styles.vignette} />
    </div>
  )
}
