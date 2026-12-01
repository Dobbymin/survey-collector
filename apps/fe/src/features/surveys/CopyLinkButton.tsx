import { useEffect, useRef, useState } from 'react'

export function CopyLinkButton({ url, label, className }: { url: string; label: string; className: string }) {
  const [copied, setCopied] = useState(false)
  const copyTimerRef = useRef<number | null>(null)

  useEffect(() => {
    return () => {
      if (copyTimerRef.current !== null) {
        window.clearTimeout(copyTimerRef.current)
      }
    }
  }, [])

  const handleCopy = async () => {
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(url)
      } else {
        throw new Error('Clipboard API unavailable')
      }
      setCopied(true)
    } catch {
      // clipboard API 미지원 또는 비보안 컨텍스트(http) fallback
      try {
        const textarea = document.createElement('textarea')
        textarea.value = url
        textarea.setAttribute('readonly', '')
        textarea.style.position = 'fixed'
        textarea.style.opacity = '0'
        document.body.appendChild(textarea)
        textarea.select()
        const ok = document.execCommand('copy')
        textarea.remove()
        setCopied(ok)
      } catch {
        setCopied(false)
        return
      }
    }
    if (copyTimerRef.current !== null) {
      window.clearTimeout(copyTimerRef.current)
    }
    copyTimerRef.current = window.setTimeout(() => setCopied(false), 1500)
  }

  return (
    <button type="button" onClick={() => void handleCopy()} aria-label={label} className={className}>
      {copied ? '복사됨' : '링크 복사'}
    </button>
  )
}
