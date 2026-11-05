// The board task that still has to fill each screen (frontend/README.md "화면 디자인"); shown in the header.
// A screen that already works end to end has no entry. upload: posting analysis before the session (F1-3),
// setup: persona sample lines (F6-2), practice: evaluation and feedback (F4-2). The camera preview and the face guide
// are wired (F10-2), and the gaze/posture rows of the feedback dialog and the report show the answer's vision (F10-3).
export const SCREEN_TASKS: Record<string, string> = {
  login: 'F7-1',
  upload: 'F1-3',
  setup: 'F6-2',
  practice: 'F4-2',
  'practice/feedback': 'F4-2',
  'practice/report': 'F4-2',
  'practice/done': 'F4-2',
  real: 'F5-2',
  finish: 'F5-2',
  report: 'F5-2',
  history: 'F7-2',
  improve: 'F7-2',
  errors: 'F4-2',
}
