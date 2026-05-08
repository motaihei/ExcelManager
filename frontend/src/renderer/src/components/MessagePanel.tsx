import { useEffect, useRef, useState } from 'react'
import type { UiLogEntry } from '../types/excelBook'

type MessagePanelProps = {
  logs: UiLogEntry[]
}

function formatLogLine(log: UiLogEntry): string {
  const time = new Date(log.occurredAt).toLocaleTimeString('ja-JP', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit'
  })

  return `[${time}] ${log.message}`
}

export function MessagePanel({ logs }: MessagePanelProps): JSX.Element {
  const textareaRef = useRef<HTMLTextAreaElement | null>(null)
  const [visibleLineCount, setVisibleLineCount] = useState(4)
  const message = logs.slice(0, visibleLineCount).reverse().map(formatLogLine).join('\n')

  useEffect(() => {
    const textarea = textareaRef.current
    if (!textarea) {
      return
    }

    const fallbackLineHeightPx = 16
    const updateVisibleLineCount = (): void => {
      const styles = window.getComputedStyle(textarea)
      const paddingTop = Number.parseFloat(styles.paddingTop) || 0
      const paddingBottom = Number.parseFloat(styles.paddingBottom) || 0
      const availableHeight = Math.max(0, textarea.clientHeight - paddingTop - paddingBottom)
      const parsedLineHeight = Number.parseFloat(styles.lineHeight)
      const lineHeight = Number.isFinite(parsedLineHeight) && parsedLineHeight > 0 ? parsedLineHeight : fallbackLineHeightPx
      const nextLineCount = Math.max(1, Math.floor(availableHeight / lineHeight))
      setVisibleLineCount((current) => (current === nextLineCount ? current : nextLineCount))
    }

    updateVisibleLineCount()

    const observer = new ResizeObserver(() => {
      updateVisibleLineCount()
    })
    observer.observe(textarea)

    return () => observer.disconnect()
  }, [])

  useEffect(() => {
    if (!textareaRef.current) {
      return
    }
    textareaRef.current.scrollTop = textareaRef.current.scrollHeight
  }, [message])

  return (
    <section className="messageArea" aria-label="状態メッセージ">
      <textarea
        ref={textareaRef}
        className="messageBox"
        value={message || '状態メッセージはまだありません。'}
        readOnly
      />
    </section>
  )
}
