import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'
import { AdminApplyProvider } from './components/AdminApplyModal'
import { CookieConsentProvider } from './components/CookieConsent'
import { ThemeProvider } from './components/ThemeProvider'
import DownloadPage from './pages/Download'
import Home from './pages/Home'
import Policy from './pages/Policy'
import Unsubscribe from './pages/Unsubscribe'
import Layout, { Mascot, POLICY_ROUTES } from './site/Layout'

function NotFound() {
  return (
    <div className="mx-auto max-w-md px-4 py-24 text-center animate-fade-up">
      <Mascot className="mx-auto h-24 w-24" />
      <h1 className="mt-4 text-2xl font-bold text-ink">Няма такава страница</h1>
      <Link
        to="/"
        className="mt-4 inline-block text-sm font-medium text-sage underline underline-offset-4 hover:text-sage-dark"
      >
        Към началото
      </Link>
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <ThemeProvider>
        <CookieConsentProvider>
          <AdminApplyProvider>
            <Routes>
              <Route element={<Layout />}>
                <Route index element={<Home />} />
                <Route path="/download" element={<DownloadPage />} />
                {POLICY_ROUTES.map(([path, , id]) => (
                  <Route key={path} path={path} element={<Policy id={id} />} />
                ))}
                <Route path="/unsubscribe" element={<Unsubscribe />} />
                <Route path="*" element={<NotFound />} />
              </Route>
            </Routes>
          </AdminApplyProvider>
        </CookieConsentProvider>
      </ThemeProvider>
    </BrowserRouter>
  )
}
