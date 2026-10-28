import type { ComponentType } from 'react'
import Errors from './Errors'
import Finish from './Finish'
import History from './History'
import Improve from './Improve'
import Login from './Login'
import Practice from './Practice'
import PracticeDone from './PracticeDone'
import PracticeFeedback from './PracticeFeedback'
import Prepare from './Prepare'
import QuestionReport from './QuestionReport'
import Real from './Real'
import Report from './Report'
import Setup from './Setup'
import Upload from './Upload'

// Screen order follows docs/mvp-screen-flow; the layout is static, each screen marks what to wire with TODO(<task id>)
export const SCREENS: Record<string, ComponentType> = {
  login: Login,
  upload: Upload,
  setup: Setup,
  prepare: Prepare,
  practice: Practice,
  'practice/feedback': PracticeFeedback,
  'practice/report': QuestionReport,
  'practice/done': PracticeDone,
  real: Real,
  finish: Finish,
  report: Report,
  history: History,
  improve: Improve,
  errors: Errors,
}
