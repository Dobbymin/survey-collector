import type { ReactNode } from 'react'

interface SafeLinkProps {
  url: string | null
  children: ReactNode
  className?: string
}

// 외부 링크는 http/https만 허용하고 noopener noreferrer를 강제한다.
export function SafeLink({ url, children, className }: SafeLinkProps) {
  if (!url) return null

  try {
    const parsed = new URL(url)
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return null

    return (
      <a href={parsed.href} target="_blank" rel="noopener noreferrer" className={className}>
        {children}
      </a>
    )
  } catch {
    return null
  }
}
