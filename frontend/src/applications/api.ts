import { apiRequest, json } from '../api'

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

export const search = (query: string, signal: AbortSignal) =>
  json<ApplicationSummary[]>(`/applications?${new URLSearchParams({ q: query })}`, { signal })

export async function find(id: string, signal: AbortSignal) {
  const response = await apiRequest(`/applications/${encodeURIComponent(id)}`, { signal })
  const record: ApplicationRecord = await response.json()
  return { ...record, revision: response.headers.get('ETag') ?? '' }
}

export const remove = (id: string, token: string, revision: string) =>
  apiRequest(`/applications/${encodeURIComponent(id)}`, {
    method: 'DELETE',
    headers: { 'If-Match': revision, 'X-JAS-Form-Token': token },
  })

export const formConfig = (signal: AbortSignal) => json<FormConfig>('/form', { signal })

export const save = (values: ApplicationInput, token: string, id?: string) =>
  json<{ id: number }>(id ? `/applications/${encodeURIComponent(id)}` : '/applications', {
    method: id ? 'PUT' : 'POST',
    headers: { 'Content-Type': 'application/json', 'X-JAS-Form-Token': token },
    body: JSON.stringify(values),
  })
