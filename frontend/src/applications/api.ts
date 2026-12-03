export const fields = [
  'company', 'role', 'applied_on', 'status', 'posting_url', 'job_ad', 'notes',
] as const

export type Field = typeof fields[number]
export type ApplicationInput = Record<Field, string>
export type ApplicationRecord = ApplicationInput & { id: number }
export type ApplicationSummary = Pick<ApplicationRecord, 'id' | 'company' | 'role' | 'applied_on' | 'status'>
export type FormConfig = {
  token: string
  today: string
  statuses: string[]
  limits: Record<Field, number>
}

export class ApiError extends Error {
  constructor(public status: number, public detail: unknown) {
    super(typeof detail === 'string' ? detail : `JASID returned an error (${status}).`)
  }
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, { ...init, cache: 'no-store' })
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new ApiError(response.status, error?.detail)
  }
  return response.json() as Promise<T>
}

export const search = (query: string, signal: AbortSignal) =>
  json<ApplicationSummary[]>(`/applications?${new URLSearchParams({ q: query })}`, { signal })

export const find = (id: string, signal: AbortSignal) =>
  json<ApplicationRecord>(`/applications/${encodeURIComponent(id)}`, { signal })

export const formConfig = (signal: AbortSignal) => json<FormConfig>('/form', { signal })

export const save = (values: ApplicationInput, token: string, id?: string) =>
  json<{ id: number }>(id ? `/applications/${encodeURIComponent(id)}` : '/applications', {
    method: id ? 'PUT' : 'POST',
    headers: { 'Content-Type': 'application/json', 'X-JASID-Form-Token': token },
    body: JSON.stringify(values),
  })
