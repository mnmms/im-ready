import { useEffect, useRef } from 'react'
import { useRoute } from './router'
import { SCREENS, SCREEN_NAMES } from './screens'
import Upload from './screens/Upload'

export default function App() {
  const route = useRoute()
  const known = Object.hasOwn(SCREENS, route)
  const Screen = known ? SCREENS[route] : Upload
  const shown = useRef(route)
  useEffect(() => {
    document.title = `${SCREEN_NAMES[known ? route : 'upload']} · I'm Ready`
    if (shown.current === route) return // first load keeps the browser's default focus
    shown.current = route
    window.scrollTo(0, 0)
    document.querySelector<HTMLElement>('main h1')?.focus()
  }, [route, known])
  return <Screen />
}
