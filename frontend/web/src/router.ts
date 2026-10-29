import { useSyncExternalStore } from 'react'

// Hash routing keeps the screens linkable without a router dependency (shortcut: no params or guards, swap for react-router when F1-5/F7 need them)
const subscribe = (cb: () => void) => {
  window.addEventListener('hashchange', cb)
  return () => window.removeEventListener('hashchange', cb)
}

export const useRoute = () =>
  useSyncExternalStore(subscribe, () => location.hash.replace(/^#\/?/, '') || 'upload')

export const to = (route: string) => `#/${route}`
