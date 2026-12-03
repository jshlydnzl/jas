import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { Link, Outlet, createBrowserRouter, isRouteErrorResponse, useRouteError } from 'react-router'
import { RouterProvider } from 'react-router/dom'
import { ApiError } from './applications/api'
import {
  ApplicationDetail, ApplicationForm, Applications,
  loadDetail, loadForm, loadList, submitApplication,
} from './applications/pages'
import './styles.css'

function Layout() {
  return <>
    <nav aria-label="Main navigation">
      <strong>JASID</strong>
      <Link to="/">Applications</Link>
      <Link to="/applications/new">Add application</Link>
    </nav>
    <main><Outlet /></main>
  </>
}

function ErrorPage() {
  const error = useRouteError()
  const message = error instanceof ApiError ? error.message
    : isRouteErrorResponse(error) && error.status === 404 ? 'Page not found.'
    : 'Could not load this page. Check that JASID is running and try again.'
  return <main>
    <h1>{message}</h1>
    <Link to="/">Back to applications</Link>
  </main>
}

const router = createBrowserRouter([{
  Component: Layout,
  ErrorBoundary: ErrorPage,
  HydrateFallback: () => <p role="status">Loading JASID…</p>,
  children: [
    { index: true, Component: Applications, loader: loadList },
    { path: 'applications/new', Component: ApplicationForm, loader: loadForm, action: submitApplication },
    { path: 'applications/:id', Component: ApplicationDetail, loader: loadDetail },
    { path: 'applications/:id/edit', Component: ApplicationForm, loader: loadForm, action: submitApplication },
  ],
}])

createRoot(document.getElementById('root')!).render(
  <StrictMode><RouterProvider router={router} /></StrictMode>,
)
