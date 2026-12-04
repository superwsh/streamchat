const timeFormatter = new Intl.DateTimeFormat('zh-CN', {
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

export function formatTime(value: Date) {
  return timeFormatter.format(value)
}

export function formatDomain(url: string) {
  return new URL(url).hostname.replace(/^www\./, '')
}
