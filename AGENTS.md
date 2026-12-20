# Gloom — AGENTS.md

This file is the source of truth for any agent/session working on this repository.
Read it fully before making changes. Also read `STATUS.md` and `ROADMAP.md`.

## Project summary
Gloom is a customizable, privacy-focused desktop web browser inspired by Opera GX's sidebar apps.

- **Name:** Gloom
- **Platform:** Linux-first (MVP). Design must stay portable to Windows/macOS later.
- **Stack:** Python 3 + PySide6 (QtWebEngine / Chromium).
- **UI languages:** English and Russian from day one (`en`, `ru`), switchable in settings.
- **Core differentiator:** a left sidebar where the user pins web apps; clicking an icon opens a narrow "phone-like" app panel (not a new tab).

## Non-negotiable architecture decisions
1. **Sidebar app panel is an overlay** over the page content (it does NOT resize/push the web page). Toggle open/close by clicking the app icon again or pressing `Esc`.
2. **Per-panel isolation:** each sidebar app stores its data/cookies in a separate directory: `~/.local/share/gloom/panels/<id>/` (separate QtWebEngine profile/storage per panel).
3. **Startup must not block on DoH/network.** First milestone priority: working app shell, tabs, sidebar panels, basic adblock (network rules + cosmetic filtering), config/themes loading. DoH is optional/later and must never block startup.
4. **Built-in adblocking is a real feature** (not a checkbox). MVP includes network-rule blocking + basic cosmetic filtering, with a focus on working on YouTube. Do not rely on uBlock Origin/extension support.
5. **No telemetry.** No analytics, no phoning home.

## MVP scope (do not expand without updating ROADMAP/STATUS)
- Browser window: tabs, address bar, back/forward/reload/home.
- Left sidebar (empty by default): user can add/edit/remove/reorder pinned apps (name, URL, icon).
- Pinned app opens as an overlay "phone" panel (mobile UA/viewport feel), with its own isolated session.
- Built-in ad/tracker blocking (network + basic cosmetic), filter list management/update mechanism (simple, non-blocking).
- Bookmarks, history, downloads (basic).
- First-run wizard: Standard / Private / Custom privacy mode selection.
- Settings: language (ru/en), basic theme/customization, hotkeys.
- Local persistence of config/profile data.

## Folder structure (target)
```text
/home/void/My-Broyzer/
  AGENTS.md
  ROADMAP.md
  STATUS.md
  pyproject.toml
  README.md
  .gitignore
  gloom/
    __main__.py          # python -m gloom entry
    app.py               # QApplication/bootstrap
    browser/             # main window, tabs, navigation, webview
    sidebar/             # sidebar + overlay phone panels, panel model/storage
    adblock/             # request interceptor, rules, cosmetic filter, list updates
    privacy/             # privacy modes, policies, cleanup options
    settings/             # config load/save, theme model, settings UI
    i18n/                # ru/en translations + loader
    assets/              # icons, brand logos, packaged themes
      themes/            # built-in theme presets (*.json) + _template.qss
  data/
    filter_lists/        # filter list metadata/default lists
  packaging/             # freedesktop .desktop template + hicolor icons
  scripts/               # install-desktop.sh (user launcher/icons)
  tools/                 # gen_themes.py theme generator
  tests/                 # stdlib unittest core/smoke tests (+ Android resource checks)
  android/               # native Android port (Java + WebView, Gradle wrapper)
    app/src/main/java/com/gloom/browser/  # MainActivity (mobile chrome, tabs, drawer, overlays, incognito, fullscreen), StartPage, Settings, ThemeManager, BrowserData, AdBlocker, UrlHelper
    app/src/main/assets/                 # themes.json, brand icons, gloom_icon.png
    app/src/main/res/                    # activity_main.xml (mobile layout), drawable/ vector icons, values/values-ru strings, styles
    app/build.gradle                     # namespace com.gloom.browser, version 0.3.0, SDK 36, minSdk 26, androidx.webkit
```

Runtime user data (not in repo):
- Config: `~/.config/gloom/config.toml` (or equivalent XDG config dir)
- Data/profiles: `~/.local/share/gloom/`
- Sidebar panel profiles: `~/.local/share/gloom/panels/<id>/`
- Android: app-private SharedPreferences (`gloom_settings`, `gloom_data`) and WebView profile data on device (default profile, isolated `panel_<id>` profiles, temporary `gloom_incognito_*` profiles wiped on close/next launch)

## How to run / check (Linux)
Use the project venv when it exists. Preferred commands:

```bash
cd /home/void/My-Broyzer
python3 -m venv .venv
.venv/bin/pip install -e .          # console entry point: .venv/bin/gloom
.venv/bin/gloom                     # or: .venv/bin/python -m gloom
scripts/install-desktop.sh          # optional user-local .desktop + hicolor icons
```

Quick checks (run what is relevant to the step you changed):
```bash
.venv/bin/python -m compileall -q gloom tools tests   # syntax/smoke compile
.venv/bin/python -m unittest discover -s tests -v     # stdlib regression tests
# manual GUI run from a real desktop session: .venv/bin/gloom
# offscreen GUI checks use QT_QPA_PLATFORM=offscreen + temp XDG dirs
```

Android build (JDK 17 + Android SDK with platform `android-36` and build-tools `36.0.0`):
```bash
cd android
ANDROID_HOME=/home/void/Android/Sdk ./gradlew assembleDebug
# APK: android/app/build/outputs/apk/debug/app-debug.apk
adb install -r app/build/outputs/apk/debug/app-debug.apk
```
Android resource/string parity and mobile layout/icon checks run as part of `unittest discover` (`tests/test_android_resources.py`). Prebuilt APK/wheel artifacts are attached to GitHub Releases (e.g. `v0.3.0`); do not commit binaries to git.

If you add dependencies or change run commands, update this section and `README.md` in the same session.

## Coding rules / constraints
- **Small, focused changes.** Do only the step you were given.
- **Do not break existing modules.** Keep the app runnable after every step.
- **Do not add unnecessary dependencies.** Prefer stdlib + PySide6/Qt built-ins. Any new dependency must be justified in the session report.
- **Do not refactor/re-architect agreed decisions** (overlay sidebar panel, per-panel profile dirs, no-DoH-blocking startup, QtWebEngine stack) unless explicitly asked; if a change is needed, document the reason in `STATUS.md`.
- **Keep UI text translatable.** No hardcoded user-facing strings in core UI; add keys to both `en` and `ru`.
- **Keep config backward-compatible** when possible; provide safe defaults for missing keys.
- **Prefer simple, readable code** over clever abstractions.
- **No destructive git/file actions.** Do not delete unrelated files. This workspace may contain user work.

## Workflow for multi-session development
Work is done in small independent steps (see `ROADMAP.md`).

Each session must:
1. Read `AGENTS.md`, `STATUS.md`, and the relevant `ROADMAP.md` step.
2. Implement **only that step**.
3. Run the relevant checks and manually sanity-check what you changed.
4. Update `STATUS.md`: mark progress, note files changed, known issues/debt, and the exact next step.
5. Report back with: what was done, how to run/check, any risks/open questions.

Definition of done for a step: its acceptance criteria in `ROADMAP.md` are met, the app still runs, and `STATUS.md` is updated.
