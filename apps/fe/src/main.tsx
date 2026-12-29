import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClientProvider } from '@tanstack/react-query'
import { HashRouter } from 'react-router-dom'
import { queryClient } from './lib/queryClient'
import { INITIAL_SURVEY_PARAMS, takeInitialSurveyPage } from './api/surveys'
import { surveysListKey } from './hooks/useSurveys'
import App from './App'
import './index.css'

const rootElement = document.getElementById('root')
if (!rootElement) throw new Error('root element not found')

// If the early response is already decoded, avoid a second React render of the loading list.
if (['', '#', '#/', '#/surveys', '#/surveys/', '#/dashboard'].includes(location.hash)) {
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
      <HashRouter>
        <App />
      </HashRouter>
    </QueryClientProvider>
  </StrictMode>,
)
