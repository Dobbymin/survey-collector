import './index.css'
import './components/design'

// The first-page server HTML is already visible; preload the app and let it paint once.
const painted = window.__surveyPreviewPaint ?? Promise.resolve()
void Promise.race([painted, new Promise<void>(resolve => window.setTimeout(resolve, 60))])
  .then(() => import('./main')).catch(() => {
    const boot = document.querySelector<HTMLElement>('#root .survey-boot')
    const error = document.getElementById('survey-boot-error')
    if (boot && error) { boot.hidden = true; error.hidden = false }
  })
