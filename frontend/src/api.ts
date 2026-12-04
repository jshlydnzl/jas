export class ApiError extends Error {
  constructor(public status: number, public detail: unknown) {
    super(typeof detail === 'string' ? detail : `JASID returned an error (${status}).`)
  }
}

export async function apiRequest(path: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(`/api${path}`, { ...init, cache: 'no-store' })
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new ApiError(response.status, error?.detail)
  }
  return response
}

export async function json<T>(path: string, init?: RequestInit): Promise<T> {
  return (await apiRequest(path, init)).json() as Promise<T>
}
