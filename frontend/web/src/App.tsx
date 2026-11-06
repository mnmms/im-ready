import { useEffect, useLayoutEffect, useRef } from 'react'
import VisionDebug from './components/VisionDebug'
import { useRoute } from './router'
import { SCREENS, SCREEN_NAMES } from './screens'
import Upload from './screens/Upload'
import { closeCamera } from './vision/camera'

// Screens are designed at 1440x900 (canvas "I'm Ready 화면"). On desktop the whole page is zoomed to fit the window,
// like the canvas "Fit" view, so wider or taller windows keep the same proportions instead of stretching the cards.
// Long pages (the final report) fit the width only and scroll. Narrow windows use the responsive layout.
const DESIGN_W = 1440
const DESIGN_H = 900
const FIT_MIN_WIDTH = 1024
const LONG_ROUTES = new Set(['report', 'practice/report'])
// Screens that show or keep the camera (preparation through the interview). Any other screen turns its light off,
// whatever way the person left: the header exit, skipping the last question, the browser's back button
const CAMERA_ROUTES = new Set(['prepare', 'prepare/speak', 'prepare/retry', 'prepare/face', 'prepare/routine', 'practice', 'practice/feedback', 'real'])

function useFitZoom(route: string) {
  useLayoutEffect(() => {
    const root = document.documentElement
    const apply = () => {
      const w = root.clientWidth // excludes the scrollbar so a long page does not overflow sideways
      const fit = w >= FIT_MIN_WIDTH
      root.classList.toggle('fit', fit)
      const zoom = LONG_ROUTES.has(route) ? w / DESIGN_W : Math.min(w / DESIGN_W, window.innerHeight / DESIGN_H)
      root.style.setProperty('--fit-zoom', String(zoom))
    }
    apply()
    window.addEventListener('resize', apply)
    return () => window.removeEventListener('resize', apply)
  }, [route])
}

export default function App() {
  const route = useRoute()
  const known = Object.hasOwn(SCREENS, route)
  const Screen = known ? SCREENS[route] : Upload
  const shown = useRef(route)
  useFitZoom(known ? route : 'upload')
  useEffect(() => {
    if (!CAMERA_ROUTES.has(route)) closeCamera()
  }, [route])
  useEffect(() => {
    document.title = `${SCREEN_NAMES[known ? route : 'upload']} · I'm Ready`
    if (shown.current === route) return // first load keeps the browser's default focus
    shown.current = route
    window.scrollTo(0, 0)
    document.querySelector<HTMLElement>('main h1')?.focus()
  }, [route, known])
  return (
    <>
      <Screen />
      <VisionDebug />
    </>
  )
}
