import type { ComponentPropsWithoutRef, ReactNode } from 'react'

interface SafeLinkProps extends Omit<ComponentPropsWithoutRef<'a'>, 'href' | 'target' | 'rel'> {
  url: string | null
  children: ReactNode
}

// 외부 링크는 http/https만 허용하고 noopener noreferrer를 강제한다.
export function SafeLink({ url, children, className, ...rest }: SafeLinkProps) {
  if (!url) return null

  try {
    const parsed = new URL(url)
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return null

    return (
      <a href={parsed.href} target="_blank" rel="noopener noreferrer" className={className} {...rest}>
        {children}
      </a>
    )
  } catch {
    return null
  }
}
