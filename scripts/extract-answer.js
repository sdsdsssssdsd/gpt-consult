// extract-answer.js — read the last assistant message's raw markdown from the site's own
// conversation API, in page context (same origin, cookie-authenticated).
// Fidelity: this is the exact text the copy button would put on the clipboard — fences,
// tables and TeX included — with no DOM reconstruction.
// Requires: document at /c/<conversation-id>.
(async () => {
  const m = location.pathname.match(/\/c\/([^\/?]+)/);
  if (!m) return JSON.stringify({ error: 'no-conversation-id', path: location.pathname });
  const r = await fetch('/backend-api/conversation/' + m[1], {
    headers: { accept: 'application/json' },
    credentials: 'include',
  });
  if (!r.ok) return JSON.stringify({ error: 'http-' + r.status });
  const j = await r.json();
  const msgs = [];
  for (const n of Object.values(j.mapping || {})) {
    const mm = n && n.message;
    if (!mm || !mm.author || mm.author.role !== 'assistant') continue;
    if (!mm.content || !Array.isArray(mm.content.parts)) continue;
    msgs.push(mm);
  }
  msgs.sort((a, b) => (a.create_time || 0) - (b.create_time || 0));
  const last = msgs[msgs.length - 1];
  const text = last
    ? last.content.parts.filter((p) => typeof p === 'string').join('')
    : '';
  return JSON.stringify({ n: msgs.length, len: text.length, status: (last && last.status) || null, text });
})()
