#!/usr/bin/env bash
# ask-chrome.sh — one GPT-consult round through the real Chrome profile via BrowserSkill (bsk).
# Verified 2026-11-19 against https://share.zhangsan.cool/ with Chrome already logged in.
#
# One round = new chat -> drop the COMPLETE zip on the composer -> fill -> send
#             -> wait for streaming to end -> read the reply from the site's own
#             conversation API -> markdown file.
#
#   ask-chrome.sh --prompt Q.md --zip consult-247-1.zip [--tag R1] [--out DIR] [--dry-run]
#
# Why the conversation API and not the copy button: in this build the copy button's
# handler never reaches navigator.clipboard.writeText/write or document.execCommand('copy')
# (all three were patched and stayed silent), so the OS clipboard kept an old value.
# /backend-api/conversation/<id> returns the exact served markdown — fences, tables and
# TeX intact — which is what the copy button would have produced.
#
# Needs: bsk daemon (scheduled task bsk-daemon), Chrome + BrowserSkill extension
# (bsk browsers), python on PATH.
set -euo pipefail

PROMPT=""; ZIP=""; TAG="R1"; OUT="E:/py/浏览器MCP/output"; DRY=0
BROWSER="${BSK_BROWSER:-}"
SESSION="${BSK_SESSION:-}"
SCOPE="${BSK_SCOPE:-gptconsult}"
TIMEOUT="${BSK_TIMEOUT:-900}"
SITE="https://share.zhangsan.cool/"

while [ $# -gt 0 ]; do
  case "$1" in
    --prompt) PROMPT="$2"; shift 2;;
    --zip) ZIP="$2"; shift 2;;
    --tag) TAG="$2"; shift 2;;
    --out) OUT="$2"; shift 2;;
    --browser) BROWSER="$2"; shift 2;;
    --session) SESSION="$2"; shift 2;;
    --dry-run) DRY=1; shift;;
    -h|--help) sed -n "2,15p" "$0"; exit 0;;
    *) echo "unknown arg: $1" >&2; exit 2;;
  esac
done

[ -f "$PROMPT" ] || { echo "prompt file missing: $PROMPT" >&2; exit 2; }
# --zip is optional: without it the round is prompt-only (no attachment chip to verify)
[ -z "$ZIP" ] || [ -f "$ZIP" ] || { echo "zip missing: $ZIP" >&2; exit 2; }
mkdir -p "$OUT"
if [ -n "$ZIP" ]; then BASE=$(basename "$ZIP"); else BASE="none (prompt-only)"; fi

HERE=$(cd "$(dirname "$0")" && pwd)
say() { printf "%s\n" "$*" >&2; }

# Every command runs inside one pinned session: two sessions in the same scope make bare
# scope resolution ambiguous and once sent an action to the wrong tab.
b() { local c="$1"; shift; bsk --scope "$SCOPE" --json "$c" --session "$SESSION" "$@"; }
obs() { b sync | grep -oE '"observation_id": *"[^"]*"' | sed -n '1p' | sed 's/.*: *"//; s/"$//'; }
ctx_of() { printf '%s' "$1" | grep -oE '"context_id": *"[^"]*"' | sed -n '1p' | sed 's/.*: *"//; s/"$//'; }



# --- browser ---------------------------------------------------------------
if [ -z "$BROWSER" ]; then
  # any connected Chromium (edge or chrome) — the lane is browser-agnostic
  BROWSER=$(bsk --json browsers | tr -d " \n" | grep -oE '"instance_id":"[a-z0-9]+"' | sed -n '1p' | sed 's/.*"instance_id":"//; s/"//')
  [ -n "$BROWSER" ] || { echo "no browser connected: run bsk browsers (start Edge/Chrome with the BrowserSkill extension)" >&2; exit 3; }
fi
say "browser: $BROWSER"

# --- session ---------------------------------------------------------------
if [ -z "$SESSION" ]; then
  SESSION=$(bsk --json session list | python -c "
import json,sys
try: d=json.load(sys.stdin)
except Exception: d=[]
want='$BROWSER'
print(next((s['session_id'] for s in d if s.get('browser_instance_id')==want), ''))
")
fi

if [ -z "$SESSION" ]; then
  OPENJSON=$(bsk --scope "$SCOPE" --json open --browser "$BROWSER" "$SITE")
  SESSION=$(printf '%s' "$OPENJSON" | grep -oE '"session_id": *"[^"]*"' | sed -n '1p' | sed 's/.*: *"//; s/"$//')
  [ -n "$SESSION" ] || { echo "open returned no session_id" >&2; exit 3; }
fi
say "session: $SESSION"

# 1. new conversation at the site root — never reuse a /c/<uuid>
O=$(obs)
NAV=$(b open --browser "$BROWSER" --observation "$O" "$SITE")
CTX=$(ctx_of "$NAV")
[ -n "$CTX" ] || { echo "open returned no context_id" >&2; exit 4; }

# 2. attach the complete package: drop on the composer (the hosted file input is hidden)
if [ -n "$ZIP" ]; then
  b upload --context "$CTX" --mode drop --selector 'form .ProseMirror[contenteditable="true"]' --file "$ZIP" >/dev/null
  BASE=$(basename "$ZIP")
  if ! b observe --max-tokens 1500 | grep -qF "$BASE"; then
    echo "attachment chip not visible in composer — refusing to send" >&2; exit 5
  fi
  say "attached: $BASE"
else
  say "attached: (none — prompt-only round)"
fi

# 2.5 the root redirects to /home and paints a loading mask; filling before the composer
#     exists fails with "no element matches" and looks like a selector problem.
HAS=""
for i in $(seq 1 45); do
  HAS=$(timeout 30 bsk --scope "$SCOPE" evaluate --session "$SESSION" --unverified --timeout 20s 'document.querySelector("form .ProseMirror[contenteditable=true]")?"y":"n"' 2>/dev/null | tr -d '"\n' || true)
  case "$HAS" in y*) break;; esac
  sleep 2
done
case "$HAS" in
  y*) : ;;
  *) echo "composer did not appear within 90s — the chat shell is still loading (check the tab)" >&2; exit 4;;
esac
# the SPA may have swapped the document while loading: take a fresh control context
CTX=$(ctx_of "$(b sync)")
[ -n "$CTX" ] || { echo "sync returned no context_id after load" >&2; exit 4; }
say "composer ready"

# 3. fill the form-qualified ProseMirror (the page has a second one); no key events, so no early Enter
b fill --context "$CTX" --selector 'form .ProseMirror[contenteditable="true"]' --value "$(cat "$PROMPT")" >/dev/null
say "composer filled"

if [ "$DRY" = "1" ]; then
  say "dry-run: attachment and composer verified; NOT sending"
  b fill --context "$CTX" --selector 'form .ProseMirror[contenteditable="true"]' --value "" >/dev/null 2>&1 || true
  exit 0
fi

# --- reading the page ---------------------------------------------------------------
# Passive reads use --unverified: they compare nothing about the page, so they neither
# consume a strict observation nor fail when the page moves under them. Strict sync is
# reserved for actions that actually need it (focus, press, upload, fill).
# No --json here: the wrapper turns a boolean read into {"ok":true,"value":"false"}.
# --session is a subcommand-level flag: it must follow "evaluate", not precede it.
#
# Reading through the SPA has one trap: the moment it routes to /c/<id> the document is
# replaced, and an evaluate that carried the old control context dies with
# "the control context no longer belongs to the current document". In a polling loop that
# failure is indistinguishable from "not there yet" once stderr is dropped, so a read that
# fails with a control error re-syncs once and retries with the fresh context.
page_raw() {
  local expr="$1" tmo="${2:-20s}" out ctx2
  out=$(timeout 30 bsk --scope "$SCOPE" evaluate --session "$SESSION" --unverified --timeout "$tmo" "$expr" 2>/dev/null || true)
  case "$out" in
    ""|*"control context"*|*"permission_denied"*)
      ctx2=$(ctx_of "$(b sync 2>/dev/null || true)")
      if [ -n "$ctx2" ]; then
        out=$(timeout 30 bsk --scope "$SCOPE" evaluate --session "$SESSION" --context "$ctx2" --unverified --timeout "$tmo" "$expr" 2>/dev/null || true)
      fi;;
  esac
  printf '%s' "$out"
}
page_eval() { page_raw "$1" "${2:-20s}" | tr -d '"\n' || true; }

# 4. wait until the attachment has finished uploading: the send button stays
#    aria-disabled="true" while the file is still being processed, and an Enter pressed
#    before that is swallowed by the composer — the page never routes to /c/<id>.
READY=0
for i in $(seq 1 60); do
  A=$(page_eval 'document.querySelector("button[data-testid=send-button]").getAttribute("aria-disabled")')
  case "$A" in false*) READY=1; break;; esac
  sleep 2
done
[ "$READY" = "1" ] || { echo "send button stayed disabled (last aria-disabled='$A', editor='$(page_eval '((document.querySelector("form .ProseMirror[contenteditable=true]")||{}).textContent||"").length')') — attachment never finished uploading" >&2; exit 5; }
say "send enabled"

START_PATH=$(page_eval 'location.pathname')
say "before send: path=$START_PATH"

# 5. send with Enter. A coordinate click on the send button is not dependable: the composer
#    grows after the paste, the button slides, and a sync-then-click is either refused
#    ("pointer target moved") or lands in the disabled state. The press is untargeted, so it
#    needs a strict observation — and focusing the editor mutates the page, which invalidates
#    that observation — hence a fresh sync immediately before every attempt. A refused press
#    submits nothing, so retrying is safe; an accepted one is never replayed.
CTX=$(ctx_of "$(b sync)")
b focus --context "$CTX" --selector 'form .ProseMirror[contenteditable="true"]' >/dev/null 2>&1 || true
sleep 1
PRESSED=0
for t in 1 2 3 4 5; do
  S=$(b sync); CTX=$(ctx_of "$S")
  O=$(printf '%s' "$S" | grep -oE '"observation_id": *"[^"]*"' | sed -n '1p' | sed 's/.*: *"//; s/"$//')
  PRESSJSON=$(b press --context "$CTX" --observation "$O" Enter 2>&1 || true)
  case "$PRESSJSON" in *'"key"'*) PRESSED=1; break;; esac
  sleep 1
done
[ "$PRESSED" = "1" ] || { echo "Enter was never accepted by the page" >&2; exit 8; }

# A bare "/c/" test would pass on a page that simply never left an older conversation, so a
# send only counts when the pathname CHANGED from the one captured before the press.
SENT=0
for i in $(seq 1 60); do
  P=$(page_eval 'location.pathname')
  case "$P" in
    /c/*) if [ "$P" != "$START_PATH" ]; then SENT=1; break; fi;;
  esac
  sleep 1
done
[ "$SENT" = "1" ] || { echo "Enter never started a conversation turn" >&2; exit 8; }
say "sent -> $P"

# Wait on the site's own conversation record instead of the stop button. The stop button is
# gone in milliseconds on a fast answer (and its aria state is not a reliable signal), while
# /backend-api/conversation/<id> states plainly, per assistant message, whether the turn is
# still in progress and how much text exists. This also proves the answer actually arrived —
# "no stop button" alone is what a page that never sent anything looks like too.
CHECKJS='(async()=>{const m=location.pathname.match(/\/c\/([^\/?]+)/);if(!m)return JSON.stringify({s:"noid"});const r=await fetch("/backend-api/conversation/"+m[1],{headers:{accept:"application/json"},credentials:"include"});if(!r.ok)return JSON.stringify({s:"none",h:r.status});const j=await r.json();const ms=Object.values(j.mapping||{}).map(n=>n&&n.message).filter(x=>x&&x.author&&x.author.role==="assistant"&&x.content&&Array.isArray(x.content.parts)&&x.content.parts.length);if(!ms.length)return JSON.stringify({s:"none"});const last=ms[ms.length-1];return JSON.stringify({s:last.status||"?",len:last.content.parts.join("").length})})()'

STARTED=0; waited=0
while [ "$waited" -lt 120 ]; do
  R=$(page_raw "$CHECKJS" 20s)
  case "$R" in *'"s":"none"'*|*noid*|"") : ;; *) STARTED=1; break;; esac
  sleep 2; waited=$((waited+2))
done
[ "$STARTED" = "1" ] || { echo "the turn never appeared in the conversation record" >&2; exit 6; }
say "turn started"

PREVLEN=-1; STABLE=0; waited=0
while [ "$waited" -lt "$TIMEOUT" ]; do
  R=$(page_raw "$CHECKJS" 20s)
  LEN=$(printf '%s' "$R" | grep -oE '"len":[0-9]+' | sed -n '1p' | cut -d: -f2 || true)
  ST=$(printf '%s' "$R" | grep -oE '"s":"[^"]*"' | sed -n '1p' | cut -d'"' -f4 || true)
  if [ "${LEN:--1}" = "${PREVLEN:--2}" ] && [ "${LEN:-0}" -gt 0 ]; then
    STABLE=$((STABLE+1))
  else
    STABLE=0
  fi
  PREVLEN="${LEN:--1}"
  if { [ "$ST" = "finished_successfully" ] || [ "$ST" = "?" ]; } && [ "$STABLE" -ge 2 ] && [ "${LEN:-0}" -gt 0 ]; then
    break
  fi
  [ $((waited % 30)) -eq 0 ] && say "waiting: path=$(page_eval 'location.pathname') st=$ST len=$LEN"
  sleep 3; waited=$((waited+3))
done
[ "$waited" -lt "$TIMEOUT" ] || { echo "streaming timed out after $TIMEOUT s (st=$ST len=$LEN)" >&2; exit 6; }
say "streaming finished after ~$waited s ($LEN chars)"

# 6. archive the reply straight from the site's own conversation API (exact served markdown).
STAMP=$(date +%Y%m%d-%H%M%S)
OUTFILE="$OUT/gpt-consult-$TAG-$STAMP.md"
FINAL_PATH=$(page_eval 'location.pathname')
HEADER="# GPT consult — $TAG | $(date -Iseconds) | session: $FINAL_PATH | package: $BASE"
JS=$(cat "$HERE/extract-answer.js")
TMPJSON=$(mktemp)
attempt=0
while [ "$attempt" -lt 10 ]; do
  attempt=$((attempt+1))
  page_raw "$JS" 60s > "$TMPJSON"
  if python "$HERE/save-answer.py" "$TMPJSON" "$OUTFILE" "$HEADER"; then break; fi
  sleep 3
done
rm -f "$TMPJSON"
[ -s "$OUTFILE" ] || { echo "no answer text captured" >&2; exit 7; }
say "answer -> $OUTFILE"
echo "$OUTFILE"