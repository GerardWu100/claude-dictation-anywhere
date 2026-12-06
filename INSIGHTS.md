# Insights

## Insights

- 2026-11-01 The transcript is final when `Voice: processing…` has appeared and gone, not after 0.6 s of quiet. Recorded on 2.1.309: release -> processing 0.18 s -> final text 0.44 s. The quiet rule stays only as a fallback when that word never appears.

## Tested ideas

- 2026-12-05 Linux tray over D-Bus with jeepney (StatusNotifierItem + dbusmenu) instead of PyGObject. *abandoned*: 8 of 9 tests passed on a private bus with a stand-in tray host, but the owner chose the standard library over our own protocol code. The gain is no cairo/glib build headers for any Linux user. Code on tag `archive/idea-jeepney-tray`.
- 2026-10-25 Shrinking the hidden Claude Code with Bun memory options (`BUN_OPTIONS=--smol`, `BUN_JSC_forceRAMSize`). *disproved*: RSS stayed at about 250 MB and PSS (shared memory split fairly) at about 194 MB. About 141 MB is its own working memory; about 108 MB is program code the kernel can drop and reload under memory pressure. Only quitting the session saves more.
- 2026-10-25 Codex dictation. *disproved*. Codex CLI 0.164 has no dictation code. The ChatGPT/Codex desktop app's global dictation is app-scoped on Linux and cannot paste there. Its `chatgpt.com/backend-api/transcribe` endpoint answers scripts with a 403 bot-check page; do not try to get around it.
- 2026-10-25 pi (pi-mono) as a lighter Codex front end. *disproved*: no built-in dictation, and its ChatGPT login covers chat models only.
- 2026-10-31 Hidden-session memory (PSS: resident memory with shared pages split fairly, after 8 s, no children): `--safe-mode --tools ""` 184 MB; plus `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` 168 MB; plus `--strict-mcp-config --disable-slash-commands` 164 MB (kept). Voice still records with all of them. Dropping `--safe-mode` *looks* smaller (138 MB) only because startup hangs on a "Claude in Chrome detected" dialog, and it would run the user's SessionStart hooks and plugins: keep it. Every feature beyond the transcript (history, mute, typing, clipboard) lives in this app; Claude Code keeps no transcript files for the dictation folder.
- 2026-11-01 No rewrite in another language. Measured on Linux with a session running: this app 46 MB PSS and the hidden Claude Code 229 MB, so at most about a tenth of the total could shrink; idle CPU is 0.00% and 0.05% of a core. Delays come from fixed waits and the network, not Python. To save memory, use idle shutdown.

## Untried ideas

- Pause players while recording, with mute kept as the backstop. Pausing keeps your place in a video or podcast, which muting loses. Measured 2026-11-01 with `Pause`/`Play` over MPRIS (the D-Bus player interface) on Brave and Firefox, one tab: silent in 0.04-0.12 s, resumed in 0.03-0.09 s. Not enough alone: with two playing tabs both browsers answer `Paused` while the other tab keeps playing, and Web Audio pages and mpv (without its plugin) have no MPRIS at all. Design: at press, list `org.mpris.MediaPlayer2.*` with gdbus, pause those `Playing`, remember only those, still mute; at release, unmute and `Play` only those; never resume after a crash, because music starting hours later is worse. About half a day on Linux. macOS has no public equivalent: MediaRemote refuses third-party apps since 15.4 (reports only), and a media key only toggles, which starts music if none plays. Keep mute there.
- Start at login (Linux `~/.config/autostart` entry, macOS LaunchAgent) as an opt-in setting: removes the manual start; about an hour.
- macOS same-app window check: compare the Accessibility focused window at release and before typing. Catches switching windows; cannot catch browser tabs; can falsely refuse if an app recreates its window object. About two hours plus testing in several real apps.
- Optional speech backend with an explicitly documented API (for example Groq's Whisper) for anyone wary of reusing `/voice`: needs the user's own key and explicit choice. A separate product decision, not a fix; about a day.
