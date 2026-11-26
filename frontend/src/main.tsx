import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import { DemonstrationProvider } from './Demonstrations'
import './styles.css'
import './groups.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <DemonstrationProvider><App /></DemonstrationProvider>
  </StrictMode>,
)
