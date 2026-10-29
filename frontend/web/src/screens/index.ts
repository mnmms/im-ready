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
import PrepareFace from './PrepareFace'
import QuestionReport from './QuestionReport'
import Real from './Real'
import Report from './Report'
import Routine from './Routine'
import Setup from './Setup'
import SpeakRetry from './SpeakRetry'
import SpeakTest from './SpeakTest'
import Upload from './Upload'

// Screen order follows docs/mvp-screen-flow; the layout is static, each screen marks what to wire with TODO(<task id>)
export const SCREENS: Record<string, ComponentType> = {
  login: Login,
  upload: Upload,
  setup: Setup,
  prepare: Prepare,
  'prepare/speak': SpeakTest,
  'prepare/retry': SpeakRetry,
  'prepare/face': PrepareFace,
  'prepare/routine': Routine,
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

// Used for document.title on route change (App.tsx)
export const SCREEN_NAMES: Record<string, string> = {
  login: '로그인',
  upload: '서류 업로드',
  setup: '면접 설정',
  prepare: '환경 체크',
  'prepare/speak': '문장 읽기',
  'prepare/retry': '다시 시도 안내',
  'prepare/face': '정면 맞추기',
  'prepare/routine': '면접 준비 중',
  practice: '연습',
  'practice/feedback': '즉시 피드백',
  'practice/report': '질문 리포트',
  'practice/done': '연습 마침',
  real: '실전',
  finish: '면접 종료',
  report: '종합 리포트',
  history: '면접 기록',
  improve: '개선 결과',
  errors: '예외 상태',
}
