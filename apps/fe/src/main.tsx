import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter } from 'react-router-dom'
import { queryClient } from './lib/queryClient'
import { INITIAL_SURVEY_PARAMS, takeInitialSurveyPage } from './api/surveys'
import { surveysListKey } from './hooks/useSurveys'
import App from './App'

window.__surveyAppStarted = true

function mountApp() {
  const rootElement = document.getElementById('root')
  if (!rootElement) throw new Error('root element not found')

  const focused = document.activeElement
  const preserveFocus = focused instanceof HTMLAnchorElement && rootElement.contains(focused) && rootElement.querySelector('.survey-initial-preview')
    ? { href: focused.getAttribute('href'), label: focused.getAttribute('aria-label'), text: focused.textContent }
    : null
  if (preserveFocus) {
    const observer = new MutationObserver(() => {
      if (rootElement.querySelector('.survey-initial-preview')) return
      observer.disconnect()
      if (document.activeElement !== document.body) return
      const matching = Array.from(rootElement.querySelectorAll('a')).find(link =>
        link.getAttribute('href') === preserveFocus.href && link.getAttribute('aria-label') === preserveFocus.label && link.textContent === preserveFocus.text)
      matching?.focus({ preventScroll: true })
    })
    observer.observe(rootElement, { subtree: true, childList: true })
    window.setTimeout(() => observer.disconnect(), 2000)
  }

  // If the early response is already decoded, avoid a second React render of the loading list.
  if (['/', '/surveys', '/surveys/', '/dashboard', '/dashboard/'].includes(location.pathname)) {
    const initial = takeInitialSurveyPage()
    if (initial) {
      queryClient.setQueryData(surveysListKey(INITIAL_SURVEY_PARAMS), {
        pages: [initial.data], pageParams: [1],
      }, { updatedAt: initial.updatedAt })
    }
  }

  createRoot(rootElement).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </QueryClientProvider>
    </StrictMode>,
  )
}

if (window.__surveyPreviewPaint) {
  void Promise.race([window.__surveyPreviewPaint, new Promise<void>(resolve => window.setTimeout(resolve, 80))]).then(mountApp)
} else {
  mountApp()
}
