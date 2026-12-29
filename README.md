<div align="center">

# Gloom

**Customizable, privacy-focused web browser for Linux &amp; Android — темы, блокировка рекламы, инкогнито и расширения.**

[![Release](https://img.shields.io/github/v/release/enot6436-afk/gloom-browser?display_name=tag&sort=semver)](https://github.com/enot6436-afk/gloom-browser/releases/latest)
[![Platforms](https://img.shields.io/badge/platforms-Linux%20%7C%20Android-3DDC84?logo=android&logoColor=white)](https://github.com/enot6436-afk/gloom-browser/releases/latest)
[![Python / PySide6](https://img.shields.io/badge/Linux-PySide6%20QtWebEngine-3776AB?logo=python&logoColor=white)](https://github.com/enot6436-afk/gloom-browser#install-on-linux)
[![Android / WebView](https://img.shields.io/badge/Android-Native%20WebView-3DDC84?logo=android&logoColor=white)](https://github.com/enot6436-afk/gloom-browser#android-version-native-webview-port)

[**📱 Скачать Android APK**](https://github.com/enot6436-afk/gloom-browser/releases/latest) · [**🐧 Linux wheel (.whl)**](https://github.com/enot6436-afk/gloom-browser/releases/latest) · [Все релизы](https://github.com/enot6436-afk/gloom-browser/releases) · [Дорожная карта](ROADMAP.md)

</div>

> **Примечание для Android-пользователей:** APK из релиза `v0.3.0` подписан стандартным debug-ключом (debug build). Приложение работает автономно, без рекламы и телеметрии, но перед установкой учитывайте это.

## Кратко по-русски

**Gloom** — настраиваемый браузер с акцентом на приватность сразу для двух платформ в одном репозитории:
- **Linux (десктоп)** — Python 3.11+ и PySide6 / QtWebEngine: вкладки, панель закреплённых веб-приложений с изолированными профилями, каталог расширений из **Chrome Web Store** (Manifest V3, установка в один клик), магазин тем / галерея оформления, 11 встроенных палитр, собственная стартовая страница Gloom Start, встроенная блокировка рекламы, режим инкогнито, настройки приватности (`DNT`, `Sec-GPC`, прокси HTTP/SOCKS5/direct, очистка кэша и истории при выходе), интерфейс на русском и английском, упаковка `.whl` и `.desktop`-иконка.
- **Android (`android/`)** — нативное приложение на Java + Android WebView (`minSdk 26`, Android 8.0+), не уменьшенное окно десктопа, а мобильный интерфейс: нижняя панель навигации, переключатель вкладок карточками, выдвижной ящик закреплённых приложений с оверлей-окнами, настоящий инкогнито-режим с очисткой временных профилей, встроенный блокировщик рекламы, 11 тем, языки RU/EN, полноэкранное видео.

Подробности, ограничения и проверки — ниже в английском описании и в `STATUS.md`.

---


Gloom is a customizable, privacy-focused web browser: a Linux desktop application
built with Python and PySide6 (QtWebEngine), plus a native Android port built with
Java and Android WebView (`android/`).

Status: S5.2 + UI/settings/setup polish + S6.1 browser features + S7 deep customization + local new-tab start page + animated interactive transparent Gloom G-icon brand mark + uniform fixed-width tabs, full-size Appearance theme gallery, built-in Chrome Web Store with one-click Manifest V3 extension installs, the S7.9 Websites/network/new-tab settings pack, Linux packaging/distribution, and the native Android port (now a phone-first mobile UI with bottom navigation, apps drawer, tab switcher, fullscreen video, real incognito mode and a published GitHub release). See `STATUS.md` and `ROADMAP.md`.

## Requirements

- Linux (MVP target)
- Python 3.11+
- PySide6

## Install on Linux

Gloom installs as a normal Python package with a `gloom` console/graphical entry point,
bundled themes, icons and brand assets (no extra files need to be copied by hand).

```bash
cd gloom-browser
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/gloom
```

To add Gloom to your desktop application menu with its icon (user-local, no sudo):

```bash
scripts/install-desktop.sh
```

This writes `~/.local/share/applications/gloom.desktop`, installs hicolor icons
(`32`–`256` px) and points the launcher at the checkout's `.venv/bin/gloom` (or at a
`gloom` found on `PATH`, e.g. when installed with `pipx install .`). Use
`scripts/install-desktop.sh --uninstall` to remove the launcher/icons again.

Build an installable wheel (standard pip package; includes theme/brand assets):

```bash
pip wheel --no-deps -w dist .
pip install dist/gloom-*.whl
```

Requirements: Linux desktop session (Wayland/X11), Python 3.11+, PySide6 (installed
automatically from PyPI, including QtWebEngine). Run from a normal graphical session
so the Qt window appears in your compositor/bar environment; quit with `Ctrl+Q`/window
close.

## Android version (native WebView port)

A native Android edition of Gloom lives in `android/`: Java + Android WebView,
package `com.gloom.browser`, version `0.3.0`, `minSdk 26` (Android 8.0),
`compileSdk`/`targetSdk 36`. It is a proper mobile browser with its own phone-first
chrome (not a scaled-down desktop window) and keeps the Gloom identity:

- **Mobile shell**: top app bar with pinned-apps button, rounded address pill (site
  icon, URL/search field that selects the whole address on tap, reload/stop) and
  overflow menu; full-height page content; bottom navigation bar with Back, Forward,
  Home, New tab `+` (long-press = incognito) and Tabs button with a live tab-count
  badge.
- **Tabs switcher**: tap the Tabs button for a 2-column card grid (site/start icon,
  host, title, per-tab close, accent border on the active tab, incognito cards in
  purple) with **New tab** and **Incognito** actions at the bottom. Up to 16 tabs,
  session restore (normal tabs only), new-tab modes Gloom Start / Home / Blank and
  close confirmation.
- **Pinned apps drawer**: the top-left button slides in a 3-column drawer of the 8
  default pinned apps (YouTube, Telegram, WhatsApp, TikTok, Instagram, Discord,
  Spotify, Twitch) with the bundled original brand icons, `+ Add app` (name/URL) and
  long-press to remove. Tapping an app opens a phone-like overlay WebView above the
  page without resizing it, with a header (app icon/title, **open in browser tab**,
  close). Panels request isolated WebView profiles (`panel_<id>`) and a mobile
  viewport; Back or the header `×` closes the overlay.
- **Incognito mode**: open via menu, tab switcher or long-press `+`. Incognito tabs
  use dark purple chrome, a dedicated hat icon/start page with a private-mode note,
  never record history, are never saved/restored in the session, and use a temporary
  WebView profile (`gloom_incognito_<timestamp>`, feature-gated on `MULTI_PROFILE`).
  Closing the last incognito tab (or **Close incognito tabs** in the menu) purges its
  cookies/storage immediately; leftover temporary profiles are deleted on next launch.
- **Built-in adblock**: offline host/domain + path blocklist for subresources plus
  injected cosmetic CSS (generic ad widgets, YouTube ad containers), with a live
  blocked-request counter in the menu and settings. Optional `DNT: 1` / `Sec-GPC: 1`
  request headers, JavaScript, images, autoplay, local storage and force-dark controls.
- **Customization**: all 11 desktop themes (`android/app/src/main/assets/themes.json`),
  English / Russian / system language switch, Gloom Start page (animated emblem,
  search, local clock/date, pinned-app tiles, bookmark tiles, Home link, toggles),
  bookmarks, history, downloads via `DownloadManager`, share sheet, external links,
  clear cookies/site data/cache/history, clear on exit and restore tabs.
- **Settings dialog**: Appearance, General, Websites, Privacy & adblock, New tab page,
  Data, About — every control is wired to real WebView settings or local data.

Build and install:

```bash
cd gloom-browser/android
# Requires JDK 17 and an Android SDK with platform android-36 + build-tools 36.0.0.
# ANDROID_HOME must point at the SDK (or set sdk.dir in android/local.properties).
./gradlew assembleDebug
# -> app/build/outputs/apk/debug/app-debug.apk
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

Prebuilt artifacts (debug-signed Android APK and Linux wheel) are attached to
GitHub Releases for tags such as `v0.3.0`. The debug APK is signed with the default
Android debug key. `android/local.properties`, `.gradle/` and `build/` are git-ignored.
Static checks for Android resources/strings are part of the stdlib test suite:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Android-specific behavior and limits:

- All app data lives in app-private SharedPreferences (`gloom_settings` /
  `gloom_data`); web profiles live in the app's WebView data directory. No telemetry,
  no startup network requests beyond the page/tab you open; the start page is
  self-contained inline HTML with embedded bundled icons.
- Panel isolation, incognito profiles and custom request headers depend on
  feature support in the installed System WebView (`MULTI_PROFILE`,
  `CUSTOM_REQUEST_HEADERS`). On older WebViews panels still open in a mobile viewport
  but share the default session, incognito tabs still skip history/session
  persistence but cannot use a separate profile, and headers/force-dark stay
  gracefully disabled.
- Desktop-only features are not present in Android WebView: proxy modes, the Chrome
  Web Store extension installer, hotkey remapping, and PDF export.
- Android 10+ downloads go to public Downloads through `DownloadManager` without
  storage permission; Android 8/9 request storage permission on the first download.
- The APK attached to releases is debug-signed; release signing/AAB/Play metadata
  are not set up. Verified on an Android 15 (API 35) x86_64 emulator; real-device QA
  across OEM WebViews/Android 8-14 is still recommended.

## Run (development)

```bash
cd gloom-browser
.venv/bin/python -m gloom
# or, after installing once:
.venv/bin/gloom
```

If the virtualenv does not exist yet, create and install it as shown above.

## Quick checks

```bash
.venv/bin/python -m compileall -q gloom tools tests
.venv/bin/python -m unittest discover -s tests -v
```

Offscreen GUI smoke tests (temporary XDG dirs, never touching your real config):

```bash
QT_QPA_PLATFORM=offscreen QTWEBENGINE_DISABLE_SANDBOX=1 \
  QTWEBENGINE_CHROMIUM_FLAGS='--no-sandbox --disable-gpu --disable-dev-shm-usage' \
  python -m gloom
```

## First run

On the first launch Gloom shows a local setup wizard with ready-made browser styles:
Classic, Gaming GX, Neon Night, Minimal, Reader, Work & Focus, Private Vault and
Custom. Picking a style pre-fills the theme, privacy mode, ad blocking, sidebar and
panel width; the right-hand panel lets you fine-tune language, theme, Standard /
Private / Custom privacy mode, ad blocking, sidebar visibility and panel width.
The confirmed choice is saved in `~/.config/gloom/config.toml` (`general`,
`privacy` including `privacy.mode` + `privacy.wizard_completed`, and `sidebar`), so
the wizard is not shown again. Missing, invalid or reset values show it again
instead of silently assuming a mode. The wizard never contacts the network and no
telemetry is enabled in any mode. You can also change the browser style later in
**Settings → General → Browser style**.

## Notes

- UI languages: English and Russian (`en`, `ru`). Switch in the `☰` browser menu, **Settings → General**, or the first-run wizard; the choice is saved in config and applied without restart.
- Tabs are uniform fixed width (176 px with elided titles and aligned close buttons), so closing many tabs is quick.
- Themes: 11 built-in presets live in `gloom/assets/themes/*.json` (`dark`, `light`, `midnight`, `graphite`, `ocean`, `forest`, `sunset`, `paper`, `rose`, `nord`, `vault`). Pick one from the large preview gallery in **Settings → Appearance** (or pick a browser style preset); the theme uses a local Qt palette/stylesheet (no network) and is applied at startup and immediately on save. `general.theme` in config is validated against built-in ids.
- **Extensions (Manifest V3)**: **Settings → Extensions** has a built-in Chrome Web Store section — search (plus category chips), view icons/ratings/user counts/descriptions, and install real extensions in one click. Store results are read from `chromewebstore.google.com` only while the Extensions page is open; startup itself never sends network requests. Packages come from Google's official CRX update endpoint, are validated as Manifest V3, and keep their real store ID (the CRX signing key is copied into the unpacked manifest's `key` field before installation). Installed extensions appear in the list below with Enabled/Remove controls, are remembered across restarts (`[extensions] enabled_ids` in config), and auto-enable after install. **Install folder… / Install .zip… / Refresh** remain as developer/offline fallbacks. Normal tabs share Gloom's persistent profile (`$XDG_DATA_HOME/gloom/webengine`); isolated sidebar app panels keep their own profiles and do not load extensions. Built-in ad blocking keeps working alongside extensions. Limits: QtWebEngine supports Manifest V3 only (MV2 results are filtered out) and implements a subset of Chrome extension APIs, so some store extensions may not have every feature working; Firefox AMO packages are not Chromium-compatible and are not offered. Store icons are cached under `$XDG_DATA_HOME/gloom/extensions/store/icons/`.
- **New-tab start page (Gloom Start)**: opening a tab with `+`, `Ctrl+T` or **New tab** shows a local start page instead of loading a website: the official transparent Gloom **G** brand emblem (animated with orbit rings, star twinkle, sheen, hover/cursor tilt and click/keyboard bounce), a big search/URL field using the configured search engine, a **Home page** chip for `general.home_url`, and quick-link tiles for enabled pinned sidebar apps and bookmarks. Pinned-app tiles use the bundled original brand logos (`gloom/assets/brand/<key>.png`), other tiles use saved local favicons or a neutral monogram/star badge. Everything is an inline local HTML page (images are embedded PNG data-URIs; no external assets or network at load time), follows the active `en`/`ru` language and theme colors live, rejects bookmarking the internal page, is not written to history and maps to the configured home URL in session persistence. The Home button still opens `general.home_url`; closing the last tab opens a fresh start page. `file://` bookmarks/apps work from the start page too (respects `prefers-reduced-motion`).
- **Official animated Gloom brand mark**: the chosen dark metallic **G** icon ships as a **transparent PNG** (`gloom/assets/gloom_icon.png`; alpha 0 outside the rounded tile, opaque smoky tile inside). It is alive everywhere: the app/window icon animates through a subtle multi-frame loop (`make_brand_icon_frames`, 8 phases, refreshed on theme/loading changes), and the single brand mark at the top of the left sidebar, the settings header and the setup-wizard header is an interactive `BrandIconWidget` (`gloom/assets/brand_widget.py` + `gloom/assets/brand.py`). Hover shows an accent halo/glow, the cursor tracking tilts/parallaxes the emblem, pointer hover twinkles its star and sweeps a sheen, click or Space/Enter bounces it with an expanding ring (sidebar click also cycles translated quips in the status text), and loading state adds a rotating orbit ring; colors follow the active theme accent. The duplicate icon that used to sit at the left edge of the tab strip was removed, so the tab strip starts directly with the first tab. The locally QPainter-drawn wraith (`gloom/assets/avatar.py` + `avatar_widget.py`) remains available for API compatibility. No image is fetched from the network and no telemetry is involved.
- **Settings open as a real browser tab** (Firefox-style): `Settings` adds/reuses a tab titled "Gloom settings" / "Настройки Gloom" in the normal tab strip; switch to another tab and back, close it with its `×` or `Ctrl+W`, or open settings again to reuse the existing tab. Saving applies changes live and closes the settings tab. The page is hosted inside the browser window (never a separate full-monitor window and never under the top panel/Waybar) and stretches edge-to-edge across the entire tab content area (full width and height under the tab strip). Its left category rail uses comfortable 46 px rows / 20 px icons (320 px rail); pages stay scrollable:
  - **General**: browser style preset, language, search engine (including **Custom**), home page, custom search URL template (`{query}`), restore-tabs-on-startup toggle, startup page when not restoring (home / Gloom Start / blank), new-tab target (Gloom Start / home / blank), default page zoom (25-500%), confirm before closing a window with several tabs, and **Restore defaults** (fills the form; press Save to keep).
  - **Appearance**: theme gallery (all 11 themes as full-size clickable preview cards), accent color (theme default, presets, custom `#rrggbb` edit or color picker), show bookmarks bar, show favicons, load custom CSS, and **New tab page** toggles (emblem, pinned-app tiles, bookmark tiles, Home link, local clock/date). The old status-bar toggle is retired/hidden (visible status bar removed; the `general.show_status_bar` key is still accepted and preserved for backward compatibility).
  - **Websites**: engine preferences for tabs and isolated app panels — JavaScript, images, media autoplay, smooth scrolling, built-in PDF viewer, WebGL, scrollbars, local storage, fullscreen, DNS prefetch, error pages, clipboard access, pop-up windows, insecure content, forced dark mode, spellcheck and default/minimum font sizes.
  - **Privacy**: privacy mode, built-in adblock toggle/status and **Update lists**, remember browsing history, clear cookies/cache on exit, and immediate **Clear browsing data** with checkboxes for history, downloads list, cookies/site data and cache (tabs + isolated app panels). **Network & tracking protection** adds cookie policy (persistent/session), HTTP cache mode (disk/memory/off), independent clear-cache-on-exit and clear-history-on-exit toggles, `DNT: 1` / `Sec-GPC: 1` headers, and proxy mode (system/direct/HTTP/SOCKS5 + host/port).
  - **Downloads**: downloads folder (empty = `~/Downloads`), ask where to save each file, open downloads list / open downloads folder.
  - **Library**: open bookmarks or history (both dialogs support search, single-entry removal and bookmark editing).
  - **Sidebar and panels**: show sidebar, panel width 280-460 px.
  - **Hotkeys**: all 16 actions, validated per field.
  - **Extensions**: search the official Chrome Web Store and install extensions in one click; see icon, rating, users, description and install state; then enable/disable/remove installed extensions, refresh, and see action feedback. Unpacked folder / `.zip` installation remains for developer/offline packages.
  Changes are saved to `~/.config/gloom/config.toml` on Save and applied live; mouse wheel over settings controls scrolls the page instead of changing values.
- **S7.9 websites/network settings** (all persisted in `[websites]`, `[newtab]`, `[general]`, `[privacy]` with safe backward-compatible defaults):
  - **Websites engine controls** apply to regular tabs and every isolated panel profile: JavaScript, automatic images, media autoplay (off waits for a user gesture), smooth scrolling, built-in PDF viewer, WebGL, scrollbars, local storage, fullscreen, DNS prefetch, built-in error pages, JavaScript clipboard access, JavaScript pop-up windows, insecure content on HTTPS pages, forced dark mode, hyperlink auditing, spellcheck (needs system QtWebEngine spelling dictionaries for `en-US`/`ru-RU`) and default/minimum font sizes. Most changes take effect on the next page load; panels pick them up when opened.
  - **Startup / new tabs / search**: `general.startup_page` chooses home, Gloom Start or a blank page when session restore is off; `general.new_tab_mode` chooses what `+` / `Ctrl+T` / New tab opens; `general.custom_search_url` is an `https?` URL template containing `{query}` used with the Custom search engine; `general.confirm_close_tabs` asks before closing a window with more than one tab.
  - **Network & privacy**: `privacy.cookie_policy` keeps cookies until expiry or only for the session; `privacy.cache_mode` uses disk, memory only or no HTTP cache; `clear_cache_on_exit` and `clear_history_on_exit` work independently from clear cookies on exit. `send_dnt` adds `DNT: 1` and `send_gpc` adds `Sec-GPC: 1` to browser requests even when ad blocking is disabled. Proxy modes: system / direct / HTTP / SOCKS5 with host and port. Background requests (store, icons, updates) use the proxy immediately; QtWebEngine pages use it after the next Gloom start.
  - **Gloom Start options**: hide or show the animated emblem, pinned-app tiles, bookmark tiles, Home link and local clock/date (formatted in `en-US` / `ru-RU`).
- **S7 browser essentials**:
  - **Stop button** in the navigation toolbar, enabled while the current tab is loading.
  - **Bookmarks bar** under the toolbar (optional): shows up to 40 bookmarks with title tooltips/truncation, click to open in the current tab, empty hint when no bookmarks, updates live when bookmarks change.
  - **Next / previous tab** (`Ctrl+Tab` / `Ctrl+Shift+Tab`) with wrap-around; **Save page as PDF** (`Ctrl+P`, native QtWebEngine printToPdf with saved/failed status); **Clear browsing data** menu action and `Ctrl+Shift+Delete` jump to Privacy settings.
  - Download auto-save: with "Ask where to save each file" off, files are written straight into the configured downloads folder (existing names get ` (n)` suffixes); dialog mode still opens `QFileDialog`.
  - Bookmarks dialog: search field, Edit dialog (title + URL, rejects invalid/duplicate URLs), Remove; History dialog: search field and single-entry removal; both show translated no-match placeholders.
  - Appearance toggles apply immediately after Save: bookmarks bar, status bar, favicons (off = neutral globe icon), accent color override (recolours highlight tokens/QSS + palette highlight while keeping theme background), and default page zoom for new and existing tabs. Optional clear-on-exit deletes cookies/HTTP cache for the default profile and all isolated panel profiles. History recording can be disabled without deleting existing entries.
  - New config keys with backward-compatible defaults: `general.accent_color` (`""`), `general.default_zoom` (`100`), `general.show_bookmarks_bar` (`false`), `general.show_status_bar` (`true`), `general.show_favicons` (`true`), `privacy.remember_history` (`true`), `privacy.clear_cookies_on_exit` (`false`), `downloads.directory` (`""` = `~/Downloads`), `downloads.ask_where_to_save` (`true`), plus the existing `session.restore_tabs` is now honoured as a real startup toggle.
- Browser essentials (S6.1):
  - **Find in page** `Ctrl+F`: inline bar above the status row with match counter, next/previous (`Enter` / `Shift+Enter` or arrows), `Esc` or `×` to close and clear highlights.
  - **Zoom** `Ctrl+=` / `Ctrl+-` / `Ctrl+0` (25%-500%, step 10%); the status row briefly shows the zoom percent. Zoom is per tab and copied to duplicated tabs.
  - **Tabs**: site favicons, tab context menu (Duplicate / Reload / Mute-Unmute / Close / Close other tabs / Close tabs to the right), middle-click a tab to close it, and **Reopen closed tab** (`Ctrl+Shift+T`, last 20). `target="_blank"` and `window.open` popups open as normal Gloom tabs (background tabs for `WebBrowserBackgroundTab`).
  - **Address bar autocomplete** from local bookmarks and history (no network); typing a non-URL query uses the configured search engine (DuckDuckGo default, Google, Bing, Yandex, Startpage, or Custom with your `https?` URL template containing `{query}`) via `general.search_engine`. The Home button uses `general.home_url` (editable in **Settings → General**); new tabs open the local Gloom start page described above. The address field intentionally has no trailing clear glyph; select-all/typing replaces the text.
  - **Downloads manager** (`Ctrl+J`): lists recent downloads from `$XDG_DATA_HOME/gloom/downloads.json` (filename, state, saved path), with Open file / Open folder / Remove from list / Clear downloads; double-click opens the file with the system handler. Removing/clearing only edits the list, never deletes files from disk.
  - **Fullscreen** `F11` and link-URL preview in the status row on hover.
- Hotkeys are configured in **Settings → Hotkeys** (or directly in the `[hotkeys]` config section). Defaults: `Ctrl+T` new tab, `Ctrl+Shift+T` reopen closed tab, `Ctrl+W` close tab, `Ctrl+R` reload, `Ctrl+L` focus address bar, `Ctrl+F` find in page, `Ctrl+J` downloads, `Ctrl+Shift+O` bookmarks, `Ctrl+H` history, `Ctrl+Tab` next tab, `Ctrl+Shift+Tab` previous tab, `Ctrl+P` save page as PDF, `Ctrl+Shift+Delete` clear browsing data, `F11` fullscreen, `Alt+P` toggle the last/first pinned app panel and `Esc` close the panel. Invalid or unsupported combinations fall back per action to these defaults; changes apply immediately after Save.
- Optional local user CSS: create `$XDG_DATA_HOME/gloom/custom.css` (default `~/.local/share/gloom/custom.css`) with plain Qt stylesheet rules; it is appended after the selected theme on startup and on settings Save. `general.custom_css_enabled` (checkbox in settings) turns it off. Imports, `url(...)`, markup and malformed/oversized files are ignored — nothing is fetched from the network and a broken file never blocks startup.
- Privacy modes set baseline defaults (`privacy.adblock_enabled`). The built-in adblock toggle in **Settings → Privacy** turns request blocking **and cosmetic element hiding** on/off and saves the choice to `privacy.adblock_enabled`; the adjacent label shows how many ad/tracker requests were blocked in the current session. A small offline blocklist and a narrow cosmetic rule set ship with the app (no downloads, no network on startup) and apply to both tabs and isolated sidebar panels. Bookmarks, history and session restore behave the same in every mode.
- Cosmetic filtering injects a validated stylesheet into matching pages: generic ad widgets (`ins.adsbygoogle`, `.adsbygoogle`) plus a few conservative YouTube selectors (`.ytp-ad-overlay-container`, `#player-ads`, `.ytd-display-ad-renderer`). It hides elements only; it does not remove ads from the video stream. The adblock toggle also controls cosmetic hiding.
- Filter lists have metadata in `gloom/adblock/lists.py` (bundled network + bundled cosmetic lists). The **Update lists** button in **Settings → Privacy** performs a background check (no UI/startup blocking); locally staged JSON files under `$XDG_DATA_HOME/gloom/filter_lists/staged/<id>.json` (and any https URL enabled in metadata) can *add* validated rules. Bad/missing lists always fall back to the bundled rules, which can never be removed by an update. No remote list endpoint is enabled by default and no DoH is used. Reload open tabs/panels to see newly added cosmetic rules.
- Bookmarks, history and the downloads list are stored as JSON under `$XDG_DATA_HOME/gloom/` (default `~/.local/share/gloom/`; `bookmarks.json`, `history.json`, `downloads.json`) with atomic writes; config stays settings-only. Clearing downloads from the manager or settings removes metadata only — files on disk are kept. Clearing cookies/cache uses QtWebEngine's per-profile cookie store/HTTP cache and never touches bookmarks, history (unless selected), or panel storage directories directly.
- The slim 56 px left sidebar ships with 8 built-in popular apps pre-pinned on a fresh config (YouTube, Telegram, WhatsApp, TikTok, Instagram, Discord, Spotify, Twitch) using original bundled brand logos in `gloom/assets/brand/`; existing user pins in older configs are preserved and only missing built-ins are appended once. The `+` button opens a quick-add picker with open tabs and 16 popular services (YouTube, Telegram, WhatsApp, TikTok, Instagram, Discord, Spotify, Twitch, X, VK, Reddit, Pinterest, Gmail, ChatGPT, GitHub, Netflix; a manual name/URL/icon dialog stays available from there); the small pin button adds the current tab in one click. Right-click an app icon to edit, enable/disable, move up/down or remove it. Pinned apps (`id`, `name`, `url`, `icon`, `order`, `enabled`) are saved under `sidebar.pinned_apps` in `~/.config/gloom/config.toml` and survive restarts. Clicking an icon opens a narrow overlay panel over the page (click it again or press `Esc` — the configurable close-panel hotkey — to close). Each panel uses an isolated persistent QtWebEngine profile under `$XDG_DATA_HOME/gloom/panels/<id>/` with a mobile-like user agent/viewport hint.
- No telemetry.
- Runtime user data is stored in XDG directories (config/data), not in this repo.
- i18n keys (469 per language in `en`/`ru` parity) cover the mascot (`avatar.tooltip`, `avatar.quip_1`..`avatar.quip_6`), new-tab start page (`newtab.*`), sidebar quick-add picker (`sidebar.*`), Websites settings and network/proxy/new-tab controls.
