const KEY = 'imready.token'
let memoryToken: string | null = null

// shortcut: random value treated as a logged-in token until F7-1 brings real login
export function getToken(): string {
  if (memoryToken) return memoryToken
  try {
    memoryToken = localStorage.getItem(KEY)
  } catch {
    // storage blocked (e.g. private mode): keep the token in memory only
  }
  if (!memoryToken) {
    memoryToken = crypto.randomUUID()
    try {
      localStorage.setItem(KEY, memoryToken)
    } catch {
      // same as above
    }
  }
  return memoryToken
}
