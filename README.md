# Claude Dictation Anywhere

**Borrow Claude Code's dictation and use it anywhere.** Hold a key, speak, let go: your words appear wherever the cursor is. A Google search box, Slack, an email, a terminal.

A free alternative to paid dictation apps like Wispr Flow. If you already pay for Claude, there's no second subscription.

![Platforms: Linux, macOS](https://img.shields.io/badge/platform-Linux%20%7C%20macOS-d97757)
![Python 3.13+](https://img.shields.io/badge/python-3.13%2B-blue)
![Cost: free with Claude](https://img.shields.io/badge/cost-free%20with%20Claude-2ea44f)

> Unofficial. Not made by or affiliated with Anthropic. "Claude" and "Claude Code" are Anthropic's trademarks. Wispr Flow is a trademark of its owner.

## Why

Claude Code's `/voice` dictation is quick and accurate, and it comes with your Claude subscription: it doesn't use Claude messages or tokens, and it doesn't count toward your usage limits. But it only works inside Claude Code. This app makes it work in every app.

|  | Claude Dictation Anywhere | Wispr Flow |
|---|---|---|
| Price | Free with a Claude subscription you already have | Free tier capped at 2,000 words/week; Pro about \$15/month |
| Linux | ✅ (Wayland and X11) | No Linux app listed |
| macOS | ✅ | ✅ |
| Windows | ❌ | ✅ |
| Speech engine | Claude Code's own `/voice` | Wispr's own service |
| Word limits | None of its own | Free tier capped |
| Code | Source on GitHub | Closed |

Wispr Flow details as published in October 2026; check its site for current plans.

## Features

- 🎙 **Push-to-talk or toggle:** hold the shortcut, or press once to start and again to stop.
- ⌨️ **Any key, key combination, or mouse button:** function keys, right Ctrl or Command, Control + Option, mouse side or sniper buttons. Set it by pressing it.
- 📋 **Typed and copied:** text lands at your cursor and on your clipboard.
- 🛟 **Nothing lost:** text that could not be delivered waits on the settings page, in memory only, with a Copy button. It is never typed twice.
- 🕘 **History:** every transcript is kept on your computer, ready to copy again.
- 🔇 **Mutes your speakers while you talk:** music or a podcast playing in any app won't leak into the transcript. Sound comes back the moment you let go. On by default.
- 🟠 **Always visible:** the tray icon changes colour, a short sound plays, and a small "Listening…" banner appears (a pill at the bottom of the screen on macOS, a notification on Linux). It never takes focus from the app you're typing in.
- 🌍 **20 languages:** every language Claude Code's dictation supports.
- 🪶 **Uses your own Claude Code:** nothing bundled, no API key, no extra account.

![Settings page](docs/settings-page.png)

📖 **[Wiki](https://github.com/GerardWu100/claude-dictation-anywhere/wiki):** installation, how it works, choosing a shortcut, troubleshooting, FAQ.

## How it works

```
hold the shortcut ──► the app runs your installed `claude` in a hidden terminal
                      and "holds Space" in it ──► Claude Code's /voice records
release ────────────► the transcript lands in Claude Code's prompt box (never sent)
                    ► once the voice status clears and the text is stable for 0.6 s,
                      the app reads the full prompt
                      (Ctrl+G, "edit in external editor")
                    ► copies it to the clipboard and types it where your cursor is
```

- **Your login stays in Claude Code.** The app never reads your token or calls Anthropic itself. It only presses keys in the real `claude` program, and it presses nothing on a screen it does not recognise.
- **No prompt is ever sent to the model,** so it uses no tokens. The hidden session runs with no tools at all.
- **It doesn't bundle Claude Code.** It finds the `claude` already on your system and runs whatever version you have installed.

## Requirements

- [Claude Code](https://claude.com/claude-code), logged in with a Claude.ai account (`claude`, then `/login`). Dictation doesn't work with an API key.
- Python 3.13+ and [uv](https://docs.astral.sh/uv/).
- **Linux:**
  - Your user in the `input` group, to read the shortcut key.
  - [`ydotool`](https://github.com/ReimuNotMoe/ydotool) with `ydotoold` running as your user, to type the text.
  - `wl-clipboard` (Wayland) or `xclip` (X11), to copy it to the clipboard.
  - On GNOME, the AppIndicator extension for the tray icon.
- **macOS:** in System Settings → Privacy & Security, turn on the app you start it from (its own app, or Terminal, Ghostty, iTerm…) under:
  - **Input Monitoring**, to read the shortcut.
  - **Accessibility**, to type or paste the text.
  - **Microphone**: the app asks on its first start. Answer that prompt; until you do, Claude Code freezes at "keep holding…".

  The settings page names the app to turn on and has a button that opens the right page in System Settings. Restart the app if a warning stays after you allow it.

## Install and run

```bash
uv tool install --python 3.13 git+https://github.com/GerardWu100/claude-dictation-anywhere
claude-dictation-anywhere
```

Or from a clone: `uv run claude-dictation-anywhere`.

`--python 3.13` uses the Python version the app is tested on; uv downloads it if
your system has another one.

On a fresh Linux install, install the build tools and development libraries
before running either uv command. The Python bindings for input devices and the
tray icon are compiled once, against these headers. uv keeps the compiled result,
so you can remove the packages after installing (on Fedora, `sudo dnf history undo last`
right after the install undoes exactly that transaction).

| Distribution | Build packages |
| --- | --- |
| Debian 13 | `build-essential pkg-config python3-dev linux-libc-dev libcairo2-dev libgirepository-2.0-dev gir1.2-gtk-3.0` |
| Fedora | `gcc pkgconf-pkg-config kernel-headers cairo-devel cairo-gobject-devel glib2-devel gtk3` |
| Arch Linux | `base-devel linux-api-headers cairo gobject-introspection glib2-devel gtk3` |

### Fedora setup

Fedora's `ydotool` package starts `ydotoold` only as a system service. Run as
root, it puts its socket in `/tmp` where only root can use it, so run it as your
user instead. Fedora already lets the signed-in user write to `/dev/uinput`.

```bash
sudo dnf install ydotool
sudo usermod -aG input "$USER"   # then log out and back in
mkdir -p ~/.config/systemd/user
printf '[Unit]\nDescription=ydotool daemon\n\n[Service]\nExecStart=/usr/bin/ydotoold\nRestart=on-failure\n\n[Install]\nWantedBy=default.target\n' \
  > ~/.config/systemd/user/ydotool.service
systemctl --user enable --now ydotool
```

Direct left-click on Linux uses the Dbusmenu and DbusmenuGtk3 bindings (on Fedora, `libdbusmenu` and `libdbusmenu-gtk3`). With AppIndicator alone, use the first menu item.

Fedora KDE Plasma already has `wl-clipboard`, `wireplumber` (for muting), and the
AppIndicator library for the tray icon, and Plasma shows the icon without any extension.

If you removed the build packages, a full upgrade can fail when it tries to
compile a new PyGObject release. To update the app and reuse the installed
libraries, quit the tray app, run this command, and start it again from KDE.

```bash
uv tool install --python 3.13 --upgrade-package claude-dictation-anywhere git+https://github.com/GerardWu100/claude-dictation-anywhere
```

### Desktop launcher

Add it to your app search once, so you can start it without a terminal:

```bash
claude-dictation-anywhere --install-launcher
```

- **Linux (GNOME, KDE):** start it from the app search. Opening it again while it runs opens its settings page.
- **macOS:** this builds `~/Applications/Claude Dictation Anywhere.app`, so Spotlight finds it. It has its own permissions, separate from your terminal's, so allow them once more. Opening it again while it runs does nothing; use the menu bar icon. *The macOS app is built and started on a real Mac, but dictation through it has not been checked yet; starting from a terminal still works.*

`--uninstall-launcher` removes it. To get a newer version, run `uv tool upgrade claude-dictation-anywhere` and restart the app.

Left-click the microphone to start dictation. Left-click again to stop, even when the shortcut is set to push-to-talk. If your Linux desktop opens the menu on left-click, choose **Start dictation** or **Stop dictation**.

A microphone icon appears in the tray or menu bar, and the settings page opens in your browser the first time. Right-click the icon → **Settings and history…** to open it again. The page opens on the **History** tab; settings are on the **Settings** tab.

| Tray icon colour | Meaning |
|---|---|
| Orange | Ready |
| Amber | Starting Claude Code |
| Red | Listening |
| Blue | Transcribing |
| Grey | Paused |
| Purple | Waiting for a new shortcut |
| Dark | Stopped working; restart the app |

## Settings

All of these are on the **Settings** tab of the page. **Reset to defaults** at the bottom puts every setting, the shortcut included, back to its default; the history is kept.

- **Shortcut:** press **Change…**, then press any key or mouse button, or hold several keys together and let go (for example Ctrl + U). Function keys, modifiers, combinations, and mouse side or sniper buttons all work. A combination fires once all its keys are down and stops when you let go of any of them. It works from any keyboard or mouse, and the keys of a combination may come from different ones (Ctrl on the keyboard, a side button on the mouse). Shortcuts that would type text are refused. The U in Ctrl + U does not reach the app you are in, and U pressed alone still types U.
- **Hide the shortcut's key from other apps** (Linux, on by default): keeps the U in Ctrl + U, an F-key, or a mouse side button (which also means Back) from acting in the app you are in. Modifiers keep working, so Ctrl + C is unaffected, and a shortcut made only of modifiers (Right Ctrl) is never hidden. With it off, the settings page warns that the key also reaches the app. On macOS this is always on.
- **Mode:** *Hold to talk*, or *Press to start, press to stop*. A press while the last recording is still transcribing is ignored, so wait for the blue icon to clear.
- **Text:** paste it (default), type it, or don't insert it. Optionally also copy it to the clipboard.
  - *Paste* puts the whole text in at once. It presses Cmd+V on macOS and Shift+Insert on Linux, which browsers, editors, and terminals all treat as paste; on Linux the text also goes on the primary selection, because some terminals paste that on Shift+Insert. If the focus is not in a text box, nothing happens.
  - *Type* presses one key per character. In a text box that looks the same, but on a web page or player each letter can trigger one of its shortcuts. Typed text has its line breaks and tabs replaced by spaces, because a typed line break is an Enter key and a typed tab moves the focus.
  - With copying off, nothing is written to the clipboard, not even after a failure; only paste mode uses it, because pasting works that way.
- **Mute the speakers while recording:** on by default. Mutes the default output (your volume level is untouched) and unmutes when you release; if it was already muted, it stays muted. If you switch outputs while recording, the one that was muted is the one unmuted. If you press mute yourself while recording, it still unmutes at release.
- **Pause shortcut** (tray menu): disables both ways to start dictation. It stops an active recording and discards its text. Text already recorded is kept on the settings page instead of being typed.
- **Language:** any of the 20 languages Claude Code's dictation supports.
- **Memory:**
  - The hidden Claude Code uses about 250 MB. Turn off *Start Claude Code with the app* and it only starts on your first press, adding about 2 seconds that once.
  - By default it keeps running, so every press records at once. You can have it quit after a set number of idle minutes instead; the next press then waits 1–3 seconds for it to restart, and words spoken during that wait are lost.
- **History** (its own tab): the last 500 transcripts, newest first, 20 per page, each with its date, time, recording length, and a Copy button. The history is stored only on your computer, and you can turn it off.

Command-line check without any shortcut: `claude-dictation-anywhere --test 5` records 5 seconds and prints the text.

## Privacy

Your audio goes to Anthropic exactly as it does when you use `/voice` in Claude Code, under your Claude account's data settings. Transcript history stays on your computer:

- Linux: `~/.local/share/claude-dictation-anywhere/`
- macOS: `~/Library/Application Support/claude-dictation-anywhere/`

The settings page is served only on `127.0.0.1`, behind a random token for each run, and it refuses requests addressed to any other host name. History, logs, settings, and the temporary transcript hand-off are readable only by your user account; that does not protect them from other programs running as you. Logs hold states, durations, and character counts, never your words. Text kept for recovery stays in memory and is gone when the app quits.

## Limits

- It depends on Claude Code's screen and keys. A Claude Code update can break it until this app is updated; see Compatibility.
- One recording can last at most about 2 minutes (Claude Code's own limit).
- Linux "type" mode types only characters on a US keyboard. Text with accents or other alphabets is not typed at all, rather than typed with letters missing: it waits on the settings page, and on the clipboard if copying is on. Use "paste" mode (the default) for those, and for non-US layouts.
- The target is the app in front when you release. On macOS, if another app is in front when the text is ready, or you switch while it types, typing stops; another window or tab of the same app is not noticed. On Linux the front window cannot be read on Wayland, so the text goes into whatever has focus then.
- macOS: Caps Lock cannot be the shortcut, because macOS reports it as locked, not as held. Hiding a shortcut's key from other apps needs Accessibility, even with text insertion off; the settings page warns if it is missing.

## Compatibility

Checked with Claude Code **2.1.309** on macOS and **2.1.314** on Linux (GNOME on Wayland). On Fedora 45 with KDE Plasma 6.8.4 and Wayland, the live Linux checks passed. Claude Code **2.1.352** transcribed synthetic speech through a virtual microphone and returned the full text, including after a pause before release.

- Options: `--safe-mode`, `--strict-mcp-config`, `--disable-slash-commands`, `--tools ""`, `--settings`, the `EDITOR` variable for Ctrl+G, and `claude auth status` to tell an expired sign-in from a network failure.
- Voice status can appear in the footer or above the prompt. On 2.1.352, `keep holding…` appears below the prompt, then `listening…` and `Transcribing…` appear above it. The app waits through transcription. Each revision restarts the 0.6 s wait, even when Claude Code replaces a whole sentence.
- Prompt box: a `❯` row directly under a rule line. The first-run trust dialog is answered only if it reads exactly as recorded.

| If Claude Code changes | What happens | What to do |
|---|---|---|
| Any screen is unrecognised | Nothing is pressed; an error explains | Run `claude`, answer it, quit it, press again |
| An option is removed or too new | "Update it" error at startup | `claude update` |
| The voice labels change or scroll out of view | The app waits for 0.6 s of stable text after release. A later correction can still be missed | Update this app |
| Text does not finish within 12 s | Offered on the settings page, not typed; the session restarts | Copy it, dictate again |
| The sign-in has expired | Says so when the app starts, or at the press; no more Spaces are sent for that press, so Claude Code does not keep retrying | Run `claude`, type `/login`, quit it, press again |
| The voice service cannot be reached | Same: one attempt per press, and an error | Check your network or VPN, press again |

With the tray app closed, run `claude-dictation-anywhere --test 5` to check one real dictation. It prints the transcript. To check the shortcut and paste, start the app and dictate into an empty text document.

## Account use

This app runs your own unmodified `claude`, signed in through Anthropic's own flow; it never touches your credentials and sends one dictation per key press. Anthropic's [Claude Code legal page](https://code.claude.com/docs/en/legal-and-compliance) allows you to sign in to the unmodified binary, and says subscription sign-in is meant for "ordinary use" of Claude Code. It does not settle using `/voice` transcripts outside Claude Code, and Anthropic may enforce its terms without notice. Anthropic has not endorsed this app, and no one can promise your account is safe: use it at your own judgment, and read the [Consumer Terms](https://www.anthropic.com/legal/consumer-terms) and [voice docs](https://code.claude.com/docs/en/voice-dictation). If Claude Code denies sign-in, permission, or usage, the app stops and tells you; it never retries around a denial.

## License

[MIT](LICENSE)
