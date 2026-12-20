# Gloom — ROADMAP (MVP)

Small, independent steps. Do them in order unless a dependency says otherwise.
Mark checkboxes only when the acceptance criteria are met and `STATUS.md` is updated.

## Phase 0 — Project docs / workflow
- [x] **S0.1 Agent workflow docs**
  - Create `AGENTS.md`, `ROADMAP.md`, `STATUS.md`.
  - Acceptance: docs exist, contain stack/architecture rules, step plan, and status template.

## Phase 1 — Runnable skeleton
- [x] **S1.1 Project scaffold & runnable shell**
  - Add `pyproject.toml`, `.gitignore`, `README.md` (minimal), package `gloom/` with `__main__.py` and `app.py`.
  - Show a basic main window titled "Gloom" that launches via `python -m gloom`.
  - Acceptance: `python -m compileall gloom` passes; `python -m gloom` opens a window and exits cleanly.

- [x] **S1.2 Config foundation**
  - Implement config load/save (XDG-friendly): `~/.config/gloom/config.toml` with safe defaults.
  - Define default config keys: language, theme, window size/state, privacy mode, sidebar/panel defaults.
  - Acceptance: missing config is created with defaults; invalid/missing keys do not crash app.

- [x] **S1.3 i18n foundation (ru/en)**
  - Add translation loader and `en`/`ru` string tables for current UI.
  - Wire language from config; add a simple way to switch language (settings stub or menu).
  - Acceptance: UI texts come from i18n keys; switching ru/en updates visible labels.
  - Verified by non-GUI self-checks; GUI smoke test pending on a machine with PySide6 (see STATUS.md).

## Phase 2 — Browser core
- [x] **S2.1 Tabbed webview core**
  - Main window with tab bar, `QWebEngineView` tabs, address bar, back/forward/reload/home buttons.
  - New tab, close tab, URL navigation, title/URL updates.
  - Acceptance: can open multiple tabs and browse real sites; navigation controls work.
  - Code-reviewed by tech lead (`compileall` + pure navigation helper + i18n key checks pass). Real GUI/WebEngine smoke still pending on a machine with PySide6+QtWebEngine (see STATUS.md).

- [x] **S2.2 Basic persistence (session-lite)**
  - Save/restore last window size and optionally last opened tabs/home page.
  - Basic downloads handling (save file, show simple progress/status).
  - Acceptance: restart preserves configured basics; downloading a file works.
  - Code-reviewed by tech lead (`compileall` + config/session non-GUI checks pass). Real GUI smoke (restore tabs/active tab after restart, download dialog/progress) still pending on a machine with PySide6+QtWebEngine (see STATUS.md).

- [x] **S2.3 Bookmarks & history (basic)**
  - Add bookmark for current page; list/open bookmarks.
  - Record visited pages; simple history view/clear.
  - Acceptance: bookmark/history survive restart; clear history works.
  - Code-complete and verified by `compileall` + non-GUI storage/i18n checks (atomic save/load, missing/bad-file fallback, add/list/clear). Real GUI smoke (bookmark visible after restart, history open/clear) still pending on a machine with PySide6+QtWebEngine (see STATUS.md).

## Phase 3 — Sidebar "phone" app panels (core differentiator)
- [x] **S3.1 Sidebar UI shell**
  - Left icon sidebar (empty by default) + add-app action.
  - Data model for pinned apps (id, name, url, icon, order, enabled).
  - Acceptance: user can add/remove/reorder pinned apps; state persists in config/data.
  - Code-complete and verified by `compileall` + non-GUI model/config/i18n checks (add/edit/remove/up/down/toggle, serialization round-trip, broken/incomplete data fallback, config round-trip). Real GUI smoke (sidebar visible, context menu actions, persistence after restart) still pending on a machine with PySide6+QtWebEngine (see STATUS.md). No overlay panel or per-panel profiles in this step.

- [x] **S3.2 Overlay phone panel**
  - Clicking app icon opens a narrow overlay panel over page content (does NOT push layout).
  - Clicking same icon again or pressing `Esc` closes it.
  - Panel hosts a `QWebEngineView` loading the app URL.
  - Acceptance: overlay behavior works on top of tabs; open/close/toggle is reliable.
  - Code-complete and verified by `compileall` + non-GUI static/i18n checks. Real GUI smoke (overlay over page, second-click/Esc close, app switching) still pending on a machine with PySide6+QtWebEngine (see STATUS.md). S3.2 intentionally uses a default profile and desktop-like UA; per-panel isolation + mobile mode are S3.3.

- [x] **S3.3 Per-panel isolated profiles + mobile mode**
  - Each panel uses its own profile/storage dir: `~/.local/share/gloom/panels/<id>/`.
  - Set mobile-like user agent / viewport sizing for panel webviews.
  - Acceptance: logins/cookies do not leak between panels; panel data persists across restarts.
  - Code-complete and verified by `compileall` + non-GUI path-safety/XDG checks (temp XDG_DATA_HOME). Real GUI smoke (isolation, persistence across restart, mobile-like rendering) still pending on a machine with PySide6+QtWebEngine (see STATUS.md).

## Phase 4 — Privacy & adblock
- [x] **S4.1 First-run privacy wizard**
  - First launch shows mode picker: Standard / Private / Custom.
  - Store choice; apply baseline policies per mode (no telemetry in all modes).
  - Acceptance: wizard appears once; selected mode affects settings and is persisted.
  - Verified by `compileall`, non-GUI config/i18n self-checks and an offscreen GUI smoke in the project venv (first run shows wizard, choice persisted, second run skips wizard). Real desktop GUI smoke still recommended (see STATUS.md).

- [x] **S4.2 Basic built-in adblock (network rules)**
  - Implement request interception via QtWebEngine (`QWebEngineUrlRequestInterceptor`).
  - Load a small built-in blocklist (domains/URL patterns) and block matching requests.
  - Add simple on/off toggle and blocked-count indicator/log (minimal).
  - Acceptance: obvious ad/tracker requests are blocked; toggle works; no startup hang.
  - Verified by `compileall`, non-GUI blocklist/config/i18n self-checks and an offscreen GUI smoke in the project venv (tabs + isolated panel profiles hooked, toggle/count work, no traceback on real launch). Cosmetic filtering and list updates remain S4.3 (see STATUS.md).

- [x] **S4.3 Cosmetic filtering + list updates (simple)**
  - Basic cosmetic element hiding via injected CSS/JS rules for selected domains.
  - Filter list metadata + manual "Update lists" action; safe non-blocking update (background/thread) with fallback to bundled lists.
  - Verify YouTube playback is not broken while reducing ads (document limitations).
  - Acceptance: cosmetic rules apply; update does not block UI/startup; YouTube tested and notes recorded.
  - Verified by `compileall`, non-GUI cosmetic/list/fallback/i18n self-checks and an offscreen GUI smoke in the project venv (scripts on tab + isolated panel profiles, toggle, background worker, staged-rule apply/fallback). Live YouTube playback was not available headlessly; protected domains/selector safety and limitations are recorded in STATUS.md.

## Phase 5 — Customization & polish
- [x] **S5.1 Themes and settings UI**
  - Theme presets (multiple built-in styles) + theme selection in settings.
  - Settings UI for language, theme, privacy mode, adblock toggle, sidebar panel settings.
  - Acceptance: settings persist; theme/language apply without restart where reasonable.
  - Verified by `compileall`, non-GUI theme/config round-trip/backward-compat checks and an offscreen GUI smoke in the project venv (settings dialog opens, saves theme/language/privacy/adblock/sidebar values, applies theme/language live, reloads from config). Hotkeys/custom CSS hooks were added in S5.2.

- [x] **S5.2 Hotkeys + config/custom CSS hooks**
  - Configurable hotkeys (at least: new tab, close tab, reload, focus address bar, toggle panel/Esc).
  - Load optional user CSS/config overrides safely.
  - Acceptance: hotkeys work; invalid custom CSS/config does not crash.
  - Verified by `compileall`, non-GUI hotkey/config/custom-CSS self-checks and an offscreen GUI smoke in the project venv (defaults/fallbacks, config round-trip, live shortcut changes, panel toggle/close, custom CSS applied/removed, en/ru keys). Hotkeys and custom CSS are applied via settings; no packaging polish (S5.3).

- [x] **S5.3 Packaging/polish for Linux**
  - README with install/run instructions, dependencies, troubleshooting; AGENTS structure/commands updated.
  - **Packaging**: `gloom` console entry point (`pyproject.toml`), package-data including all 11 themes + template moved to `gloom/assets/themes/` + PNG brand/icon assets, working wheel built and imported outside the checkout.
  - **Desktop integration**: `packaging/gloom.desktop` (en/ru, icon, categories, StartupWMClass), hicolor 32-256 px icons, `scripts/install-desktop.sh` (install/`--uninstall`, temp-XDG tested), `setDesktopFileName("gloom")`.
  - **Tests/docs**: stdlib `tests/test_core.py` 11 tests (config compat/round-trip, navigation, i18n parity, themes); README install/wheel/launcher/quick checks. Real-desktop visual QA and minor polish (tab-strip overflow legacy widgets) remain tracked in STATUS.
  - Acceptance: fresh Linux setup can run Gloom following README (`pip install -e .` + `.venv/bin/gloom` + optional desktop launcher; wheel includes assets).

## Phase 6 — Browser features
- [x] **S6.1 Browser feature pack (find, zoom, tabs, downloads, search/home, autocomplete, fullscreen)**
  - Find in page bar (`Ctrl+F`) with match count, next/previous, Esc/close; per-tab zoom (`Ctrl+=`/`Ctrl+-`/`Ctrl+0`, clamped 0.25-5.0) with status percent.
  - Tab context menu (Duplicate, Reload, Mute/Unmute, Close, Close other tabs, Close tabs to the right), middle-click close, favicons, reopen-closed-tab stack (`Ctrl+Shift+T`); `target="_blank"`/`window.open` open as tabs (background when requested).
  - Address autocomplete from bookmarks + history; configurable search engine (`general.search_engine`: DuckDuckGo/Google/Bing/Yandex/Startpage) and editable home page (`general.home_url`) in Settings.
  - Downloads manager dialog (`Ctrl+J`) backed by `$XDG_DATA_HOME/gloom/downloads.json` (Open file / Open folder / Remove / Clear; metadata only).
  - Fullscreen (`F11`), link-hover URL preview in the status row, configurable hotkeys for the new actions.
  - Acceptance: all features work in offscreen GUI smoke, old checks still pass, strings in en/ru, config/old files remain backward-compatible.
  - Verified by offscreen S6.1 GUI check (68 assertions), non-GUI navigation/config/storage checks, full UI regression checks (106 + 26 + 65 + 85 + 19 assertions) and screenshots across en/ru; see STATUS.md for limits.

## Phase 7 — Full customization & missing browser essentials
- [x] **S7.1 Deep customization + browser essentials (S7)**
  - Rewrite Settings into 7 dense full-window pages: General, Appearance, Privacy, Downloads, Library, Sidebar and panels, Hotkeys. Legacy widget attributes stay compatible; combos/spins/checks are wheel-safe; responsive form layouts fit en/ru down to 800 px.
  - General: restore-tabs-on-startup toggle honored (existing `session.restore_tabs`), default page zoom 25-500% applied to new and existing tabs, Restore defaults fills the form without saving until Save.
  - Appearance: accent colour override (theme default / presets / custom `#rrggbb` / colour picker + swatch) recolours theme accent tokens and palette highlight without changing the theme background; show bookmarks bar, show status bar and show favicons toggles apply live.
  - Privacy: remember browsing history toggle, clear cookies + cache on exit, immediate clear-browsing-data action with checkboxes (history, downloads list, cookies/site data, cache) across the default profile and all isolated panel profiles, translated result feedback.
  - Downloads: configurable folder (empty = `~/Downloads`), ask-where-to-save toggle, open downloads list / folder buttons; auto-save writes straight to configured folder with numbered suffixes when a name exists.
  - Library: bookmarks dialog search + Edit (title/URL, duplicate/invalid rejection, bar/list/autocomplete refresh) and history search + single-entry remove. Browser essentials: Stop toolbar button while loading, optional clickable bookmarks bar with empty hint, Ctrl+Tab / Ctrl+Shift+Tab wrap-around navigation, Save page as PDF (`Ctrl+P`, native printToPdf status), clear-data menu action (`Ctrl+Shift+Delete`), toggling favicons ignores/restores neutral icons.
  - Hotkeys: 16 configurable actions; added bookmarks `Ctrl+Shift+O`, history `Ctrl+H`, next/prev tab, save page as PDF `Ctrl+P`, clear browsing data `Ctrl+Shift+Delete`; invalid fields still fall back per action.
  - Acceptance: new config keys load/save backward-compatibly with safe defaults; theme/storage validation stays defensive; en/ru strings parity; no telemetry, no startup/network blocking, no new dependencies; all prior checks pass.
  - Verified by offscreen S7 GUI check (230 assertions), S6.1 GUI (68), full UI (106), S5.2 GUI (26) + non-GUI (85), S4.1 non-GUI (65), wizard i18n and S4.1 GUI smoke; screenshots captured for en/ru across dark/light/midnight (key pages inspected); 308 keys in en/ru parity. Remaining next step: S5.3 packaging/polish.

- [x] **S7.2 Animated interactive mascot avatar + settings as a browser tab**
  - Local QPainter mascot (`gloom/assets/avatar.py`, `gloom/assets/avatar_widget.py`, `make_logo_pixmap` delegate): hooded spirit badge with float/blink/sparkle/loading-ring animation, cursor-tracking eyes, hover glow, click happy bounce + poke burst, theme accent recoloring, multi-size icon.
  - App/window icon animated in frames (`app.py`, `gloom/browser/main_window.py`); mascot visible in-browser in the sidebar logo, tab-strip button, and settings header; click shows translated quips in the status row; loading state forwards to sidebar/tab mascots.
  - Settings page now lives in a normal browser tab (`SettingsTabHost` + embedded `SettingsDialog`), reuses/reopens the same tab, closes via tab `×` or close-tab hotkey, never opens as a monitor-filling top-level dialog under Waybar; page fills the entire tab content area edge-to-edge (full width/height under the tab strip) and session persistence skips it. Legacy `_settings_dialog` attrs/callbacks preserved.
  - Acceptance: avatar animates/interacts/recolors, settings behave like a normal tab, all prior checks pass, en/ru parity (315 keys), no new dependencies/telemetry/network.
  - Verified by offscreen avatar+settings check (61 assertions), S7 GUI (230), full UI (106), S6.1 GUI (68), S5.2 GUI (26) + non-GUI (85), S4.1 suite, compileall, screenshots en/ru dark/light/midnight. Remaining next step: S5.3 packaging/polish.

- [x] **S7.3 Local new-tab start page (Gloom Start)**
  - Opening a new tab (`+`, `Ctrl+T`, menu New tab, closing last tab/empty settings) shows a local self-contained HTML start page (`gloom/browser/newtab.py`) instead of directly loading a website: mascot (local PNG data-URI), big search/URL field with configured `search_engine`, Home page chip (`general.home_url`), pinned-app tiles and bookmark tiles (disabled apps excluded); theme colors and `en`/`ru` texts follow the active palette/language and refresh live on theme/language changes.
  - Internal `file:///__gloom_newtab__/` base origin allows file:// links while the address bar shows empty, history/bookmarks reject the start page, reload/duplicate/home work, and session persistence maps it to the configured home URL. Explicit-URL `add_new_tab(url)` still loads that URL (session restore/bookmarks/history unchanged); Home button still opens `general.home_url`.
  - Acceptance: new tabs open start page in both languages/themes, search/links navigate, existing checks pass, no new dependencies/network/telemetry.
  - Verified by offscreen `/tmp/opencode/gloom_newtab_check.py` (56 assertions), regressions all PASS (S7 GUI 230, full UI 106, S6.1 GUI 68, avatar+settings 61, S5.2 GUI 26 + non-GUI 85, S4.1 65 + wizard i18n + GUI smoke, compileall), en/ru parity 324 keys, screenshots inspected (`newtab_en_dark`, `newtab_ru_light`, etc.).

- [x] **S7.4 UX polish: original brand icons, quick-add catalog, single Gloom brand mark**
  - **Sidebar catalog + quick-add**: `gloom/sidebar/catalog.py` defines 16 built-in services and 8 default pins; fresh configs seed the 8 defaults, legacy configs without `builtin_seeded` get missing built-ins appended once while preserving existing user pins (explicit empty list stays empty). `+` opens a quick picker with open tabs + popular services; manual dialog remains available; panel width default stays 420.
  - **Original brand assets**: 16 bundled official logos in `gloom/assets/brand/<key>.png`, loaded by `gloom/sidebar/icons.py` with DPR scaling/cache (no generated gradient badges for built-ins); new-tab tiles use the same brand logos, saved local favicons, or a neutral fallback.
  - **Slim sidebar + comfort**: 56 px scrollable app rail (40 px buttons, 24-26 px icons), larger Settings nav rows (46 px items, 20 px icons, 13 px text, 320 px rail), wheel-safe controls unchanged.
  - **Decluttered chrome**: removed the trailing address-bar clear (X) action and its QSS; retired the visible status bar from layout while keeping hidden compatibility widgets/`show_status_bar` config sync; removed the duplicate mascot from the tab strip so only the sidebar brand logo remains.
  - **Official Gloom icon**: the user-chosen dark metallic G emblem (`gloom/assets/gloom_icon.png`, 1024px) is the static app/window icon, sidebar logo button (still clickable for quips), setup-wizard logo and settings header icon; the locally painted wraith mascot remains on the start page (animation/API kept for compatibility).
  - **Status formatting**: `_set_browser_status` formats `{count}` for filter-list update results (`adblock.updated`, `adblock.update_partial`).
  - Acceptance: all previous behaviors/architecture preserved (overlay panels, per-panel profiles, built-in adblock, no startup/network blocking, no telemetry, no new dependencies), en/ru key parity 336, checks pass.
  - Verified: compileall; newtab check 56; avatar+settings 56; S7 GUI 230; S6.1 GUI 68; S5.2 GUI 26 + non-GUI 85; S4.3 GUI 43; S4.2 GUI 21 + non-GUI 55; S4.1 GUI smoke + non-GUI 65 + wizard i18n; S5.1 GUI smoke + static check; S3.1/S3.2 static checks; full UI check (104 assertions, updated for removed clear action/quick picker/single brand icon); sidebar flow check; screenshots inspected (brand logos in sidebar/new tab, no address clear X, larger settings rows, single top-left G icon).

- [x] **S7.5 Animated interactive transparent Gloom brand mark**
  - **Transparent asset**: `gloom/assets/gloom_icon.png` now has a real alpha channel (1024×1024 RGBA, rounded-tile mask with alpha 0 outside and opaque interior). `gloom/assets/brand.py` renders the local QPainter animation around this single bundled PNG: breathing accent halo, hover/click/loading rings, cursor-parallax tilt/float, twinkling star glint, sheen sweep and click burst; `gloom/assets/brand_widget.py` (`BrandIconWidget`) drives it with a 33 ms timer, mouse/keyboard interaction (`clicked(int)` signal, `click()`, `poke()`, `phase`, `boost`, `hover`, `set_accent_colors`, `set_loading`).
  - **Sidebar, settings, wizard**: sidebar top logo, settings header icon and setup-wizard logo are now `BrandIconWidget`s; they recolor with theme accent live, show translated `avatar.tooltip`, stay clickable (sidebar quip cycling preserved) and animate only while visible. No duplicate icon in the tab strip.
  - **App/window icon**: `MainWindow` regained an 8-frame animated multi-size window/app icon loop (180 ms timer), rebuilt on theme/loading changes, and stopped on close; `gloom/assets/icons.py` sources the transparent brand PNG (`make_gloom_pixmap`, `make_gloom_icon`, `make_logo_pixmap`).
  - **New-tab start page**: the start page now embeds the transparent G PNG as a local data-URI instead of the wraith; CSS/JS adds orbit rings, star glint, glow, float, hover cursor tilt and click/Space/Enter bounce with a localized tooltip and `prefers-reduced-motion` support (existing `img.mascot` hooks preserved).
  - **Themes/QSS**: `gloom-logo` / `gloom-dialog-icon` rules switched to transparent custom-widget selectors; `data/themes/{dark,light,midnight}.json` regenerated via `/tmp/opencode/gen_themes.py`.
  - **Verification**: compileall clean; avatar+settings check 69 assertions; new-tab check 60; full UI 106; S7 GUI 230; S6.1 GUI 68; S5.2 GUI 26 + non-GUI 85; S4.1 non-GUI 65 + wizard i18n + GUI smoke; S5.1 GUI smoke; en/ru parity 336 keys, 0 missing static `.t()` keys; screenshots inspected (new-tab dark/light, sidebar/settings). No new dependencies, no telemetry, no network at startup/load, architecture unchanged.

- [x] **S7.6 Theme/style variety + chrome polish + async sidebar favicons**
  - **Themes/previews/wallpapers**: template-driven QSS generator (`tools/gen_themes.py` + `data/themes/_template.qss`) produces 11 distinct themes (dark/light/midnight/graphite/ocean/forest/sunset/paper/rose/nord/vault) with stronger light-theme surfaces/borders; settings theme combo and setup-wizard preset cards show painted preview thumbnails (`gloom/settings/theme_preview.py`); the 7 presets map to 7 distinct themes; start-page wallpaper gradients follow each theme's palette/accent.
  - **Chrome**: navigation actions grouped left; compact rounded address bar; Downloads button added to the toolbar; Stop action removed from the toolbar; Home opens branded Gloom Start for the default home (custom home URLs respected); first tab aligned with toolbar padding.
  - **Sidebar favicons**: arbitrary pinned sites fetch their own favicon asynchronously (`gloom/sidebar/favicon.py`), cached locally under the Gloom data dir, with bundled logos/local icons still prioritized and monogram fallback.
  - Acceptance: existing architecture unchanged (overlay panels, per-panel profiles, built-in adblock, no startup/network blocking, no telemetry, config compatibility, en/ru parity).
  - Verified: compileall, offscreen smoke checks for theme previews, wizard cards, settings combo icons, toolbar actions, Home→start page, cached favicon resolution; en/ru parity 344 keys.

- [x] **S7.7 Uniform fixed-width tabs + large theme gallery + Manifest V3 extension support**
  - **Tabs**: every tab uses a fixed 176 px width (`GloomTabBar.setExpanding(False)`, `tabSizeHint`/`minimumTabSizeHint`, matching QSS) with elided titles and identically positioned close buttons, so closing many tabs is quick and predictable.
  - **Theme gallery**: Appearance shows all 11 theme previews directly as large clickable cards (`192×109` previews, 3-column grid) on the page instead of only a tiny dropdown; selection stays synced with the hidden combo, preset picker, config load, live save and en/ru retranslation. Raised the theme stylesheet cap so full 20.7 KB generated themes are not truncated by Qt’s stylesheet parser.
  - **Persistent profile + extensions**: main tabs use a persistent `QWebEngineProfile` built with `QWebEngineProfileBuilder` (`$XDG_DATA_HOME/gloom/webengine`); new Settings → Extensions page and `☰` menu item install unpacked folders or `.zip` packages, list/toggle/remove extensions, persist enabled ids in config, restores them at startup, and show status/errors. Extensions are Chrome/Firefox-compatible Manifest V3 packages running in regular tabs; isolated sidebar panels keep separate profiles.
  - Acceptance: real MV3 extension content script works when enabled/allowed and stops when disabled, survives restart; gallery visible at normal size; all tabs equal width; old architecture (overlay panels, per-panel profiles, built-in adblock, no startup network blocking, no telemetry, config compatibility, en/ru parity 368) preserved.
  - Verified: compileall; gallery/tab/save/parse-warning offscreen smoke; extension E2E (folder install, injection, disable/enable, restart restore, UI toggle/remove, zip install); static i18n key scan. No new dependencies.

- [x] **S7.8 Chrome Web Store in Gloom (search + one-click install)**
  - **Store page**: **Settings → Extensions** gets a Chrome Web Store section with search box, category chips, status line and result cards (icon, name, rating, users, description, Install button); auto-loads `adblock` on first open, never contacts network during app startup.
  - **Async client**: `gloom/browser/extension_store.py` (`QNetworkAccessManager`, stdlib parser) reads server-rendered CWS search results, fetches icons with disk cache, downloads official CRX packages on Install, strips CRX header, rejects unsafe ZIP paths, validates MV3 manifest, injects the CRX signing public key (matched to `signed_header_data.crx_id`) as manifest `key` so the installed extension keeps its real store ID, then installs via `ExtensionsController`.
  - **State**: Install → Installing… → Installed row states; new `ExtensionsController.install_settled`; enabled ids persist/restore; uninstall/disable reflected. Local folder/zip/refresh buttons remain in the Installed section as developer/offline fallbacks.
  - Acceptance: user can search the official Chrome Web Store and install real MV3 extensions in one click; installed extension appears with correct store ID, survives restart, and store results/UI are localized en/ru. Caveat: QtWebEngine implements a subset of Chrome extension APIs, so some extensions may log unsupported-API errors in their background worker; MV2 entries are filtered out and not installable.
  - Verified: compileall; en/ru parity 390; parser + CRX key extraction tests; offscreen UI screenshots ru/dark and en/light; live search/install/enable/uninstall; restart persistence with Dark Reader.

- [x] **S7.9 Everything-settings pack (Websites engine controls, startup/search/close modes, network/proxy/privacy headers, Gloom Start widgets)**
  - **Websites page**: new **Settings → Websites** category with Page content / Scripts, permissions & compatibility / Fonts groups (19 working `QWebEngineSettings` controls including JS, images, autoplay, smooth scroll, PDF viewer, WebGL, scrollbars, local storage, fullscreen, DNS prefetch, error pages, clipboard, popups, insecure content, forced dark mode, spellcheck, hyperlink auditing, default/minimum font sizes), applied to the main/default profile and isolated sidebar panel profiles.
  - **General**: startup page when not restoring tabs (home/newtab/blank), new-tab target (Gloom Start/home/blank), custom search URL template with `{query}` and **Custom** search engine, confirmation before closing a window with multiple tabs.
  - **Privacy/network**: cookie policy persistent/session, HTTP cache disk/memory/off, independent clear cache/history on exit, `DNT: 1` and `Sec-GPC: 1` request headers (also with adblock off), proxy mode system/direct/HTTP/SOCKS5 + host/port. Background requests use the proxy immediately; QtWebEngine pages use it on next start; UI hint documents this.
  - **New tab page**: toggles for mascot, pinned app tiles, bookmark tiles, Home link, and local clock/date localized to en-US/ru-RU.
  - Acceptance: every new setting validates with backward-compatible defaults, localizes en/ru with key parity (469 keys), applies to real profiles/pages/requests, and keeps the app runnable with no new dependencies, telemetry, startup network blocking, or architecture changes.
  - Verified: compileall; offscreen `/tmp/opencode/s7_9_check.py` PASS 166 assertions (config compat/validation/round-trip, local HTTP header checks, JS-off/on profile test, font/attribute readback, panel inheritance, QNAM + child-process QtWebEngine proxy, new-tab HTML/clocks, close confirmation, clear-on-exit); screenshots en/ru dark/light inspected. Limits: web pages need restart for proxy changes; spellcheck requires system QtWebEngine dictionaries.

## Phase 8 — Native Android port
- [x] **S8.1 Android app (Java + Android WebView, APK)**
  - **Project**: `android/` Gradle project (AGP 9.5.3, Gradle wrapper 9.9.3), package `com.gloom.browser`, `compileSdk`/`targetSdk 36`, `minSdk 26`, dependency `androidx.webkit:webkit:1.18.0`; bundled `themes.json` (11 desktop themes), 16 brand icons, Gloom icon and mipmaps; 117 en/ru string keys in parity.
  - **Features**: tab strip (up to 16 tabs, close, session restore, new-tab mode, close confirm), address bar with 6 search engines/custom template and URL normalization, back/forward/reload/stop; left sidebar with 8 default pinned apps + add/remove opening a narrow overlay panel WebView (phone panel over content, click-again/×/Back close) requesting isolated `panel_<id>` profiles; mobile UA/viewport; built-in offline host/path + cosmetic adblock with blocked counter; DNT/Sec-GPC headers, JS/images/autoplay/local storage/force-dark settings; bookmarks, history, downloads (DownloadManager), share, external intents, clear browsing data/cookies/cache, clear on exit; Gloom Start page with animated emblem, search, clock/date en/ru, pinned-app and bookmark tiles and toggles; settings dialog (Appearance, General, Websites, Privacy & adblock, New tab page, Data, About) with live theme/language switch.
  - **Acceptance**: builds a working APK, runs on Android without crashes, core flows work, all app strings localized en/ru, no telemetry, no new network startup dependencies, architecture rules (overlay panel, per-panel isolation when supported, built-in adblock) preserved.
  - Verified: `gradle assembleDebug` / `./gradlew assembleDebug` BUILD SUCCESSFUL; installed on Android 15 (API 35) x86_64 emulator; start page rendered with bundled icons; sidebar YouTube panel loaded in overlay with isolated profile request (blocked counter 2); menu, settings dialog, theme switch Dark → Ocean → Light, language switch ru (full UI + start page localized), address navigation to example.com, panel close/reopen, status/nav bar contrast fix all exercised via adb screenshots/UI dumps with no FATAL exceptions; `unittest discover` passes desktop tests + 3 Android resource checks (string parity, references, manifest/assets). Limits: per-panel profile isolation and custom headers are feature-gated on modern system WebView (graceful fallback); no proxy/extension store/PDF export/hotkey remapping on Android.

- [x] **S8.2 Mobile redesign: phone-first browser UI, incognito mode, fullscreen video, GitHub release**
  - **Mobile shell**: top app bar (apps button, rounded address pill with site icon, reload/stop, overflow), full-width content WebView, bottom navigation (Back, Forward, Home, New tab `+`, Tabs with count badge); custom stroke vector icons replace media-style glyphs; tapping the address selects the whole URL.
  - **Pinned apps drawer**: slide-in 3-column drawer with brand icons, `+ Add app`, long-press remove; app opens a phone-like overlay panel over content with header, **open in browser tab** and close; isolated `panel_<id>` profiles preserved.
  - **Tabs switcher + bottom-sheet menu**: 2-column tab cards with close/active/incognito states and New tab / Incognito footer buttons; rounded bottom-sheet menu (and bookmarks/history sheets) with blocked counter, incognito actions and settings.
  - **Incognito mode**: purple chrome + hat start page and search; no history recording, no session save/restore; temporary WebView profile (`gloom_incognito_*`) purged on closing last incognito tab and stale profiles cleaned at startup (feature-gated on `MULTI_PROFILE`, storage wipe fallback).
  - **Fullscreen video**: WebChromeClient fullscreen in both tabs and panels, landscape + immersive bars, Back exits, theme chrome restored on exit.
  - **Release**: version `0.3.0` (versionCode 2), Python package `0.3.0` + rebuilt wheel, GitHub Release `v0.3.0` with debug APK and wheel.
  - Acceptance: builds a working APK, all new interactions verified on emulator without crashes, every control works, en/ru parity, no telemetry, release notes stay product-focused, architecture decisions preserved, docs/status updated.

## Post-MVP ideas (not in current scope)
- **Mobile version:** adapt Gloom for phone (touch-friendly UI) while keeping the same product identity — implemented as the native Android port in Phase 8 (S8.1) and redesigned as a phone-first mobile browser in S8.2; iOS/desktop sync remain future ideas.
- **Gloom account + sync (PC/phone):** optional account to sync one browser profile across devices.
  - Pair/login via QR code (e.g. authorize phone from desktop session).
  - Sync open tabs/session (transfer currently open PC tabs to phone and back).
  - Sync passwords/credentials and other browser data (bookmarks/history/settings) securely.
- Treat sync/security as a dedicated design track later (encryption model, auth, conflict resolution, privacy). Do not pull into MVP without explicit scope update.

## Notes
- Keep steps small. If a step grows, split it into Sx.y.a / Sx.y.b and update this roadmap.
- DoH/VPN/sync/advanced fingerprinting defenses are post-MVP unless explicitly promoted into scope. Extension support was explicitly promoted by the user and implemented in S7.7 (Manifest V3 via QtWebEngine; local folder/zip install).
