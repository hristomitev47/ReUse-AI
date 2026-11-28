import '@fontsource-variable/inter'
import '@fontsource-variable/plus-jakarta-sans'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'
import './index.css'
import Home from './pages/Home'
import Policy from './pages/Policy'
import Unsubscribe from './pages/Unsubscribe'
import Layout, { Mascot, POLICY_ROUTES } from './site/Layout'

function NotFound() {
  return (
    <div className="px-4 py-24 text-center">
      <Mascot className="mx-auto h-28 w-28" />
      <h1 className="mt-4 text-2xl font-extrabold">Няма такава страница</h1>
      <Link to="/" className="mt-3 inline-block font-semibold text-sage underline">Към началото</Link>
    </div>
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Home />} />
          {POLICY_ROUTES.map(([path, , id]) => <Route key={path} path={path} element={<Policy id={id} />} />)}
          <Route path="/unsubscribe" element={<Unsubscribe />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </StrictMode>,
)
