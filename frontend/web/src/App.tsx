import { useRoute } from './router'
import { SCREENS } from './screens'
import Upload from './screens/Upload'

export default function App() {
  const Screen = SCREENS[useRoute()] ?? Upload
  return <Screen />
}
