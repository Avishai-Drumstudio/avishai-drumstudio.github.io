# avishai-drumstudio.github.io

Owner: Avishai Yashar, freelance drummer. Talk to him in Hebrew. He usually works from his phone,
so he asks for a change in chat and expects it live on the site (push to `main` = deployed by GitHub Pages in ~1 min).

## What lives here
- `index.html`, `admin.html`, `assets/` — the landing page (AY | Live & Studio Drums).
- `studio/` — **Studio Manager**, his private app for gigs, calendar, payments, receipts, clients and subs.
  URL: https://avishai-drumstudio.github.io/studio/

## Studio Manager (`studio/`)
- `studio/index.html` is the whole app in one file: React 18 UMD + htm, Hebrew RTL, Rubik font. Styles: Tailwind classes
  precompiled into `studio/app.css` (no Tailwind CDN, for speed) — after adding new Tailwind classes, regenerate it with the
  Tailwind v3 standalone CLI (content = studio/index.html, theme colors ink/muted/line/glass/glass2/ok/warn/bad = CSS vars,
  font Rubik) and bump the `app.css?v=` query.
  Edit this file directly — it is the source of truth.
- `studio/firebase-config.js` — Firebase web config (`window.FIREBASE_CONFIG`) and the owner Google accounts
  (`window.STUDIO_OWNERS`). The config is not secret; security is in Firestore rules.
- `studio/firestore.rules` — copy of the rules pasted in the Firebase console (per-user data under `users/{uid}/data/*`; approved friends in `config/allowed.emails`, managed by owners in Settings → חברים מורשים).
- The script block at the top of `index.html` (after the Firebase SDK tags) is the "gate": Google sign-in, and a
  `window.claude.use()` shim so the app code (written originally for a Claude artifact) runs unchanged:
  - `db` → Firestore docs `users/{uid}/data/{studio | gigs-YYYY-1|2 | phonebook}` (every user has his own data)
  - `user`, `downloads` → simple local implementations
  - `mcp` → Google Calendar REST. Calendar access via Google Identity Services token client (`window.GOOGLE_CLIENT_ID`
    in firebase-config.js; origin https://avishai-drumstudio.github.io is authorized on that OAuth client), token ~1h in
    localStorage; the calendar account may differ from the login account (Avishai: login avishy407, calendar yasharulpan).
    Permanent option ("bridge"): Settings → יומן גוגל → חיבור קבוע — a Google Apps Script web app in the calendar
    account proxies Calendar REST calls (secret + url stored in `config.gbridge`); when set, the app uses it instead of GIS
    tokens and never needs to reconnect. Calendar sync is manual only (no auto-sync — Avishai asked).
    Tools emulated: `list_calendars`, `create_event` (first links to an existing event same day within 60 min instead of
    duplicating) — never an event already linked to another gig, and a Studio-made event only if client/title match; `syncPlan` splits two gigs that share one event id, `update_event`, `delete_event`.
  - Login once per device: the last user is cached in localStorage and the app opens instantly, auth is verified in the background.
  - `sample` is not available here (the in-app AI "secretary" and quick-add are hidden).
- Data model (see `normalize()` in the app): gigs split into half-year docs to keep each doc small; `config`
  holds types/colors/texts/todos; `gsync` maps gig id → Google Calendar event id.
- Before pushing: extract the main `<script>` and run `node --check` on it; keep Hebrew UI text natural.
- On every change to the app, bump the version in BOTH `studio/version.txt` and `window.STUDIO_VERSION` in
  `studio/index.html` (same value, e.g. YYYYMMDDHHMMSS). Open apps poll version.txt and reload to `?v=<new>`, which
  bypasses GitHub Pages' 10-minute cache — so changes show up on his phone right away.

## Commits
End commit messages with the attribution lines the session gives you.

## Secretary sheet (Google Sheets, two-way, approval-based)
- Sheet "Studio Manager – מזכירה" in yasharulpan's Drive, id `window.SM_SHEET_ID` (firebase-config.js).
- Separate Google token, scope `spreadsheets` only (`window.__sheetAuth()` redirect with state `sh…`, stored in `studio-sheet-tok`) —
  never touches the calendar token/scope. Google Sheets API must be enabled in project studio-manager-7eb85.
- Full sync (tabs + "נתונים" rewrite + requests) on app open and on the "📋 סנכרון מזכירה" button. Light poll of "בקשות" every 5s while
  visible and on every return to the app (`secPoll`) → red count badge (unique pending request ids) on the "📋 סנכרון מזכירה" button,
  which sits next to the calendar sync button (`gsyncUI`); tapping it opens the approval popup (no auto-popup).
  Approve → execute, mark בוצע, rewrite "נתונים", then calendar sync (`runSyncRef`). Values may start with ' (stripped).
- Tab "נתונים": rewritten each sync, one row per gig (`SM_HEAD`). Tab "בקשות": A–G = id בקשה, פעולה (הוספה/עדכון/מחיקה), id אירוע,
  שדה (a "נתונים" header name), ערך, הערה, סטטוס; app writes H–I (date, reply) and the new id into C on add. Several rows with the same
  request id = one request. Pending (status empty/ממתין) are shown in `SecretaryInbox`; only on approval: cloud backup
  (`__studioBackups.snap`, slots backup-pre-0..9) → `rqApply` → status בוצע / נדחה. Executed ids kept in `config.rqDone`.
- New gig fields: `dress` (קוד לבוש), `production` (הפקה), `setlist` (רשימת שירים).
- One alerts window (`SecretaryInbox`, opened by 🔔 in the header, the "📋" button, or by itself once per app open after the first
  [boot: a loading layer (secretary "typing" dots, `boot`) hides the calendar until alerts are ready (max 9s); no alerts → "✓ אין בקשות חדשות" for ~1.3s then the calendar. Requests are prefetched at page load (`window.__smPre`) and the check starts on locally cached data (`dataReady`), not waiting for the cloud load]
  secretary sync finished — `alertsReady`): secretary requests one by one (no "approve all"), stable list (`inboxRows`: new requests
  appended, handled ones stay in place marked ✓ אושר / ✗ נדחה), tap a request for details; then "עוד התראות" (🔌, 💰 שולם? with buttons,
  🚨 needs sub, 📅 pending sync, ⏰ overdue). No automatic calendar jump; "📅 הצג ביומן" minimizes to a pill and blinks the day
  (`CalendarView` prop `focus`). Sheet writes after a decision run in the background queue (`smQ`). Requests with status "מאושר"
  (approved in Tom) are NOT auto-applied any more — Avishai wants to tap each one; they show "כבר אישרת אצל תום".
  Speed: on open `secSync` reads "בקשות" first and shows them; tabs/stale marks/"נתונים" rewrite go to the background queue. An expired
  sheet token on open triggers a silent renew (`__sheetAuth(true)`, prompt=none, at most every 30 min); if Google needs a tap the window
  shows 🔌. Approve is instant (backup snapshot runs in the background, once per 2 min). "✓ אשר הכול" sits at the bottom of the list.
  Alert count → red badge on 🔔 and `navigator.setAppBadge` (iOS needs notification permission, updates only while the app runs).
- "💰 שולם?" popup (`PayCheck`): on app open, gigs from the last 2 days (today only after its end time) with fee > 0, not paid,
  not in `config.payAsk`, not in a pending secretary request → 💵 מזומן / 🏦 העברה (paidDate=today + method) / ❌ עוד לא (payAsk[id]).
  The main secretary also asks at 23:00 in chat (scheduled task) and writes the answer as a request in "בקשות" for approval.
- Payment check links `#pay=<gigId>&m=cash|transfer|no` still work (confirm → mark paid), but nothing creates them now.
  Calendar adoption in `create_event` skips events starting with 🎼 / 💰 / ☀️.

## Studio server (`tools/studio/`) — permanent Google link (owners only)
- `window.STUDIO_SERVER` (firebase-config.js) → small Python server on the WhatsApp VM (`/studio/*` in Caddy). The app authenticates with its Firebase ID token.
  `/inbox` = cached "בקשות" rows (polled every 8s, answers in ms); `/sheet` and `/cal` = whitelisted Sheets/Calendar calls by a service account. No Google tokens in the owner's browser;
  friends still use the old GIS/bridge route. Empty `STUDIO_SERVER` = back to the old route.
- `/mcp` = tools for Muse (X-API-Key or Bearer): read gigs/dates/debts, add/update gigs. A direct add returns gig_id `mz-<request>` that can be updated at once (the app checks such an update against the pending add). `studio_bank_message` builds the bank-details message for owed gigs; the app POSTs `/bank` (owner token) on open — kept in server memory only, never logged. `avishai_told_me=true` → status `מאושר במיוז` = the app applies it by itself (backup first; id `mz-<request>` so no duplicates); everything else, and every deletion, is ממתין and waits for his tap.
- Opening: the calendar shows at once; alerts pop by themselves only if there are any (first 8s, before a touch). No boot screen. Notes above about the boot layer / silent sheet renew describe the old route.
- Tests: `python3 tools/studio/test_server.py`. Install/update: `tools/studio/cloudshell.sh` from Cloud Shell (owner details come from env vars, not from the code).
- `tools/studio/public-address.sh` → Cloud Run service `studio-link` (in the project of the WhatsApp VM, project-4155f8ab-7f6f-4a8a-a43; studio-manager-7eb85 has no billing): a `*.run.app` address for Muse that forwards only `/studio/mcp`, `/ro/mcp` and `/send/mcp`, everything else 404, no logs from the proxy. Muse refuses sslip.io addresses.
- `tools/wasend/` → send-only WhatsApp gateway for Muse (Yoram), own key. Public: studio-link `/send/mcp` (→ server `/wasend/mcp`, Caddy `/wasend/*`).
  Two tools: `whatsapp_send(chat_jid, text, idempotency_key)` and `whatsapp_send_file(chat_jid, file_type, filename, file_base64, idempotency_key, [caption])` (file_type pdf | image JPG/PNG | sticker webp without caption; up to 3 MB, checked for being whole, no URLs; limits shared with texts): private chats only, same key never sends twice (persisted), 5/min + 60/hour,
  message_id only after re-reading the chat; images go with hd=true (GOWA default shrinks to 600px); a JPG with bytes missing in the middle is caught by the GOWA decoder, not here; everything else refused before GOWA; log = time, recipient hash, key, result.
  RECIPIENTS=self (only his own number) → `chats` (people he already has a private chat with). The server cannot see his approval; that rule is on Muse.
  `cloudshell.sh install <number>|update|live|self|off`. Tests: `python3 tools/wasend/test_send.py` (fake WhatsApp).
- Do not build on Tom — he is going to be removed.

## Tom (`tom/`) — Avishai's personal assistant app (PWA)
- URL: https://avishai-drumstudio.github.io/tom/?k=<appKey> (Tom sends the link; the key is saved in localStorage).
- Front end only: `tom/index.html` (office tiles + WhatsApp-style chat), `tom/sw.js` (shell cache + web push),
  `tom/manifest.webmanifest`, icons. The backend is Tom's Google Apps Script web app (brain in Drive, `brain-vNN.js`):
  GET `?a=feed|office|chat|cb|sub|task_add|task_toggle|expense&k=…` returns JSON; POST (no-cors, text/plain JSON) `{k,a:'voice'|'photo',b64,mime}`.
- Push: payload-less Web Push signed with VAPID (ES256 in pure JS in the brain); the SW fetches the feed and shows the latest message.
- Before pushing: `node --check` on the main script and on sw.js. Bump `const V='tom-vN'` in sw.js when shell files change.
