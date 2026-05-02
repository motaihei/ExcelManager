import { useEffect, useRef } from 'react'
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
  const message = logs.slice(0, 4).reverse().map(formatLogLine).join('\n')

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
