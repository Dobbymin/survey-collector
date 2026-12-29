import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter } from 'react-router-dom'
import { queryClient } from './lib/queryClient'
import { INITIAL_SURVEY_PARAMS, takeInitialSurveyPage } from './api/surveys'
import { surveysListKey } from './hooks/useSurveys'
import App from './App'
import './index.css'

const rootElement = document.getElementById('root')
if (!rootElement) throw new Error('root element not found')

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
