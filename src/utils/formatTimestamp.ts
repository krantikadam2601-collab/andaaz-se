/**
 * Formats seconds into mm:ss or mm:ss.d for timeline and transcript sync.
 */
export function formatTimestamp(seconds: number, showTenths = false): string {
  if (!Number.isFinite(seconds) || seconds < 0) {
    return showTenths ? '00:00.0' : '00:00';
  }
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  const mm = String(mins).padStart(2, '0');
  const ss = String(secs).padStart(2, '0');
  if (!showTenths) {
    return `${mm}:${ss}`;
  }
  const tenths = Math.floor((seconds - Math.floor(seconds)) * 10);
  return `${mm}:${ss}.${tenths}`;
}

export function formatRange(start: number, end: number): string {
  return `${formatTimestamp(start, true)} – ${formatTimestamp(end, true)}`;
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
