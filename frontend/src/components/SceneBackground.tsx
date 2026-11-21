// A location's art plus the rain, CRT scanline and vignette overlays.
import { LocationArt, type Place } from './LocationArt'
import styles from './SceneBackground.module.css'

export function SceneBackground({ dim = false, place = 'control_room' }: { dim?: boolean; place?: Place }) {
  return (
    <div className={styles.root} data-dim={dim}>
      <div className={styles.room}>
        <LocationArt place={place} />
      </div>
      <div className={styles.rain} />
      <div className={styles.scanlines} />
      <div className={styles.vignette} />
    </div>
  )
}
