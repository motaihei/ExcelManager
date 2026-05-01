import { useEffect, useRef } from 'react'
import type { UiLogEntry } from '../types/excelBook'

type LogPanelProps = {
  logs: UiLogEntry[]
  expanded: boolean
  onToggle: () => void
}

function formatLogLine(log: UiLogEntry): string {
  const time = new Date(log.occurredAt).toLocaleTimeString('ja-JP', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit'
  })

  return `[${time}][${log.level}] ${log.message}`
}

export function LogPanel({ logs, expanded, onToggle }: LogPanelProps): JSX.Element {
  const textareaRef = useRef<HTMLTextAreaElement | null>(null)
  const logText = logs.length > 0 ? logs.map(formatLogLine).join('\n') : '[log] まだログはありません。'

  useEffect(() => {
    if (!expanded || !textareaRef.current) {
      return
    }
    textareaRef.current.scrollTop = textareaRef.current.scrollHeight
  }, [expanded, logText])

  return (
    <section className="bottomLog">
      <button type="button" className="logCaption" onClick={onToggle} aria-expanded={expanded}>
        <span>ログ</span>
        <span>{expanded ? '折り畳み' : '展開'}</span>
      </button>
      {expanded ? (
        <div className="logBody">
          <textarea ref={textareaRef} className="logBox" value={logText} readOnly />
        </div>
      ) : null}
    </section>
  )
}
