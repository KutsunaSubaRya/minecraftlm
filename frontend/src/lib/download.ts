/**
 * Trigger a browser download of a session's structure as a .schem file.
 * The backend sets Content-Disposition, so a plain anchor click saves the file.
 */
export function downloadSchematic(sessionId: string) {
  const link = document.createElement("a");
  link.href = `/api/sessions/${sessionId}/schem`;
  link.download = `minecraftlm-${sessionId.slice(0, 8)}.schem`;
  document.body.appendChild(link);
  link.click();
  link.remove();
}
