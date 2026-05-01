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
  const message = logs.slice(0, 4).map(formatLogLine).join('\n')

  return (
    <section className="messageArea" aria-label="状態メッセージ">
      <textarea
        className="messageBox"
        value={message || '状態メッセージはまだありません。'}
        readOnly
      />
    </section>
  )
}
