import {
  Form, data, redirect, redirectDocument, useActionData, useLoaderData, useNavigation,
  type ActionFunctionArgs, type LoaderFunctionArgs,
} from 'react-router'
import { ApiError, apiRequest, json } from '../api'
import { SuccessNotice, withVisiblePending } from '../feedback'

type Session = {
  configured: boolean
  email: string | null
  redirect_uri: string
  form_token: string
}

const messages: Record<string, string> = {
  cancelled: 'Sign-in was cancelled. You can try again.',
  expired: 'This sign-in attempt is no longer valid. Click Continue with Google again in this browser.',
  failed: 'Google sign-in could not be verified. Try again.',
  'not-owner': 'Choose the Google account configured for this workspace.',
}

function getSession(signal: AbortSignal) {
  return json<Session>('/auth', { signal })
}

export async function loadLogin({ request }: LoaderFunctionArgs) {
  const url = new URL(request.url)
  // The browser's sign-in cookie and the Google callback must use the same host.
  if (url.hostname === 'localhost') {
    url.hostname = '127.0.0.1'
    throw redirectDocument(url.href)
  }
  const session = await getSession(request.signal)
  if (session.email) throw redirect('/')
  const result = url.searchParams.get('result') ?? ''
  return { session, message: Object.hasOwn(messages, result) ? messages[result] : '' }
}

export async function loadWorkspace({ request }: LoaderFunctionArgs) {
  const session = await getSession(request.signal)
  if (!session.email) throw redirect('/login')
  return { email: session.email, token: session.form_token }
}

async function formRequest(request: Request) {
  const form = await request.formData()
  return {
    method: 'POST',
    headers: { 'X-JAS-Form-Token': String(form.get('form_token') ?? '') },
  }
}

export async function startLogin({ request }: ActionFunctionArgs) {
  try {
    const init = await formRequest(request)
    const { authorization_url } = await withVisiblePending(() => json<{ authorization_url: string }>('/auth/login', init))
    return redirectDocument(authorization_url)
  } catch (error) {
    return data(
      { error: error instanceof ApiError ? error.message : 'Could not reach JAS. Try again.' },
      { status: error instanceof ApiError ? error.status : 503 },
    )
  }
}

export async function signOut({ request }: ActionFunctionArgs) {
  const init = await formRequest(request)
  await withVisiblePending(() => apiRequest('/auth/logout', init))
  return redirect('/login?notice=signed-out')
}

export function LoginPage() {
  const { session, message } = useLoaderData<typeof loadLogin>()
  const result = useActionData<typeof startLogin>()
  const navigation = useNavigation()
  const busy = navigation.state !== 'idle' && navigation.formMethod?.toLowerCase() === 'post'
  return <main className="login-layout">
    <section className="login-cover" aria-label="About JAS">
      <div className="brand"><span className="brand-mark" aria-hidden="true">J</span> JAS</div>
      <div className="login-cover-copy">
        <p className="eyebrow">Job Application Stash</p>
        <p>Every application.<br />One place.</p>
        <p>Save job ads, keep notes, and find the details when a recruiter calls.</p>
      </div>
      <p className="eyebrow">Local workspace</p>
    </section>
    <section className="login-panel" aria-labelledby="login-title">
      <div className="login-card">
        <p className="eyebrow">Your workspace</p>
        <h1 id="login-title">Sign in to JAS</h1>
        <p>Use your Google account to open your job tracker. JAS does not access your inbox.</p>
        {(result?.error || message) && <p className="feedback" role="alert">{result?.error || message}</p>}
        <Form method="post">
          <input type="hidden" name="form_token" value={session.form_token} />
          <button className="primary" type="submit" disabled={busy || !session.configured} aria-busy={busy}>
            {busy ? 'Opening Google…' : 'Continue with Google'}
          </button>
        </Form>
        {!session.configured && <p className="setup-note">Google sign-in is not available yet. Contact the workspace owner.</p>}
      </div>
    </section>
    <SuccessNotice />
  </main>
}
