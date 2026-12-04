import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Form, Link, Navigate, Outlet, createBrowserRouter, isRouteErrorResponse,
  useLoaderData, useLocation, useNavigation, useRouteError,
} from 'react-router'
import { RouterProvider } from 'react-router/dom'
import { ApiError } from './api'
import {
  ApplicationDetail, ApplicationForm, Applications,
  deleteApplication, loadDetail, loadForm, loadList, submitApplication,
} from './applications/pages'
import { LoginPage, loadLogin, loadWorkspace, signOut, startLogin } from './auth/page'
import { SuccessNotice } from './feedback'
import './styles.css'

function Layout() {
  const { email, token } = useLoaderData<typeof loadWorkspace>()
  const { pathname } = useLocation()
  const navigation = useNavigation()
  const signingOut = navigation.state !== 'idle' && navigation.formAction === '/logout'
  return <div className="app-shell">
    <a className="skip-link button" href="#workspace-content">Skip to content</a>
    <header className="app-header">
      <Link to="/" className="brand"><span className="brand-mark" aria-hidden="true">J</span> JAS</Link>
      <Form className="session-controls" method="post" action="/logout">
        <input type="hidden" name="form_token" value={token} />
        <span className="session-email">{email}</span>
        <button type="submit" disabled={signingOut} aria-busy={signingOut}>
          {signingOut ? 'Signing out…' : 'Sign out'}
        </button>
      </Form>
    </header>
    <nav className="app-nav" aria-label="Main navigation">
      <p className="eyebrow">Workspace</p>
      <Link to="/" aria-current={pathname !== '/applications/new' ? 'location' : undefined}>
        <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="7" width="16" height="13" rx="2" /><path d="M9 7V4h6v3M4 12h16" /></svg>
        Applications
      </Link>
      <Link to="/applications/new" aria-current={pathname === '/applications/new' ? 'page' : undefined}>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14" /></svg>
        New application
      </Link>
    </nav>
    <main className="app-main" id="workspace-content" tabIndex={-1}><Outlet context={token} /></main>
    <SuccessNotice />
  </div>
}

function ErrorPage() {
  const error = useRouteError()
  if (error instanceof ApiError && error.status === 401) return <Navigate to="/login" replace />
  const message = error instanceof ApiError ? error.message
    : isRouteErrorResponse(error) && error.status === 404 ? 'Page not found.'
    : 'Could not load this page. Check that JAS is running and try again.'
  return <main className="app-main">
    <h1>{message}</h1>
    <Link to="/">Back to applications</Link>
  </main>
}

const router = createBrowserRouter([
  {
    path: '/login', Component: LoginPage, loader: loadLogin, action: startLogin,
    ErrorBoundary: ErrorPage,
    HydrateFallback: () => <p className="app-main" role="status">Loading JAS…</p>,
  },
  { path: '/logout', action: signOut, ErrorBoundary: ErrorPage },
  {
    Component: Layout,
    loader: loadWorkspace,
    ErrorBoundary: ErrorPage,
    HydrateFallback: () => <p className="app-main" role="status">Loading JAS…</p>,
    children: [
      { index: true, Component: Applications, loader: loadList },
      { path: 'applications/new', Component: ApplicationForm, loader: loadForm, action: submitApplication },
      { path: 'applications/:id', Component: ApplicationDetail, loader: loadDetail, action: deleteApplication },
      { path: 'applications/:id/edit', Component: ApplicationForm, loader: loadForm, action: submitApplication },
    ],
  },
])

createRoot(document.getElementById('root')!).render(
  <StrictMode><RouterProvider router={router} /></StrictMode>,
)
