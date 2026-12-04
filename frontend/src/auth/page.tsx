import {
  Form, data, redirect, redirectDocument, useActionData, useLoaderData, useNavigation,
  type ActionFunctionArgs, type LoaderFunctionArgs,
} from 'react-router'
import { ApiError, apiRequest, json } from '../api'

type Session = {
  configured: boolean
  email: string | null
  redirect_uri: string
  form_token: string
}

const messages: Record<string, string> = {
  cancelled: 'Sign-in was cancelled. You can try again.',
  expired: 'This sign-in link has expired. Start again from JASID.',
  failed: 'Google sign-in could not be verified. Try again.',
  'not-owner': 'Choose the Google account configured for this workspace.',
}

function getSession(signal: AbortSignal) {
  return json<Session>('/auth', { signal })
}

export async function loadLogin({ request }: LoaderFunctionArgs) {
  const session = await getSession(request.signal)
  if (session.email) throw redirect('/')
  const result = new URL(request.url).searchParams.get('result') ?? ''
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
    headers: { 'X-JASID-Form-Token': String(form.get('form_token') ?? '') },
  }
}

export async function startLogin({ request }: ActionFunctionArgs) {
  try {
    const { authorization_url } = await json<{ authorization_url: string }>('/auth/login', await formRequest(request))
    return redirectDocument(authorization_url)
  } catch (error) {
    return data(
      { error: error instanceof ApiError ? error.message : 'Could not reach JASID. Try again.' },
      { status: error instanceof ApiError ? error.status : 503 },
    )
  }
}

export async function signOut({ request }: ActionFunctionArgs) {
  await apiRequest('/auth/logout', await formRequest(request))
  return redirect('/login')
}

export function LoginPage() {
  const { session, message } = useLoaderData<typeof loadLogin>()
  const result = useActionData<typeof startLogin>()
  const busy = useNavigation().state !== 'idle'
  return <main className="login-layout">
    <section className="login-cover" aria-label="About JASID">
      <div className="brand"><span className="brand-mark" aria-hidden="true">J</span> JASID</div>
      <div className="login-cover-copy">
        <p className="eyebrow">Your job search</p>
        <p>Every application.<br />One place.</p>
        <p>Save job ads, keep notes, and find the details when a recruiter calls.</p>
      </div>
      <p className="eyebrow">Local workspace</p>
    </section>
    <section className="login-panel" aria-labelledby="login-title">
      <div className="login-card">
        <p className="eyebrow">Your workspace</p>
        <h1 id="login-title">Sign in to JASID</h1>
        <p>Use your Google account to open your job tracker. JASID does not access your inbox.</p>
        {(result?.error || message) && <p className="feedback" role="alert">{result?.error || message}</p>}
        <Form method="post">
          <input type="hidden" name="form_token" value={session.form_token} />
          <button className="primary" type="submit" disabled={busy || !session.configured}>
            {busy ? 'Opening Google…' : 'Continue with Google'}
          </button>
        </Form>
        {!session.configured && <p className="setup-note">Google sign-in needs one-time setup. See “Set up Google sign-in” in the JASID README.</p>}
      </div>
    </section>
  </main>
}
