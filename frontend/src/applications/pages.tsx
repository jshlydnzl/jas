import { useRef } from 'react'
import {
  Form, Link, data, redirect, useActionData, useLoaderData, useNavigation, useOutletContext,
  type ActionFunctionArgs, type LoaderFunctionArgs,
} from 'react-router'
import { ApiError } from '../api'
import { withVisiblePending } from '../feedback'
import {
  fields, find, formConfig, remove, save, search,
  type ApplicationInput, type Field,
} from './api'

export async function loadList({ request }: LoaderFunctionArgs) {
  const query = new URL(request.url).searchParams.get('q')?.trim() ?? ''
  return { query, records: await search(query, request.signal) }
}

export function loadDetail({ params, request }: LoaderFunctionArgs) {
  return find(params.id ?? '', request.signal)
}

export async function loadForm({ params, request }: LoaderFunctionArgs) {
  const [config, record] = await Promise.all([
    formConfig(request.signal),
    params.id ? find(params.id, request.signal) : null,
  ])
  return { config, record }
}

type FieldErrors = Partial<Record<Field, string>>

export async function submitApplication({ request, params }: ActionFunctionArgs) {
  const form = await request.formData()
  const values = Object.fromEntries(
    fields.map(field => [field, String(form.get(field) ?? '')]),
  ) as ApplicationInput
  try {
    const saved = await withVisiblePending(() => save(values, String(form.get('form_token') ?? ''), params.id))
    return redirect(`/applications/${saved.id}?notice=${params.id ? 'updated' : 'added'}`)
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return redirect('/login')
    const errors: FieldErrors = {}
    if (error instanceof ApiError && error.status === 422 && error.detail && typeof error.detail === 'object') {
      const detail = error.detail as Record<string, unknown>
      for (const field of fields) {
        const message = detail[field]
        if (typeof message === 'string') errors[field] = message
      }
    }
    return data({
      errors,
      message: Object.keys(errors).length
        ? 'Fix the marked fields and save again.'
        : error instanceof ApiError ? error.message : 'Could not reach JAS. Try saving again.',
    }, { status: error instanceof ApiError ? error.status : 503 })
  }
}

export async function deleteApplication({ request, params }: ActionFunctionArgs) {
  const form = await request.formData()
  try {
    await withVisiblePending(() => remove(
      params.id ?? '', String(form.get('form_token') ?? ''), String(form.get('revision') ?? ''),
    ))
    return redirect('/?notice=deleted')
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return redirect('/login')
    return data(
      { message: error instanceof ApiError ? error.message : 'Could not reach JAS. Check the application list before trying again.' },
      { status: error instanceof ApiError ? error.status : 503 },
    )
  }
}

export function Applications() {
  const { query, records } = useLoaderData<typeof loadList>()
  return <>
    <header className="page-heading">
      <div><p className="eyebrow">Job tracker</p><h1>Applications</h1>
        <p>Keep the original job ad handy for your next recruiter call.</p></div>
      <Link className="button primary" to="/applications/new">Add application</Link>
    </header>
    <section className="panel" aria-labelledby="list-title">
      <div className="panel-head">
        <h2 id="list-title">{query ? 'Search results' : 'Saved applications'}</h2>
        <span className="badge">{records.length} {records.length === 1 ? 'application' : 'applications'}</span>
      </div>
      <Form className="panel-body" method="get" action="/" key={query}>
        <label htmlFor="query">Search by company or role</label>
        <div className="search">
          <input id="query" name="q" type="search" defaultValue={query} placeholder="Company or job title" />
          <button type="submit">Search</button>
        </div>
      </Form>
      {records.length ? <ul className="records">
        {records.map(record => <li key={record.id}>
          <Link to={`/applications/${record.id}`}><strong>{record.company}</strong> — {record.role}</Link>
          <time dateTime={record.applied_on}>{record.applied_on}</time>
          <span className="badge">{record.status}</span>
        </li>)}
      </ul> : <div className="empty">
        {query ? <p>No applications match “{query}”. <Link to="/">Clear search</Link></p>
          : <p>No applications yet. <Link to="/applications/new">Add your first application</Link> to save a listing.</p>}
      </div>}
    </section>
  </>
}

export function ApplicationDetail() {
  const record = useLoaderData<typeof loadDetail>()
  const token = useOutletContext<string>()
  const result = useActionData<typeof deleteApplication>()
  const dialog = useRef<HTMLDialogElement>(null)
  const navigation = useNavigation()
  const deleting = navigation.state !== 'idle' && navigation.formData?.has('revision')
  return <>
    <header className="page-heading">
      <div><Link className="eyebrow" to="/">All applications</Link>
        <h1>{record.company} — {record.role}</h1></div>
      <div className="actions">
        <Link className="button" to={`/applications/${record.id}/edit`}>Edit application</Link>
        <button type="button" onClick={() => dialog.current?.showModal()}>Delete application</button>
      </div>
    </header>
    <dialog className="confirm-dialog" ref={dialog} aria-labelledby="delete-title"
      aria-describedby="delete-description" onCancel={event => { if (deleting) event.preventDefault() }}>
      <h2 id="delete-title">Are you sure you want to delete this application?</h2>
      <p id="delete-description">
        <strong>{record.company} — {record.role}</strong> and its saved job ad and notes will be
        removed from JAS. This cannot be undone.
      </p>
      {result && !deleting && <p className="feedback" role="alert">{result.message}</p>}
      <Form method="post" className="actions">
        <input type="hidden" name="form_token" value={token} />
        <input type="hidden" name="revision" value={record.revision} />
        <button type="button" onClick={() => dialog.current?.close()} disabled={deleting} autoFocus>Cancel</button>
        <button className="primary" type="submit" disabled={deleting} aria-busy={deleting}>
          {deleting ? 'Deleting…' : 'Delete application'}
        </button>
      </Form>
    </dialog>
    <div className="workspace-grid">
      <section className="panel" aria-labelledby="ad-title">
        <div className="panel-head"><h2 id="ad-title">Original job ad</h2></div>
        <div className="panel-body">
          {record.job_ad ? <div className="verbatim">{record.job_ad}</div> : <p>No job ad saved.</p>}
        </div>
      </section>
      <div className="stack">
        <section className="panel" aria-labelledby="details-title">
          <div className="panel-head"><h2 id="details-title">Application details</h2></div>
          <dl className="panel-body">
            <dt>Date applied</dt>
            <dd><time dateTime={record.applied_on}>{record.applied_on}</time></dd>
            <dt>Status</dt><dd>{record.status}</dd>
            {record.posting_url && <>
              <dt>Listing link</dt>
              <dd><a href={record.posting_url} rel="noreferrer">Open original listing</a></dd>
            </>}
          </dl>
        </section>
        <section className="panel" aria-labelledby="notes-title">
          <div className="panel-head"><h2 id="notes-title">Your notes</h2></div>
          <div className="panel-body">
            {record.notes ? <div className="verbatim">{record.notes}</div> : <p>No notes yet.</p>}
          </div>
        </section>
      </div>
    </div>
  </>
}

const primaryFields = [
  ['company', 'Company', 'text'],
  ['role', 'Role', 'text'],
  ['applied_on', 'Date applied', 'date'],
  ['status', 'Status', 'select'],
  ['posting_url', 'Listing link (optional)', 'url'],
] as const

export function ApplicationForm() {
  const { config, record } = useLoaderData<typeof loadForm>()
  const result = useActionData<typeof submitApplication>()
  const navigation = useNavigation()
  const saving = navigation.state !== 'idle' && navigation.formMethod?.toLowerCase() === 'post'
  const title = record ? 'Edit application' : 'Add application'
  const error = (field: Field) => {
    const message = result?.errors[field]
    return message && <span className="error" id={`${field}-error`}>{message}</span>
  }
  const attrs = (field: Field, hint?: string) => ({
    id: field,
    name: field,
    'aria-invalid': Boolean(result?.errors[field]) || undefined,
    'aria-describedby': [hint, result?.errors[field] && `${field}-error`].filter(Boolean).join(' ') || undefined,
  })

  return <>
    <header className="page-heading">
      <div><Link className="eyebrow" to="/">All applications</Link><h1>{title}</h1><p>Save the listing and track what happens next.</p></div>
    </header>
    {result && <p className="error" role="alert">{result.message}</p>}
    <Form className="panel panel-body record-form" method="post" key={record?.id ?? 'new'}>
      <input type="hidden" name="form_token" value={config.token} />
      {primaryFields.map(([field, label, type]) => <div
        className={field === 'posting_url' ? 'full-row' : undefined} key={field}
      >
        <label htmlFor={field}>{label}</label>
        {type === 'select'
          ? <select {...attrs(field)} defaultValue={record?.status ?? 'Applied'} required>
              {config.statuses.map(status => <option key={status}>{status}</option>)}
            </select>
          : <input {...attrs(field)} type={type} required={field !== 'posting_url'}
              maxLength={type === 'date' ? undefined : config.limits[field]}
              defaultValue={record?.[field] ?? (field === 'applied_on' ? config.today : '')} />}
        {error(field)}
      </div>)}
      <div className="full-row">
        <label htmlFor="job_ad">Original job ad (optional)</label>
        <span className="hint" id="job-ad-hint">Paste the whole listing, including responsibilities, qualifications, pay, and benefits if listed.</span>
        <textarea {...attrs('job_ad', 'job-ad-hint')} rows={12} maxLength={config.limits.job_ad}
          defaultValue={record?.job_ad} />
        {error('job_ad')}
      </div>
      <div className="full-row">
        <label htmlFor="notes">Your notes (optional)</label>
        <textarea {...attrs('notes')} rows={4} maxLength={config.limits.notes}
          defaultValue={record?.notes} />
        {error('notes')}
      </div>
      <div className="actions full-row">
        <button className="primary" type="submit" disabled={saving} aria-busy={saving}>
          {saving ? 'Saving…' : 'Save application'}
        </button>
        <Link to={record ? `/applications/${record.id}` : '/'}>Cancel</Link>
      </div>
    </Form>
  </>
}
