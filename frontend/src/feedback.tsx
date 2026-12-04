import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router'

const messages: Record<string, string> = {
  added: 'Application added successfully.',
  updated: 'Application updated successfully.',
  deleted: 'Application deleted.',
  'signed-in': 'Signed in successfully.',
  'signed-out': 'Signed out successfully.',
}

export async function withVisiblePending<T>(operation: () => Promise<T>): Promise<T> {
  const minimum = new Promise<void>(resolve => window.setTimeout(resolve, 400))
  try {
    return await operation()
  } finally {
    await minimum
  }
}

export function SuccessNotice() {
  const [params, setParams] = useSearchParams()
  const [notice, setNotice] = useState<{ text: string }>()
  const key = params.get('notice') ?? ''

  useEffect(() => {
    if (!Object.hasOwn(messages, key)) return
    setNotice({ text: messages[key] })
    setParams(current => {
      const next = new URLSearchParams(current)
      next.delete('notice')
      return next
    }, { replace: true, preventScrollReset: true })
  }, [key, setParams])

  useEffect(() => {
    if (!notice) return
    const timeout = window.setTimeout(() => setNotice(undefined), 3500)
    return () => window.clearTimeout(timeout)
  }, [notice])

  return <div className="notice-region" role="status" aria-atomic="true">
    {notice && <p className="success-notice">{notice.text}</p>}
  </div>
}
