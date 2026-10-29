import type { Mode } from './api/types'

const KEY = 'imready.mode'
let memoryMode: Mode | null = null

// The interview mode chosen on the setup screen; the end of the preparation steps opens practice or real with it.
// shortcut: kept in sessionStorage until F1-5 carries the choice into POST /sessions
export function getMode(): Mode {
  if (memoryMode) return memoryMode
  try {
    const stored = sessionStorage.getItem(KEY)
    if (stored === 'practice' || stored === 'real') memoryMode = stored
  } catch {
    // storage blocked (e.g. private mode): keep the choice in memory only
  }
  return memoryMode ?? 'practice'
}

export function setMode(mode: Mode) {
  memoryMode = mode
  try {
    sessionStorage.setItem(KEY, mode)
  } catch {
    // same as above
  }
}
