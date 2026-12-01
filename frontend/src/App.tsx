import { Suspense, lazy } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { AppShell } from './components/AppShell'

const Landing = lazy(() => import('./pages/Landing'))
const Overview = lazy(() => import('./pages/Overview'))
const SequencePage = lazy(() => import('./pages/SequencePage'))
const TranscriptionPage = lazy(() => import('./pages/TranscriptionPage'))
const ORFPage = lazy(() => import('./pages/ORFPage'))
const ProteinPage = lazy(() => import('./pages/ProteinPage'))
const VariantsPage = lazy(() => import('./pages/VariantsPage'))
const MLPage = lazy(() => import('./pages/MLPage'))
const BenchmarkPage = lazy(() => import('./pages/BenchmarkPage'))
const ReportsPage = lazy(() => import('./pages/ReportsPage'))
const DocsPage = lazy(() => import('./pages/DocsPage'))

function PageLoader() {
  return (
    <div className="flex min-h-[60vh] items-center justify-center">
      <div className="flex flex-col items-center gap-3">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-cyan/25 border-t-cyan" />
        <span className="text-2xs uppercase tracking-widest text-ink-muted">Loading module</span>
      </div>
    </div>
  )
}

export default function App() {
  return (
    <Suspense fallback={<PageLoader />}>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route
          path="/workspace/*"
          element={
            <AppShell>
              <Suspense fallback={<PageLoader />}>
                <Routes>
                  <Route path="overview" element={<Overview />} />
                  <Route path="sequence" element={<SequencePage />} />
                  <Route path="transcription" element={<TranscriptionPage />} />
                  <Route path="orf" element={<ORFPage />} />
                  <Route path="protein" element={<ProteinPage />} />
                  <Route path="variants" element={<VariantsPage />} />
                  <Route path="ml" element={<MLPage />} />
                  <Route path="benchmark" element={<BenchmarkPage />} />
                  <Route path="reports" element={<ReportsPage />} />
                  <Route path="docs" element={<DocsPage />} />
                  <Route path="*" element={<Navigate to="/workspace/overview" replace />} />
                </Routes>
              </Suspense>
            </AppShell>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  )
}
