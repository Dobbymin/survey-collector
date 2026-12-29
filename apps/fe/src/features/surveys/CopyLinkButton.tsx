import { useEffect, useRef, useState } from 'react'

export function CopyLinkButton({ url, label, className }: { url: string; label: string; className: string }) {
  const [copied, setCopied] = useState(false)
  const [failed, setFailed] = useState(false)
  const copyTimerRef = useRef<number | null>(null)

  useEffect(() => {
    return () => {
      if (copyTimerRef.current !== null) {
        window.clearTimeout(copyTimerRef.current)
      }
    }
  }, [])

  const handleCopy = async () => {
    setFailed(false)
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
        setFailed(!ok)
      } catch {
        setCopied(false)
        setFailed(true)
        return
      }
    }
    if (copyTimerRef.current !== null) {
      window.clearTimeout(copyTimerRef.current)
    }
    copyTimerRef.current = window.setTimeout(() => setCopied(false), 1500)
  }

  return (
    <>
      <button type="button" onClick={() => void handleCopy()} aria-label={label} className={className}>{copied ? '복사됨' : '링크 복사'}</button>
      {failed && <p role="alert" className="basis-full break-all text-xs text-red-700">복사하지 못했어요. 직접 복사: {url}</p>}
      {copied && <span role="status" className="sr-only">링크를 복사했어요.</span>}
    </>
  )
}
