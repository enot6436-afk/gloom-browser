# Gloom — STATUS

Last updated: 2026-12-20
Updated by: Android mobile redesign + incognito + fullscreen video + v0.3.0 release

## Current state
- **Android mobile redesign + incognito + v0.3.0 release (newest; S8.2):**
  - **Phone-first UI**: replaced the desktop-style top toolbar, horizontal tab strip and permanent left icon rail with a mobile browser shell in `android/app/src/main/res/layout/activity_main.xml`: top app bar (pinned-apps button, rounded address pill with site icon, URL/search field and reload/stop, overflow button), full-width content, and a bottom navigation bar (Back, Forward, Home, New tab `+`, Tabs button with live count badge). All 20 icons are new custom stroke-style vector drawables in `res/drawable/` (replacing the old media previous/next-style toolbar icons). Address field now selects the entire URL on focus so typing replaces it (mobile-browser behaviour). Navigation buttons dim when unavailable; reload turns into Stop while loading.
  - **Pinned apps drawer**: the top-left button slides in a rounded 3-column drawer over a dimmed scrim (`apps_overlay`/`apps_drawer`, same 8 pinned apps + `+ Add app` + long-press remove), with the subtitle explaining overlay panels. Tiles respect the `show_sidebar` ("Show pinned apps button") setting. Tapping a tile opens the app's panel as a phone-like overlay WebView covering the content area without resizing it; panel header shows app icon, live page title, **Open in browser tab** (`ic_external`) and close. Panels keep isolated `panel_<id>` profiles via `WebViewCompat.setProfile`.
  - **Tabs switcher**: Tabs button opens a full-content 2-column card overlay (`tabs_overlay`/`tabs_columns`) with tab icon (brand/globe/incognito hat), host, title, per-tab close button, accent border on the active tab and incognito cards in purple; footer has **+ New tab** and **+ Incognito** buttons. Closing the last tab hides the overlay and opens a fresh normal tab.
  - **Bottom-sheet menu**: overflow button opens a custom rounded bottom-sheet dialog with icon rows (New tab, New incognito tab, Bookmarks, History, Add bookmark, Add page to pinned apps, Share page, Blocked requests counter, Close incognito tabs when present, Settings); Bookmarks/History open scrollable sheets (History has Clear history).
  - **Incognito mode**: `Tab.incognito` + temporary WebView profile `gloom_incognito_<timestamp>` via `ProfileStore`/`WebViewCompat.setProfile` (gated on `WebViewFeature.MULTI_PROFILE`). Dedicated dark-purple chrome (status/nav bars, app bar, address pill, accent, tab badge, tab-switcher card), incognito hat icon and incognito hint. Incognito pages never call `data.addHistory`, are never saved in `saveSession()` and never restored; incognito start page (`StartPage.buildIncognito`) has hat emblem, localized private note, search only (no pinned tiles/bookmarks). Closing the last incognito tab or **Close incognito tabs** calls `cleanupIncognitoSession()`: wipes cookies (`removeAllCookies` + flush) and storage (`deleteAllData`) then attempts `ProfileStore.deleteProfile`; leftover `gloom_incognito_*` profiles are purged in the background at next startup (`cleanupStaleIncognitoProfiles`, non-blocking). On Android WebView profile dirs named `Profile N` are deleted asynchronously/at next launch (verified).
  - **Fullscreen video**: retained and re-verified the WebChromeClient fullscreen implementation (`onShowCustomView` both overloads + `onHideCustomView`, fullscreen container above `android.R.id.content`, immersive system bars, sensor-landscape rotation, Back exits, `onResume` restores bars, `onDestroy` cleanup); exiting fullscreen re-applies the redesigned chrome theme. Tested with a local HTML5 Fullscreen API page on the emulator (landscape green fullscreen -> Back -> portrait UI restored with no crash).
  - **Version/release**: Android `versionName '0.3.0'`, `versionCode 2`; Python package bumped to `0.3.0` and wheel rebuilt (`dist/gloom-0.3.0-py3-none-any.whl`). GitHub Release `v0.3.0` attaches `gloom-0.3.0-android.apk` (debug build of `android/app/build/outputs/apk/debug/app-debug.apk`) and the wheel.
  - **Files**: `android/app/src/main/java/com/gloom/browser/MainActivity.java` (rewritten for mobile layout + incognito + bottom sheets + tab switcher), `StartPage.java` (incognito variant + brand icons), `ThemeManager.java` (`roundedCorners` helper for drawers/sheets), `res/layout/activity_main.xml`, 20 new `res/drawable/ic_*.xml` vector icons, `res/values/strings.xml` + `res/values-ru/strings.xml` (new keys in en/ru parity: apps button/subtitle, tabs title/new/new incognito, open in tab, close, menu incognito actions, incognito address hint/start title/note, tab title incognito; relabeled sidebar-add strings for mobile), `android/app/build.gradle`, `tests/test_android_resources.py` (new mobile layout/icon/incognito-key/version assertions), `README.md`, `ROADMAP.md`, `AGENTS.md`, `pyproject.toml`.
  - **Verification**: `./gradlew --no-daemon assembleDebug` BUILD SUCCESSFUL; `.venv/bin/python -m compileall -q gloom tools tests` clean; `.venv/bin/python -m unittest discover -s tests -v` all 15 tests pass (including `test_mobile_ui_layout_icons_and_version`). Installed on Android 15 (API 35) x86_64 emulator and exercised via adb screenshots + logcat (no FATAL exceptions): new start page with mobile chrome; apps drawer 3-column grid; YouTube panel overlay loads (blocked counter 2) and **Open in tab** opens `https://m.youtube.com/` as tab #2; bottom-sheet menu in English and Russian; incognito tab via menu shows purple chrome + hat start page + `Search in incognito`; incognito navigation to `https://example.com/` recorded nothing in `gloom_data.xml` history and created a temporary profile; **Close incognito tabs** returned to normal chrome with 1 tab and wiped profile data, and the temporary profile (Profile 2) was deleted after restart; normal history sheet listed the HTTP test page only; Settings theme change to Sunset and language switch to Русский recreated the activity with Russian menu/strings and preserved the tab; fullscreen HTML5 test page entered landscape fullscreen and exited cleanly; address-bar select-all/typing replacement verified; local test server stopped. Known limits: debug-signed APK only; incognito profile separation/purge is feature-gated on `MULTI_PROFILE` (older WebViews still omit history/session saving but share the default profile); emulator-only validation so far (no physical-device/OEM WebView QA); "Add app" pinned at bottom of drawer with empty space when few apps are pinned.
- **Android port — native Gloom for Android (S8.1):**
- **Android port — native Gloom for Android (newest; S8.1):**
  - **Project**: `android/` Gradle project (AGP `9.5.3`, Gradle wrapper `9.9.3`, Java 17), package `com.gloom.browser`, `versionName 0.2.0`, `compileSdk`/`targetSdk 36`, `minSdk 26`, single dependency `androidx.webkit:webkit:1.18.0` (Multi-Profile, custom headers, algorithmic darkening). Sources under `android/app/src/main/java/com/gloom/browser/`: `MainActivity` (tabs, toolbar, navigation, menu, sidebar overlay panels, settings dialog, browsing-data cleanup, downloads), `StartPage` (self-contained inline HTML start page with embedded data-URI brand icons), `ThemeManager` (loads 11 bundled desktop palettes from `assets/themes.json`, window/status-bar theming), `Settings` (SharedPreferences), `BrowserData` (bookmarks/history/pinned apps/session JSON), `AdBlocker` (offline host/path blocklist + cosmetic JS), `UrlHelper` (search engines, custom `{query}` template, URL normalization), `PinnedApp`, `LinkItem`. Resources: layout, 117 en/ru string keys with parity, launcher mipmaps + 16 brand drawables.
  - **Features**: tab strip (up to 16 tabs, `×`, new-tab mode Gloom Start/home/blank, session restore, close confirmation), address bar (6 engines + custom template, URL normalization, back/forward/reload/stop), menu (blocked counter, New tab, Home, Add bookmark, Bookmarks, History, Add page to sidebar, Share, Settings), left sidebar with the 8 default pinned apps + `+` add dialog (name/URL) + long-press remove, overlay panel WebView positioned over content at 62dp with mobile viewport and `ProfileStore` isolation request (`panel_<id>`), 11 themes, en/ru/system language switch (recreates activity), Start page with animated emblem, search, live clock/date localized, pinned-app/bookmark tiles and 6 new-tab toggles, bookmarks/history lists, DownloadManager downloads (runtime storage permission on API 26-28), external `VIEW` intents and `http/https` intent-filter, clear cookies/site data/cache/history, clear cookies/cache on exit, DNT/Sec-GPC headers, JS/images/autoplay/local storage/force-dark controls.
  - **Verification**: `gradle --no-daemon assembleDebug` BUILD SUCCESSFUL (2.8 MB debug APK at `android/app/build/outputs/apk/debug/app-debug.apk`; `aapt2 dump badging` confirms package/version/min/target SDK and permissions). Installed and exercised on a headless Android 15 (API 35) x86_64 emulator: start page + bundled icons rendered; YouTube sidebar panel loaded in overlay and blocked counter showed 2 blocked requests; closing panel/reopening; menu popup; Settings dialog rendered all sections; theme switch Dark → Ocean → Light applied live; language switch to Русский recreated activity with Russian toolbar/start page/tab titles; address-bar navigation to `example.com` loaded HTTPS page with title `Example Domain` and enabled Back; edge-to-edge status/navigation bar contrast fixed for light themes; no FATAL/AndroidRuntime crashes in logcat. `unittest discover -s tests -v` passes all desktop tests plus `tests/test_android_resources.py` (en/ru parity, Java/layout string refs, manifest/assets/icons). Emulator and SDK live under `/home/void/Android/Sdk` (APK can be rebuilt with `ANDROID_HOME=/home/void/Android/Sdk JAVA_HOME=/usr/lib/jvm/java-17-openjdk ./gradlew assembleDebug`).
  - **Known limits / debt**: sidebar profile isolation uses `WebViewFeature.MULTI_PROFILE` + `ProfileStore` and custom headers use `CUSTOM_REQUEST_HEADERS`; both are feature-gated by the installed System WebView and gracefully fall back (panel still opens with mobile viewport but shares the default session on unsupported WebViews). No desktop proxy modes, extension store, PDF export, or hotkey remapping on Android. Debug APK is debug-signed; release signing/AAB/Play metadata not done. Real-device (ARM, various OEM WebViews/Android 8-14) QA not done yet — only API 35 emulator. Search placeholder on narrow screens is slightly truncated in Russian. No Android instrumented/unit tests yet (logic is verified via emulator + static resource tests).

- **Linux packaging & distribution (on top of S7.9):**
  - **Installable package**: `pyproject.toml` now defines version `0.2.0`, the `gloom = "gloom.app:main"` console/graphical script, and `[tool.setuptools.package-data]` for the bundled PNG brand/icon assets plus the 11 theme JSON presets and `_template.qss`. Themes moved from repo-root `data/themes/` into the package at `gloom/assets/themes/` (`get_themes_dir()` prefers the package directory with a repo fallback; `tools/gen_themes.py` writes there), so wheels work when installed outside the checkout.
  - **Desktop integration**: `packaging/gloom.desktop` (freedesktop entry, en/ru name/comment/keywords, `Network;WebBrowser;`, `StartupWMClass=Gloom`), hicolor icons `32/48/64/128/256` generated from the transparent Gloom G (`packaging/icons/hicolor/.../apps/gloom.png`), and `scripts/install-desktop.sh` which installs the launcher/icons under `$XDG_DATA_HOME` pointing at the checkout `.venv/bin/gloom` (or `gloom` on PATH), refreshes desktop/icon caches when tools exist, and supports `--uninstall`. `app.py` sets organization name and `setDesktopFileName("gloom")` for compositor window/icon association.
  - **Docs & tests**: README now has Install on Linux / desktop launcher / wheel / quick-check sections and updated theme path; AGENTS.md updated for new structure/commands. Added stdlib `tests/test_core.py` (11 tests: config defaults, legacy merge, malformed TOML fallback, round-trip of all S7.9 keys, normalizers, navigation/search helpers, en/ru parity, bundled themes, interceptor hook).
  - **Verification**: `compileall` clean; `.venv/bin/python -m unittest discover -s tests -v` 11/11 OK; editable reinstall creates `.venv/bin/gloom`; wheel built (`gloom-0.2.0-py3-none-any.whl`, 80 files incl. 12 theme files + 16 brand assets + console entry point) and imported from an extracted wheel outside the checkout (11 presets loaded from inside wheel); `install-desktop.sh` install + `--uninstall` tested against temp HOME/XDG_DATA_HOME; S7.9 offscreen suite still PASS 166 assertions after the theme move. No new runtime dependencies, no telemetry.

- **S7.9 Websites, startup, network & new-tab settings (on top of S7.8):**
  - **Sites settings page — Settings → Websites** (new category between Appearance and Privacy, `document` icon) with three groups: *Page content* (JavaScript, automatic images, media autoplay, smooth scrolling, built-in PDF viewer, WebGL, scrollbars, local storage, fullscreen, DNS prefetch, built-in error pages), *Scripts, permissions & compatibility* (JavaScript clipboard access, pop-up windows, insecure content on HTTPS pages, forced dark mode, spellcheck, hyperlink auditing) and *Fonts* (default 8-72 px, minimum 0-48 px). All controls are translated en/ru, wheel-safe, load/save/restore defaults/retranslate cleanly.
  - **Real engine application** (`MainWindow._apply_profile_settings`): maps every `[websites]` key to `QWebEngineSettings` attributes/font sizes and applies them to the persistent main profile, the default profile and every isolated sidebar panel profile through `_install_adblock_on_profile` (panel profiles created via callback) and `_apply_all_profile_settings` on Save. Verified all 16 boolean attributes and both font sizes read back from the main profile; JS-off test kept a base page title while live-enabling JavaScript made the page script change it; isolated panel profile inherited JS-off, font size and its isolated `ForcePersistentCookies` policy. Spellcheck calls `setSpellCheckEnabled` plus `en-US`/`ru-RU` language selection; it requires system QtWebEngine spelling dictionaries (this test system has none, so Qt logs "Spellchecking can not be enabled", and the UI tooltip states the requirement).
  - **General modes**: `general.startup_page` (`home` default | `newtab` | `blank`, used when `session.restore_tabs` is off — preserves legacy home-tab default), `general.new_tab_mode` (`start` default | `home` | `blank` for `+`/`Ctrl+T`/menu New tab with no explicit URL), `general.custom_search_url` (`https?` URL template containing `{query}`, used with the new **Custom** search engine), and `general.confirm_close_tabs` (default `false`; confirmation dialog when closing a window with more than one browser tab, settings tab excluded). Empty/invalid values validate back to safe defaults.
  - **Network, cookies & tracking controls** in Settings → Privacy → *Network & tracking protection* / `[privacy]`: `cookie_policy` (`persistent` default | `session` → `NoPersistentCookies`), `cache_mode` (`disk` default | `memory` | `off` → `DiskHttpCache`/`MemoryHttpCache`/`NoCache`), `clear_cache_on_exit`, `clear_history_on_exit`, `send_dnt` (`DNT: 1`), `send_gpc` (`Sec-GPC: 1`), and proxy (`proxy_mode`: `system` | `direct` | `http` | `socks5`, `proxy_host`, `proxy_port`). DNT/GPC headers are added by the shared `AdblockRequestInterceptor` even when ad blocking is disabled; live toggling verified against a local HTTP server. Proxy uses `QNetworkProxy.setApplicationProxy`: background `QNetworkAccessManager` requests use it immediately (verified through a local HTTP proxy), and it is set before `_init_main_profile` so QtWebEngine pages use it on the next Gloom start (verified in a fresh child process loading a fake domain through the HTTP proxy). The settings hint explicitly notes the next-start requirement for web pages. Clearing cache/history on exit uses the existing per-profile/clear helpers and can be combined independently.
  - **Gloom Start widgets** (`[newtab]`): `show_mascot`, `show_tiles`, `show_bookmarks`, `show_home_link`, `show_clock` (all default `true`) exposed in Settings → Appearance → *New tab page*. The local start page omits disabled sections and adds a local JS clock/date using `en-US` / `ru-RU` locale formatting. New-tab and custom-search templates follow config changes on the next rendered start page.
  - **Config/backward compatibility**: new defaults/validation in `gloom/settings/config.py` (`COOKIE_POLICIES`, `CACHE_MODES`, `PROXY_MODES`, proxy host/port and font-size normalizers); legacy configs without the new keys load with safe defaults and round-trip without losing user values. `navigation.py` adds `custom` search engine/`normalize_custom_search_url`, startup/new-tab normalizers; `strings.py` adds en/ru keys with parity **469 keys** and 0 missing static `.t()` keys. No new QSS template rules were needed (existing group/checkbox/form/hint styles cover the new pages), no new dependencies, no telemetry, no startup network blocking; overlay panels, per-panel profiles, built-in adblock and user config remain untouched.
  - **Verification** (offscreen temp XDG, real `~/.config/gloom/config.toml` untouched): `/tmp/opencode/s7_9_check.py` PASS **166 assertions** (config defaults/legacy/invalid/roundtrip, navigation helpers, i18n parity/static keys, standalone SettingsDialog load/save/reset/ru retranslate, newtab HTML toggles/locales/custom search, MainWindow startup blank/new-tab modes/custom address search, live profile attributes/fonts/JS-off→on, local HTTP DNT/GPC on/off, cookie/cache policies, proxy QNAM + child-process QtWebEngine, isolated panel inheritance, clear-on-exit cache/history/cookies, multi-tab close decline/confirm); `compileall` clean; screenshots `s79_{general,appearance,websites,privacy}_{en_dark,ru_light}.png` inspected. Known limits: QtWebEngine pages pick up proxy changes after restart; spellcheck needs system QtWebEngine dictionaries; hyperlink auditing/force-dark/webrtc-like controls are engine-dependent.

- **S7.8 Extension store + one-click installs (previous; on top of S7.7):**
  - **Chrome Web Store UI** in **Settings → Extensions** (also `☰ → Extensions`): search field, six category chips (Ad blocking, Privacy, Passwords, Dark mode, YouTube, Productivity), loading/error/empty status, and a scrollable result list with real store icons, names, rating, user count and description. The page auto-runs the `adblock` search the first time it is opened; startup itself never touches the store.
  - **Async store client** `gloom/browser/extension_store.py` (`QNetworkAccessManager`, no new dependencies): fetches the server-rendered Chrome Web Store search page (localized automatically by Qt/Chromium locale), parses `AF_initDataCallback` data into title/description/icon/rating/users and keeps only Manifest V3 results; downloads packages from Google's official CRX update endpoint only when the user presses **Install**; caches icons under `$XDG_DATA_HOME/gloom/extensions/store/icons/`.
  - **Real extension IDs preserved**: `crx_public_key()` parses the CRX3 protobuf header and selects the proof whose SHA-256 matches `signed_header_data.crx_id` (CRX2 reads its inline key). `extract_extension_zip()` safely extracts the ZIP (path traversal rejected, MV3 manifest validated) and writes that public key into the unpacked manifest as Chromium's `key` field before calling `installExtension()`. Verified: installing uBlock Origin Lite from search stores ID `ddkjiahejlhfcafbddmgiahcphecmpfh` (previously a wrong path-derived ID) and Dark Reader stores `eimadpbcbfnmbkopoojfekhnkhdbieeh`.
  - **Install flow**: row button shows Install → Installing… → Installed; `ExtensionsController.install_settled` (new signal) clears the store's awaiting state; installed extension is auto-enabled, remembered in `[extensions] enabled_ids`, and restores enabled on restart. Disable/remove/uninstall from the installed list updates store buttons on refresh. Local **Install folder… / Install .zip… / Refresh** stay in the "Installed extensions" section as explicit developer/offline fallbacks.
  - **i18n/QSS**: 22 new en/ru keys (parity 390 keys, all non-empty); store styles (`gloom-store-list`, `gloom-store-row/icon/name/meta/desc`, `gloom-store-chip`) added to `data/themes/_template.qss` and all 11 presets regenerated (`wrote … 21661 chars`).
  - **Verified** (offscreen, temp XDG; real user config untouched): compileall; en/ru parity 390; pure parser tests on saved CWS HTML and uBlock Lite CRX (traversal rejected, manifest key derived); offline UI smoke in en/ru + dark/light screenshots; live store E2E: auto search `adblock` (10 localized results), search `ublock origin lite`, click Install downloads/extracts/installs/enables uBlock Origin Lite, row becomes Installed, config saved, later search `dark mode` works, language switch updates UI, uninstall clears config; Dark Reader store install persists across full app restart and row shows Installed in Russian. Known QtWebEngine limitation: some store extensions call Chrome APIs QtWebEngine does not implement (background service-worker errors in console); Manifest V2 packages are not supported by QtWebEngine and are filtered from results. Firefox AMO packages are not offered because they are not Chromium-compatible. Sidebar app panels remain isolated and do not load extensions.

- **S7.7 Uniform tabs + theme gallery + extension support (previous; on top of S7.6):**
  - **Uniform fixed-width tabs**: `GloomTabBar` now sets `setExpanding(False)`, elides titles and returns a constant `TAB_WIDTH = 176` from `tabSizeHint`/`minimumTabSizeHint`; QSS `QTabBar::tab` min-width matches (`148px` + padding). Every tab (short, long or many tabs; scrolling when the strip overflows) has identical width and each `gloom-tab-close` button has the same offset (`157 px` from tab left), so closing many tabs is predictable.
  - **Full-size theme gallery in Appearance**: the Appearance settings page now shows all 11 themes directly as clickable preview cards in a 3-column grid (`212×156` buttons with `192×109` crisp painted previews, names, selected accent border) instead of only a tiny dropdown. The hidden `_theme_combo` remains the data/save model and stays synced in both directions with preset changes, config loads, card clicks and retranslations (`_build_theme_gallery`, `_on_theme_card_clicked`, `_sync_theme_gallery`).
  - **Persistent main browser profile**: new `gloom/browser/extensions.py` `create_main_profile()` builds Gloom's main profile with `QWebEngineProfileBuilder` (persistent storage `$XDG_DATA_HOME/gloom/webengine`, cache under it, persistent cookies) before Chromium extension services start; normal tabs now use it via `QWebEnginePage(profile, view)`. `_profile_list()` includes it for cleanup/clear-data, and the adblock/cosmetic interceptor is installed on it. Fixes the `setExtensionEnabled` SIGSEGV that occurred with the old default/off-the-record profile.
  - **Real Manifest V3 extensions**: `ExtensionsController` wraps `QWebEngineProfile.extensionManager()`: list user extensions (built-in PDF/Hangouts filtered), install unpacked folders or `.zip` packages, enable/disable, uninstall, and persist enabled ids under `[extensions] enabled_ids` in config. Newly installed extensions auto-enable; because Qt loads installed extensions disabled at startup, enabled ids are restored asynchronously with retries once the event loop/extension loader is ready. Verified with a test MV3 content-script extension: install folder and zip, script injects when enabled, disappears when disabled, and stays enabled across a full app restart. Extensions run in regular tabs; isolated sidebar app panels keep their separate profiles.
  - **Settings → Extensions page + menu**: eighth settings category with install folder/zip, Refresh, per-extension row (name, description, enabled/disabled status + error, Enabled checkbox, Remove), status feedback; `☰` menu item opens it directly. New puzzle icon, QSS rules and en/ru strings (parity 368 keys).
  - **Theme loader fix**: raised the preset stylesheet cap from 20,000 to 100,000 chars; the expanded 20.7 KB generated theme had been truncated mid-rule, which made Qt reject the application stylesheet.
  - **Checks (offscreen, temp XDG)**: compileall clean; en/ru parity 368 keys, all 188 static `.t()` keys exist; 11 gallery cards non-null at 192×109 and full gallery visible (676×654); card/combo/preset sync; Saved theme applies live and persists with no Qt stylesheet parse warnings; MainWindow tabs all 176 px wide with close buttons all aligned and closing works; persistent profile created and adblock hooked; extension full flow (install folder, inject `data-gloom-ext=1`, disable removes injection, enable restores, restart restores enabled, UI checkbox/remove, zip install) PASS. No new dependencies, no telemetry, no startup network blocking, overlay panels/per-panel isolation/built-in adblock/config compatibility preserved.

- **S7.6 themes/styles/toolbar/favicon overhaul (previous; on top of S7.5):**
  - **Template-driven themes**: `data/themes/_template.qss` holds the shared QSS with `@TOKEN@` placeholders; `tools/gen_themes.py` generates all presets from palette+tokens. `gloom/settings/themes.py` `SUPPORTED_THEME_IDS` now lists **11 distinct themes**: dark (Crimson GX), light (Frost Light), midnight (Neon Void), graphite, ocean, forest, sunset, paper, rose, nord, vault (Private Vault). The `light` palette gained stronger surface/border contrast (`#e9eef7` window, `#f7f9fd` surface, `#c7d2e3` border, `#4f5bd5` accent) instead of flat white; every theme recolor uses its own accent tokens.
  - **Distinct styles/presets**: the 7 setup/settings presets now map to 7 different themes (classic→light, gaming→dark, neon→midnight, minimal→nord, reader→paper, focus→graphite, private→vault); Custom still keeps current fine-tune values. New en/ru theme-name strings (`settings.theme.<id>`) added in parity.
  - **Theme previews**: new `gloom/settings/theme_preview.py` paints a dependency-free miniature browser window (tab strip, toolbar, sidebar, start-page wallpaper/orbit + G) per theme (`paint_theme_preview`, `theme_preview_pixmap`, `theme_preview_icon`). Settings Appearance theme combo loads 44×26 preview icons; setup-wizard preset cards show 68×42 theme previews (custom card keeps its icon). Start-page wallpaper gradients already follow the active palette/accent, so each theme gets its own background.
  - **Toolbar/chrome**: `gloom/browser/main_window.py` nav toolbar is regrouped — Back/Forward/Reload/Home on the left, compact rounded address bar (`min-height 32`, QSS radius 15, tighter padding), then Downloads button (new `_downloads_button_action` → `show_downloads`), Bookmark, Bookmarks, and menu on the right. Stop action is no longer added to the toolbar (kept disabled/off-bar for API compatibility); Home now opens the branded **Gloom Start** page when `home_url` is the default, while custom home URLs still load normally. First tab strip left margin aligned to the toolbar padding (10 px) with `QTabBar::tab:first { margin-left: 0 }`.
  - **Async sidebar favicons**: new `gloom/sidebar/favicon.py` (`FaviconFetcher` over QNetworkAccessManager, tries `/favicon.ico` then `/favicon.png`, non-blocking, redirects, 512 KB cap, 64 px PNG cache under `$XDG_DATA_HOME/gloom/sidebar_icons/fav-<host>.png`, session failure memo). `gloom/sidebar/icons.py` `app_icon()` now resolves local saved icon → bundled brand logo → cached fetched favicon → monogram; `gloom/sidebar/widget.py` requests favicons for custom pins on rebuild and refreshes matching buttons via `icon_available`. Bundled logos and user pins untouched.
  - **Checks (offscreen, temp XDG)**: compileall clean; 11 theme previews non-null; wizard builds all 8 cards; settings theme combo has 11 non-null preview icons; toolbar action order/absence of Stop/downloads present; Home loads start page; cached favicon picked by `app_icon`; en/ru parity 344 keys. No new dependencies, no telemetry, no startup/network blocking, architecture unchanged (overlay panel, per-panel profiles, built-in adblock).
- **S7.5 animated interactive transparent Gloom brand mark (previous; on top of S7.4):**
  - **Transparent PNG**: `gloom/assets/gloom_icon.png` converted to RGBA (1024×1024, transparent outside the rounded tile silhouette via a rounded-rect mask, opaque smoky interior inside; corners alpha 0, center alpha 255).
  - **Animated brand renderer/widget**: new `gloom/assets/brand.py` (local QPainter rendering over the bundled PNG: breathing accent halo, hover/click/loading rings, cursor parallax/tilt/float, twinkling star glint near the star, diagonal sheen sweep, click burst; `gloom_brand_image`, `paint_brand_icon`, `make_brand_pixmap`, `make_brand_icon_frames`) and `gloom/assets/brand_widget.py` (`BrandIconWidget` QWidget: 33 ms loop only while visible, hover/cursor-follow, click + Space/Enter `clicked(int)` bounce, `click()`, `poke()`, `phase`, `boost`, `hover`, `set_accent_colors`, `set_loading`, `pixmap()`, `icon()` compatibility).
  - **Integration**: `gloom/sidebar/widget.py` `_logo`, `gloom/settings/ui.py` `_header_icon_label` and `gloom/privacy/wizard.py` `_logo_label` are now interactive `BrandIconWidget`s (theme accent colors refreshed live, translated `avatar.tooltip`, sidebar quip cycling preserved); settings header click also pokes the main-window quip handler. `gloom/assets/icons.py` now delegates image loading to `gloom_brand_image()` while keeping `make_gloom_pixmap` / `make_gloom_icon` / `make_logo_pixmap`. `gloom/app.py` sets the transparent brand QIcon at startup.
  - **Animated window icon**: `MainWindow._init_avatar_animation` / `_build_window_icon_frames` restore an 8-frame multi-size window icon loop (180 ms timer) built from `make_brand_icon_frames`, rebuilt on theme/loading changes, and stopped in `closeEvent`; wraith `make_avatar_icon` remains fallback.
  - **Animated new-tab G**: `gloom/browser/newtab.py` embeds the transparent G PNG data-URI (via `make_gloom_pixmap`) with orbit rings, star glint, glow, float, pointer-parallax tilt and click/Space/Enter bounce (`mascot-stage`, `mascot-tilt`, `mascot-glint`, `poked`), localized tooltip/aria label, focus-visible ring and `prefers-reduced-motion` handling; existing `img.mascot` hooks kept.
  - **Themes/QSS**: `/tmp/opencode/gen_themes.py` updated (`QWidget#gloom-logo` / `QWidget#gloom-dialog-icon` transparent rules replacing button/label logo rules); `data/themes/{dark,light,midnight}.json` regenerated (19,677 bytes each).
  - **Checks**: compileall clean; avatar+settings check 69 assertions (transparent alpha, brand frames differ, widget animation/hover/click/loading/theme recolor, animated window icon frames, settings header widget); newtab check 60 (data-URI, interactive role/tabindex/tooltip/glint/tilt/click bounce); full UI 106; S7 GUI 230; S6.1 GUI 68; S5.2 GUI 26 + non-GUI 85; S4.1 non-GUI 65 + wizard i18n + GUI smoke; S5.1 GUI smoke; en/ru parity 336 keys, 0 missing static keys. Screenshots inspected: `newtab_en_dark` (transparent G centered with dashed orbit ring, sidebar brand icon), light/midnight variants captured. No new dependencies, no telemetry, no startup/network blocking, architecture unchanged (overlay panels, per-panel profiles, built-in adblock).
- **S7.4 UX polish + official Gloom icon (previous; on top of S7.3):**
  - **Official Gloom brand mark chosen**: user supplied the dark metallic G/moon/orbit emblem; it is bundled at `gloom/assets/gloom_icon.png` (1024×1024 PNG cropped to the rounded tile with a little breathing room, 505 KB). `gloom/assets/icons.py` adds `make_gloom_pixmap(size, scale)` (smooth DPR-aware cached scaling) and `make_gloom_icon()` (multi-size QIcon 16..256); `make_logo_pixmap()` now returns this brand mark (fallback: wraith mascot). `gloom/app.py` sets the app window icon statically; `MainWindow` uses the same static brand icon for window/app icon (old animated frame loop retired; `_window_icon_frames` compat holds `[icon]`, timer stopped/None). The sidebar top logo is now a `QToolButton#gloom-logo` displaying the official icon (still clickable for the translated quip easter egg); the settings header `_header_icon_label` is a 42 px `QLabel` with the brand pixmap; the setup wizard uses the brand mark via `make_logo_pixmap`. The duplicate tab-strip mascot is gone (`_tab_avatar = None`), so only one brand icon appears at top-left (sidebar); the wraith mascot stays on the start page and its `avatar.py`/`avatar_widget.py` APIs remain intact. QSS updated for `QToolButton#gloom-logo` (transparent, subtle hover/pressed) and transparent `gloom-dialog-icon`; all 3 themes regenerated (19,874 bytes each).
  - **Original brand icons + catalog**: `gloom/sidebar/catalog.py` defines 16 popular services and 8 default pins (YouTube, Telegram, WhatsApp, TikTok, Instagram, Discord, Spotify, Twitch). Official logos are bundled as `gloom/assets/brand/<key>.png` (16 files: youtube, telegram, whatsapp, tiktok, instagram, discord, spotify, twitch, x, vk, reddit, pinterest, gmail, chatgpt, github, netflix). `gloom/sidebar/icons.py` loads these original assets with DPR-aware centered scaling/cache (`_brand_asset_pixmap`, `brand_pixmap`), and `generic_pixmap` maps catalog domains to the same assets. No generated gradient/glyph badges for built-in/catalog apps. Fresh configs seed the 8 built-in pins; older configs without `builtin_seeded` get missing built-ins appended once while existing user pins survive untouched; explicit empty pin lists stay empty; `panel_width` default stays 420. `gloom/browser/newtab.py` tiles use the same brand logos for catalog apps (fallback: saved local favicon, then monogram/star); `_links_section` accepts 2/3-tuples and ships two link sections.
  - **Slim sidebar + quick-add**: 56 px wide scrollable rail with 40 px app buttons and 24–26 px original logos; `+` opens the quick-add picker (`gloom-app-picker`: open tabs + popular built-in services + manual "custom app" entry), small pin button adds the current tab, manual add dialog remains at `add_custom_app()`/`gloom-app-dialog`. Right-click context menu preserved.
  - **Settings comfort**: Settings category rail widened to 320 px with 46 px rows, 20 px icons, 13 px labels and roomier padding/spacing (QSS regenerated); screenshots confirm comfortable click targets and clean alignment in en/ru.
  - **Decluttered browser chrome**: trailing address-bar clear (X) action removed entirely (`_address_clear_action = None` compatibility attr; clear-icon QSS rules removed from theme generator and themes); no trailing glyph in the address field. Visible status bar retired from the main layout; hidden compatibility widgets (`_status_bar`, `_loading_label`, `_download_label`, `_download_progress`) remain for status text/API checks and settings `_status_bar_check` still syncs config. `_set_browser_status(key, **kwargs)` now formats `{count}` placeholders for `adblock.updated` / `adblock.update_partial`, passed by `_on_lists_updated`.
  - **i18n**: 336 keys per language in `en`/`ru` parity (quick picker, new-tab, wraith quips). No hardcoded user-facing strings; README/ROADMAP/STATUS updated.
  - **Verification**: compileall clean; `/tmp/opencode/gloom_avatar_settings_check.py` PASS 56 assertions (updated for single static brand icon, sidebar logo click/quips, settings header brand pixmap, no duplicate); `/tmp/opencode/gloom_ui_full_check.py` PASS 104 assertions (updated for removed address clear, quick picker, single brand logo, 56 px sidebar); S7 GUI 230; S6.1 GUI 68; S5.2 GUI 26; S5.2 non-GUI 85; S4.3 GUI 43 (warmup + formatted update status); S4.2 GUI 21; S4.2 non-GUI 55; S4.1 GUI smoke + non-GUI 65; S4.1 wizard i18n; S5.1 GUI smoke + static check; S3.1/S3.2 static checks; new-tab check 56; sidebar flow check PASS. Screenshots inspected: `main_no_clear.png` (official G icon top-left, official brand logos in sidebar, no clear X), `settings_nav_en.png` (single G icon in header, 46 px category rows), new-tab en/ru dark/light/midnight, sidebar flow/quick picker. Icon concept variants generated earlier remain only under `/tmp/opencode/icon_variants/` and are not used in production. Remaining next step: S5.3 packaging/polish.
- **S7.3 local new-tab start page "Gloom Start" (previous; on top of S7.2):**
  - **New module `gloom/browser/newtab.py`**: `build_newtab_html(config, translator, colors=..., hotkeys=...)` returns a complete self-contained HTML page (inline CSS/JS, local QPainter mascot PNG embedded as a data-URI, zero external assets and zero network calls on load). It shows a greeting/subtitle, a large search/URL field (uses configured `general.search_engine` template; supports explicit URLs/domains or search queries), a **Home page** link (`general.home_url`), up to 12 enabled pinned-app tiles and up to 12 bookmark tiles with monogram/star badges and host labels; disabled apps and unsafe schemes are skipped. All visible strings come from `en`/`ru` keys (`newtab.greeting`, `newtab.subtitle`, `newtab.search_placeholder`, `newtab.search_button`, `newtab.home_page`, `newtab.pinned_apps`, `newtab.bookmarks`, `newtab.no_links`, `newtab.footer_hint` using the configured new-tab/address hotkeys), and colors follow the active theme palette/accent. Base URL `file:///__gloom_newtab__/` gives the page a local origin so `file://` bookmarks/apps also open from it.
  - **`MainWindow` integration (`gloom/browser/main_window.py`)**: `add_new_tab()` with no explicit URL (the `+` button, `Ctrl+T`, menu New tab, closing the last tab or closing an empty settings tab) now opens the start page instead of loading the home URL; `add_new_tab(url)` keeps loading explicit URLs for session restore/history/bookmarks/popups. Start pages are detected by flag/URL, clear the address bar, show `<New tab> - Gloom` as the window title, are excluded from history recording and bookmarking, reload via `_load_start_page`, duplicate as fresh start pages, and are mapped to the configured home URL in `_collect_session_tabs()` (config stays clean). `_refresh_start_pages()` rerenders open start pages on language/theme changes (`_retranslate_ui`) and keeps localized tab titles; `go_home()` still opens `general.home_url`.
  - **i18n**: 9 new `newtab.*` keys in both `en` and `ru`; key parity now 324 per language.
  - **Verification**: new offscreen `/tmp/opencode/gloom_newtab_check.py` PASS **56 assertions** (opening via `add_new_tab()`/`+`, URL/address/title/history behavior, mascot data-URI, greeting/placeholder/button/tiles/home chip en+ru, pinned app/bookmark/disabled filtering, form navigation, reload/duplicate start and normal page, per-tile navigation, language switch rerender + footer with hotkeys, theme switch recolors accent/bg, closing last tab -> start page, session mapping to home URL, `go_home()` unaffected; screenshots `newtab_{en,ru}_{dark,light,midnight}` inspected). Regressions all PASS: S7 GUI 230, full UI 106, S6.1 GUI 68, avatar+settings 61, S5.2 GUI 26, S5.2 non-GUI 85, S4.1 non-GUI 65, wizard i18n, S4.1 GUI smoke, `python3 -m compileall -q gloom`, en/ru parity 324 (no missing static `.t()` keys). No new dependencies, no telemetry, no network at startup/page load, no architecture changes. Next roadmap step remains S5.3 packaging/polish.
- **S7.2 animated mascot avatar + settings-as-tab (previous; on top of S7):**
  - **Avatar assets/widgets**: new `gloom/assets/avatar.py` (QPainter vector "Gloomling" — hooded shadow spirit in neon gradient badge with glowing eyes, smile/cheeks, antenna sparkles, hover glow, loading arc, click burst; `paint_avatar`, `make_avatar_pixmap`, multi-size `make_avatar_icon`, `avatar_colors_from_palette`; all local, no image files/network) and `gloom/assets/avatar_widget.py` (`AvatarWidget` QWidget: ~30 fps idle bob/blink/sparkle loop driven by a 33 ms QTimer, deterministic blink, cursor-tracking pupils while hovered/moved, happy bounce decay, click/Space/Enter poke with `clicked(int)` signal, `set_loading()`, `set_accent_colors()`/`refresh_colors()`, cached `pixmap()` for legacy QLabel checks, `WA_TranslucentBackground`). `gloom/assets/icons.py` `make_logo_pixmap()` now delegates to the mascot (same API). `gloom/app.py` sets the app window icon to the mascot at startup.
  - **In-browser integration (`gloom/browser/main_window.py`, `gloom/sidebar/widget.py`, `gloom/settings/ui.py`)**: sidebar logo `_logo` is an `AvatarWidget` (size 44/42, clickable -> `avatar_poked` -> localized quip status; `refresh_logo`/theme retranslate recolors it and updates tooltip); tab strip gets a 32 px `gloom-tab-avatar` at the left of the tabs; settings header `_header_icon_label` is an `AvatarWidget`. `MainWindow` animates `QIcon` frames (8 phases, 180 ms timer) as window/application icon, rebuilds frames on theme/accent/loading changes, recolors tab/sidebar/settings mascots from the active palette, forwards loading state to sidebar/tab mascots, cycles 6 localized quips (`avatar.quip_1..6`) on click, and stops the icon timer on `closeEvent`. New i18n keys `avatar.tooltip` + `avatar.quip_1..6` in both `en`/`ru` (315 keys per language, parity).
  - **Settings as a normal browser tab**: new `SettingsTabHost` (`gloom-settings-tab-host` QSS rule added to all themes) hosts an embedded `SettingsDialog(embedded=True, on_close=...)` as a real tab in `_tabs`/`_tab_bar` with localized title (`settings.title`), settings gear icon and the same close button as other tabs. `show_settings()` adds/reuses the tab (never duplicates), switches to it and jumps to `page`; `reject()`/Cancel and `accept()`/Save (after applying settings) hide the page and call `_close_settings_tab()`; closing via tab `×`, middle-click or `close_current_tab`/`Ctrl+W` removes only the tab while keeping the dialog instance reusable; if no tabs remain a home tab opens. The page is parented inside the browser window (not a top-level dialog, not full monitor/under Waybar), fills the entire tab content area edge-to-edge (full width/height under the tab strip); `current_view()` ignores the settings host; `_collect_session_tabs()` skips it; theme/favicon/zoom loops skip it; `_on_current_tab_changed`/`_retranslate_ui` keep the localized settings window title; search/favicon/zoom/navigation flows stay safe. Legacy `_settings_dialog` attributes, callbacks, 7 pages preserved; page now stretches full tab width/height.
  - **Verification**: new offscreen `/tmp/opencode/gloom_avatar_settings_check.py` PASS **61 assertions** (app/window icon, frame differences, sidebar/tab/settings mascots present, animation phases advance, icon frames change, click/poke/quip/hover/boost decay/loading, theme recolor; settings opens as tab, title/close button, not top-level, fills whole tab content area edge-to-edge, switching away/back, reuse no duplicate, close button/Ctrl+W/Save all close tab, session collection skips settings, ru retranslation of tab/avatar tooltips, 18 screenshots en/ru dark/light/midnight). Regressions all PASS: S7 GUI 230, full UI 106, S6.1 GUI 68, S5.2 GUI 26, S5.2 non-GUI 85, S4.1 non-GUI 65, S4.1 wizard i18n + GUI smoke, `python3 -m compileall -q gloom`, en/ru key parity 315 (no missing static `.t()` keys). Screenshots inspected: mascot in sidebar/tab strip, settings tab full window with edge-to-edge page (dark/light/midnight, en/ru). No new dependencies, no telemetry, no network/startup blocking, no architecture changes (overlay panel/per-panel profiles/intact). mascot drawing uses a few fixed dark/gradient colors in its body while badge/eyes/cheeks/rim follow theme accents; next roadmap step remains S5.3 packaging/polish.
- **S7 deep customization + browser essentials (previous; on top of S6.1):**
  - **Settings rewritten into 7 full-window pages** (`gloom/settings/ui.py`): General (browser style preset, language, search engine, home page, restore-tabs toggle, default zoom 25-500%, Restore defaults button), Appearance (theme, accent color preset/custom hex/color picker with swatch + hint, bookmarks bar/status bar/favicons checkboxes, custom CSS), Privacy (privacy mode, adblock toggle/stats + Update lists, remember history, clear cookies/cache on exit, Clear browsing data checkboxes history/downloads list/cookies/cache + result label), Downloads (downloads folder + Browse, ask-where-to-save, open downloads list/folder buttons), Library (open bookmarks/history + hints), Sidebar and panels (show sidebar + panel width), Hotkeys (all 16 actions). Legacy widget attributes are preserved; combos/spins/checks are wheel-safe; QFormLayouts use `WrapLongRows` so English and Russian fit an 800 px offscreen screen without clipping; `show_page(key)` jumps to a page and `_fit_to_screen()` still caps to the screen.
  - **New config keys (defaults/validation in `gloom/settings/config.py`, backward compatible)**: `general.accent_color` (`""`), `general.default_zoom` (`100`, clamped 25-500), `general.show_bookmarks_bar` (`false`), `general.show_status_bar` (`true`), `general.show_favicons` (`true`), `privacy.remember_history` (`true`), `privacy.clear_cookies_on_exit` (`false`), `downloads.directory` (`""` = `~/Downloads`, normalized absolute only), `downloads.ask_where_to_save` (`true`). Existing `session.restore_tabs` is now preserved by `_sync_session_config()` instead of forced true, so the startup toggle works (false opens the home page).
  - **Appearance live apply**: `gloom/settings/themes.py` adds `normalize_accent_color`, accent token recolouring and contrast-aware on-accent calculation; `ThemePreset.accent_colors` loads from bundled JSON metadata; `apply_theme(..., accent_color=...)` keeps theme background while recoloring accent/highlight tokens in QSS and QApplication palette; `app.py` passes saved accent at startup. Toggles apply bookmarks bar/status bar/favicons (off = neutral globe icon; `_on_icon_changed` ignores favicons while off); default zoom applies to existing tabs on save and to every new tab (`_gloom_zoom` stored).
  - **Browser essentials in `gloom/browser/main_window.py`**: Stop toolbar action enabled only while the current tab is loading (`_gloom_loading` per view, updated on load start/finish/stop/tab change); optional bookmarks bar widget (`gloom-bookmarks-bar`, rebuilt from storage, max 40 buttons, truncated title with full tooltip, click opens in current tab, empty hint, refreshed on bookmark add/edit/remove/language); Ctrl+Tab / Ctrl+Shift+Tab actions and wrap-around `next_tab`/`prev_tab`; Save page as PDF (`Ctrl+P`, `QFileDialog`, `page().printToPdf`, `pdfPrintingFinished` -> `pdf.saved`/`pdf.failed` status); Clear browsing data action/menu (`Ctrl+Shift+Delete`) opens Settings -> Privacy; `clear_browsing_data()` optionally clears history, downloads metadata, cookies/cache for default profile and all isolated panel profiles (`_profile_list`/`_clear_profile_data`), defensively; `clear_cookies_on_exit` runs in `closeEvent`; history recording gated by `remember_history`.
  - **Library dialogs**: bookmarks dialog gained search field and Edit dialog (title + URL prefills, `update_bookmark` storage helper, duplicate/invalid (`about:blank`) rejection with inline error, refreshes list/bar/autocomplete); history dialog gained search field and single-entry Remove (`remove_history_entry`), both with translated no-match placeholders. Bookmarks/history storage helpers were added to `gloom/browser/storage.py`.
  - **Downloads**: `_downloads_dir()` uses configured `downloads.directory` (`resolve_download_dir` helper with `~/Downloads` fallback); `_on_download_requested` skips the save dialog and writes straight to the configured folder when `ask_where_to_save` is false, still records metadata; Settings Downloads page can browse/choose folder and trigger open downloads list/folder (settings dialog gained optional keyword callbacks while keeping old signature compatible).
  - **Hotkeys**: `gloom/settings/hotkeys.py` expanded to 16 actions: added `bookmarks=Ctrl+Shift+O`, `history=Ctrl+H`, `next_tab=Ctrl+Tab`, `prev_tab=Ctrl+Shift+Tab`, `save_pdf=Ctrl+P`, `clear_data=Ctrl+Shift+Delete` (existing 10 unchanged). Applied live on save; menu/action shortcuts wired; per-field invalid fallback preserved.
  - **i18n/QSS/icons**: `gloom/i18n/strings.py` now has 308 keys per language (en/ru parity, no placeholder mismatches); new stop/document/search/palette icons in `gloom/assets/icons.py`; `/tmp/opencode/gen_themes.py` extended with bookmark-bar/swatch/settings-info/result styles and `accent_colors` metadata; `data/themes/{dark,light,midnight}.json` regenerated.
  - **Verification**: new offscreen `/tmp/opencode/gloom_s7_gui_check.py` PASS **230 assertions** (settings structure/7 pages/wheel-safety/show_page/ru retranslate; restore tabs + zoom persistence/application; accent presets/custom/picker/reset default + palette/QSS; bookmarks bar render/click/empty/live refresh; bar/status/favicon toggles; remember history; clear data none/ok/fail + fake profile cookie/cache counters; clear on exit helper + closeEvent; settings dialog callbacks; downloads folder browse/auto-save/ask/cancel/record/open-folder; bookmarks search/edit duplicate+invalid+saved/remove; history search/no-match/remove/clear; sidebar width; all 16 hotkeys default/save/live/fallback + next/prev wrap; stop action; PDF export + save/cancel; ru action/dialog labels; 42 screenshots en/ru across dark/light/midnight captured, key pages inspected). Regressions all PASS: `gloom_s61_gui_check.py` 68, `gloom_ui_full_check.py` 106, `gloom_s52_gui_check.py` 26, `gloom_s52_check.py` 85, `gloom_s41_check.py` 65, `gloom_s41_wizard_i18n_check.py`, `gloom_s41_gui_check.py`, `python3 -m compileall -q gloom`, static `.t()` key scan (0 missing), en/ru placeholder parity (308 keys). No new dependencies; no telemetry; no startup/network blocking changes; no architecture changes.
- **S6.1 browser feature pack (added on top of the UI/settings/setup pass):**
  - **Find in page** (`Ctrl+F`, configurable): inline `_find_bar` above the status row with `QLineEdit`, match counter (`1 of 23` / `No matches`), prev/next buttons (`Enter`/`Shift+Enter`), `Esc`/`×` closes and clears highlights. Results come from QtWebEngine's `findText` + `findTextFinished`; search re-runs when switching tabs while the bar is open.
  - **Zoom**: `Ctrl+=` / `Ctrl+-` / `Ctrl+0` (also `Ctrl++`), per-tab factor clamped 0.25-5.0, step 0.1, status row shows `Zoom: 110%`. Duplicated tabs and popup-created tabs inherit the source tab zoom.
  - **Tabs**: site favicons via `iconChanged` (`_on_icon_changed`), context menu (Duplicate tab, Reload tab, Mute/Unmute tab, Close tab, Close other tabs, Close tabs to the right), middle-click close on the tab bar, closed-tab stack (last 20 loaded http/https/file URLs) with Reopen closed tab (`Ctrl+Shift+T`) and a translated empty-stack status. A lazy `GloomWebView` subclass handles `createWindow` (target=_blank/`window.open` open as tabs, background for `WebBrowserBackgroundTab`), mouse Back/Forward buttons, and Esc inside the page to close the find bar.
  - **Address bar**: local autocomplete (`QCompleter` + `QStringListModel`, contains match, max 200 unique URLs from bookmarks then history, refreshed on FocusIn; no network/search suggestions). Typing a non-URL query uses `general.search_engine` (DuckDuckGo default, Google, Bing, Yandex, Startpage) via `navigation.search_url_template()`. `general.home_url` is now editable in **Settings → General → Home page** (normalized with `normalize_home_url`, safe fallback).
  - **Downloads manager** (`Ctrl+J`): dialog with translated header/list and buttons Open file / Open folder / Remove from list / Clear downloads / Close; double-click opens the file; missing files report a translated status. Metadata is persisted in `$XDG_DATA_HOME/gloom/downloads.json` (`gloom.browser.storage.record_download/load_downloads/remove_download/clear_downloads`, atomic writes, max 200 entries, cancelled/failed/completed states; finishing an `in_progress` entry updates it in place). File writing is still done by QtWebEngine; remove/clear never delete files on disk.
  - **Fullscreen** `F11` via `toggle_fullscreen()`; **link URL preview** on hover through `page().linkHovered` (restores loading/ready text on leave).
  - New config keys (backward-compatible defaults): `general.search_engine = "duckduckgo"`; hotkeys `reopen_tab = Ctrl+Shift+T`, `find_in_page = Ctrl+F`, `downloads = Ctrl+J`, `toggle_fullscreen = F11` (old configs are filled by `_merge_config`; invalid values fall back safely). Settings General has Search engine combo + Home page field; wheel over these controls scrolls the page instead of changing values; Hotkeys page lists the 4 new actions.
  - New `download` vector icon for the downloads dialog header. `en`/`ru` tables grew to 218 keys each in parity (no placeholder mismatches); new find-bar QSS (`.gloom-find-bar`, edit, count, buttons) added to the theme generator and all `data/themes/*.json` regenerated.
  - **Verification**: new offscreen `/tmp/opencode/gloom_s61_gui_check.py` — 68 assertions PASS (find bar en/ru + no-results + Esc, zoom in/out/reset/clamp/percent, link hover, tab menu/duplicate/mute/unmute/middle-click close/reopen/close others/close right, `createWindow` foreground + background tabs, autocomplete bookmarks+history, search engine routing, fullscreen toggle, downloads dialog add/list/missing/remove/double-click/clear, settings search/home/new hotkeys round-trip + live shortcut application + home behavior). Pure checks PASS (navigation helpers, config defaults/fallbacks, downloads storage). Existing checks still PASS: `gloom_ui_full_check.py` 106, `gloom_s52_gui_check.py` 26, `gloom_s52_check.py` 85, `gloom_s41_check.py` 65, `gloom_s41_wizard_i18n_check.py`, `gloom_s41_gui_check.py` (scratch monkeypatch updated for the 3-arg `create_app` signature), `compileall`, real-launch probe (no traceback; modal wizard waits). Screenshots inspected: find bar en/ru, tab context menu, downloads dialog, settings General en/ru + new Hotkeys rows. Tests changed only scratch scripts under `/tmp/opencode`; no new dependencies.
- **UI / onboarding pass (intermediate-rough shell, polished settings + setup wizard):**
  - Main window chrome follows the Opera GX / Firefox-inspired direction: full-height left sidebar, standalone top `_tab_bar` strip (`_tabs` pages-only with hidden internal tab bar), navigation toolbar below the tabs, stretched address bar with a hamburger `_menu_button`/`_hamburger_menu` replacing the text `QMenuBar`. Tab width is capped at 200 px (`GloomTabBar.tabSizeHint`) so long titles never stretch across the window; the overlay app panel opens below the toolbar (still an overlay, never pushes content).
  - Bottom-right status controls (adblock pill/count, Update lists, language buttons) are hidden in the main window; their behavior lives in Settings. Legacy widgets/attrs remain as hidden objects for API compatibility. Existing sidebar tooltip labels/actions still work.
  - **Settings** is now a browser-style full-window page styled from the theme: top bar (icon/title/subtitle), left category rail (General / Privacy / Sidebar and panels / Hotkeys) with icons, centered card column per page and fixed footer hint + Save/Cancel. Mouse wheel over combos/spinboxes scrolls the settings page instead of changing values, and nav/header icons re-tint on live theme changes. General page has a "Browser style" preset picker that fills theme/privacy/adblock/sidebar/panel-width controls (Save still required); manual edits flip it back to Custom.
  - **First-run setup wizard** (`PrivacyWizard` + `show_setup_wizard`; `show_privacy_wizard` kept as a compatibility wrapper) now offers 7 ready-made browser styles + Custom: Classic, Gaming GX, Neon Night, Minimal, Reader, Work & Focus, Private Vault. Each card maps to theme/privacy mode/adblock/sidebar/panel width; the right panel fine-tunes language, theme, Standard/Private/Custom privacy cards, adblock, sidebar visibility and panel width. Language switches preview live inside the wizard; manual fine-tune switches to Custom. Accept applies theme/language/privacy/adblock/sidebar/width, saves config and re-applies theme/language before the main window opens; "Choose later" still leaves config unset for next launch.
  - New `gloom/settings/presets.py` (stdlib-only preset definitions + `matching_preset_id`), new icons (gamepad, bolt, window, briefcase), and `en`/`ru` strings in parity (167 keys each). No new config keys were added: presets only fill existing `general`/`privacy`/`sidebar` values.
  - Offscreen verification: 106-assertion UI full check PASS (scratch assertions updated for `_tab_bar` and wizard sizing), 26-assertion S5.2 GUI check PASS, new setup/settings combined check 19/19 PASS, wizard i18n/preselect check PASS, S4.1/S5.2 non-GUI checks PASS; dark/light/midnight + RU wizard and settings screenshots inspected.
- S1.1 scaffold is in place (runnable package shell, `python -m gloom` entrypoint).
- S1.2 config foundation is implemented and verified by tech lead:
  - XDG-aware config path: `$XDG_CONFIG_HOME/gloom/config.toml` or `~/.config/gloom/config.toml`.
  - Safe load with defaults + type/value validation; missing config is created with defaults.
  - Broken/incomplete/invalid config does not crash loading; missing/invalid keys fall back to defaults.
  - Atomic save (`tempfile` + `fsync` + `os.replace`).
  - App loads config on startup and uses window width/height/maximized from config.
  - App saves window size/state to config on close.
- S1.3 i18n foundation is implemented and verified by tech lead:
  - Stdlib-only loader (`gloom/i18n/`) with `en`/`ru` string tables for all current UI texts.
  - Startup language is read from `general.language` in config; unknown values fall back to `en`.
  - Minimal language switcher in the shell updates visible texts immediately and persists the choice to config.
  - No user-facing literals remain in core UI code (`gloom/app.py`); all texts go through i18n keys.
- S2.1 tabbed webview core is implemented and code-reviewed by tech lead (GUI smoke pending in a PySide6+QtWebEngine env):
  - `gloom/browser/main_window.py` provides the main browser window with `QTabWidget` + per-tab `QWebEngineView`.
  - Navigation toolbar has New Tab, Back, Forward, Reload, Home and an address bar.
  - New tab / close tab work (tab close button + menu actions; `Ctrl+T`/`Ctrl+W` shortcuts wired). Closing the last tab opens a fresh home tab.
  - Address bar navigates on Enter; non-URL input is normalized (URL/domain/localhost -> https, otherwise DuckDuckGo search) via pure helper `gloom/browser/navigation.py`.
  - Tab title and address bar sync on navigation/title changes; loading status label updates on load start/finish.
  - Language switcher (menu + in-window buttons) remains available and persists `general.language`; window size/state load/save remains wired.
- S2.2 basic session-lite persistence + downloads is implemented and code-reviewed by tech lead (GUI smoke pending in a PySide6+QtWebEngine env):
  - Config stores `general.home_url` and a `session` section (`restore_tabs`, `last_tabs`, `active_tab_index`) with safe defaults and backward-compatible validation/coercion.
  - On startup, `MainWindow` restores last opened tabs (URL list) and active tab index when available; invalid/missing values fall back to home/defaults.
  - On close, `MainWindow` saves window size/state plus current tab URLs and active tab index to config atomically.
  - Home navigation uses configured `general.home_url` (default `https://duckduckgo.com/`).
  - Basic downloads handling: `QWebEngineProfile.downloadRequested` prompts with `QFileDialog.getSaveFileName`, accepts download to selected path, and shows simple status/progress in the status row.
- S2.3 bookmarks & history (basic) is implemented and code-verified (GUI smoke pending in a PySide6+QtWebEngine env):
  - New stdlib-only `gloom/browser/storage.py` stores JSON under the XDG data dir (`$XDG_DATA_HOME/gloom/`, fallback `~/.local/share/gloom/`), with atomic writes (temp + `fsync` + `os.replace`) and safe fallback for missing/bad files.
  - Bookmarks: `bookmarks.json` entries (`id`, `title`, `url`, `created_at`); duplicate URL bookmarks are updated, not duplicated. UI: toolbar/menu "Bookmark this page" (`Ctrl+D`), "Open bookmarks", simple list dialog with Open / Open in new tab / Remove / Close, plus double-click to open in current tab.
  - History: `history.json` entries (`url`, `title`, `visited_at`, newest first, capped at 1000). Visits are recorded on URL change and again on load finish to capture the final title. UI: History menu with simple list dialog (Open / Open in new tab / Clear history / Close, double-click to open in current tab) and a direct "Clear history" menu action.
  - `config.toml` is unchanged by S2.3: it remains settings/session only; no visit history is written into config.
  - All new UI strings are in `gloom/i18n/strings.py` for both `en` and `ru`; no hardcoded user-facing text added to core UI.
- S3.1 sidebar UI shell is implemented and code/non-GUI verified (GUI smoke still pending):
  - New stdlib-only `gloom/sidebar/model.py`: `PinnedApp` (`id`, `name`, `url`, `icon`, `order`, `enabled`) plus defensive add/edit/remove/reorder/enable helpers, app-URL normalization, dedupe, ordering (`0..n-1`) and TOML-safe serialization.
  - New `gloom/sidebar/widget.py`: narrow (56 px) left icon strip, empty by default, with a `+` add-app button and a per-app context menu (edit, enable/disable, move up/down, remove). Clicking an icon only selects it and shows a translated status message — **no webview/overlay panel in S3.1** (that is S3.2).
  - `gloom/settings/config.py` now validates `sidebar.pinned_apps` through the shared model. Old configs without a `sidebar` section still load; incomplete/broken/duplicate entries fall back safely instead of crashing.
  - `gloom/browser/main_window.py` embeds the sidebar in the central layout to the left of the tabs; sidebar status messages reuse the existing status label, and language switching retranslates the sidebar too.
  - State is written immediately to `sidebar.pinned_apps` in the XDG config on every change, and again on close via the existing `closeEvent` save.
- S3.2 sidebar app overlay panel is implemented and code/non-GUI verified (GUI smoke still pending):
  - New `gloom/sidebar/panel.py`: `SidebarAppPanel` is a narrow `QFrame` overlay with a minimal header (translated app title + close button), status label, and `QWebEngineView` that loads the pinned app URL.
  - Panel is a manually positioned child of a new content host widget; it is NOT added to any layout, so opening/closing/resizing it does not push or resize the tabs/web page.
  - Clicking an enabled sidebar app now emits `app_activated(app_id)`; the main window opens the panel, clicking the same icon again closes it, and `Esc` (window-scoped shortcut) closes the active panel. Clicking a different app reuses the panel and loads that app's URL (simple, predictable switching for S3.2).
  - The sidebar button checked state tracks the open panel; edits/removes/disables of the currently open app close the panel or keep its title/URL source in sync.
  - New translated keys in `gloom/i18n/strings.py` for both `en` and `ru`: panel close tooltip/title, opened/closed status, and unavailable-app closed status.
- S3.3 per-panel isolated profiles + mobile mode is implemented and code/non-GUI verified (GUI smoke still pending):
  - `gloom/browser/storage.py` now exposes `sanitize_panel_id`, `get_panels_dir`, and `get_panel_profile_dir(app_id)` for XDG-aware per-panel storage paths (`$XDG_DATA_HOME/gloom/panels/<id>/`, fallback `~/.local/share/gloom/panels/<id>/`).
  - `gloom/sidebar/panel.py` creates a dedicated `QWebEngineProfile` + `QWebEnginePage` per pinned app id (cached in the panel). Each profile uses a stable storage name, `ForcePersistentCookies`, and isolated persistent storage/cache/download paths under that app's panel dir.
  - Panel webviews use a mobile-like user agent and a narrow minimum webview size as a minimal phone-like viewport hint. The overlay geometry remains narrow and does not resize page content.
  - Switching apps swaps the webview to that app's isolated page/profile, so cookies/logins/storage do not leak between panels and do not use the normal-tab default profile. Reopening the same app keeps its page/profile within the running session; on restart the same on-disk profile dir is reused for persistence.
  - No new dependencies and no new user-facing strings were added.
- S4.1 first-run privacy wizard is implemented and verified by non-GUI checks plus an offscreen GUI smoke in the project venv:
  - New stdlib-only `gloom/privacy/modes.py`: explicit `standard`/`private`/`custom` modes plus an `unset` sentinel; `normalize_privacy_mode()`, `wizard_completed()`, `needs_privacy_wizard()`, `apply_privacy_mode()`, `policy_for_mode()`, `policy_from_config()` and a small frozen `PrivacyPolicy` (no telemetry in any mode) as the foundation for S4.2/S5.1.
  - New `gloom/privacy/wizard.py`: local modal `PrivacyWizard` dialog with three radio choices, translated titles/descriptions/buttons, legacy-mode preselection, and `show_privacy_wizard()` returning the confirmed mode or `None`.
  - `gloom/settings/config.py` now stores `privacy.mode`, `privacy.wizard_completed` and `privacy.adblock_enabled` (baseline hint for S4.2); invalid/missing/reset values normalize to `unset`, so the wizard is offered again instead of silently assuming a mode. Old configs without these keys still load.
  - `gloom/app.py` shows the wizard once before the main window, persists the choice atomically via `save_config`, and continues safely if the dialog is dismissed or unavailable. No network/DoH work; no adblock or settings UI in this step.
  - New `privacy.wizard.*` keys were added to both `en` and `ru` in `gloom/i18n/strings.py`; no hardcoded UI text in the wizard.
  - Minimal compatibility fix found during GUI smoke: `QShortcut` was imported from `PySide6.QtWidgets` in `gloom/browser/main_window.py`; on the installed PySide6 6.12 it lives in `PySide6.QtGui`. Moved the import so the existing S2-S3 UI can start.
- S4.2 basic built-in adblock (network rules only) is implemented and verified by non-GUI checks plus an offscreen GUI smoke in the project venv:
  - New stdlib-only `gloom/adblock/blocklist.py` ships a small offline blocklist (~35 known ad/tracker domains + conservative URL path patterns) with protection for YouTube/essential first-party assets; top-level navigations are never blocked.
  - New `gloom/adblock/interceptor.py` provides `AdblockRequestInterceptor` (QtWebEngine) which blocks matching subresource requests, counts them per session and emits a signal for the UI.
  - The same interceptor is installed on the normal tab profile and on each isolated per-panel `QWebEngineProfile` (S3.3 paths/UA/storage untouched). Panel profiles keep their per-app isolation.
  - Minimal toggle + blocked-count label live in the status row. State comes from `policy_from_config()` (S4.1) and is saved back to `privacy.adblock_enabled` atomically via `save_config`; missing/invalid config falls back safely. No settings UI (S5.1).
  - No network at startup, no DoH, no telemetry; cosmetic filtering/list updates were added later in S4.3.
- S4.3 cosmetic filtering + simple list updates is implemented and verified by non-GUI checks plus an offscreen GUI smoke in the project venv:
  - Narrow, validated CSS selectors are injected as one `QWebEngineScript` per QtWebEngine profile (tabs + each isolated panel). Generic rules hide `ins.adsbygoogle`/`.adsbygoogle`; `youtube.com` adds `.ytp-ad-overlay-container`, `#player-ads`, `.ytd-display-ad-renderer`. No player/video container is hidden.
  - Filter-list metadata for the bundled network and cosmetic lists is in stdlib-only `gloom/adblock/lists.py`. A status-row **Update lists** button starts a `QThread` worker (off the GUI thread); local staged JSON and optional https metadata URLs can only *add* validated rules. Missing/corrupt/failed sources fall back to bundled rules. No remote endpoint is enabled by default; no DoH and no startup network work.
  - The adblock toggle now also controls cosmetic injection; blocked count, S4.2 interceptor, per-panel isolation, tabs/navigation/session/downloads/bookmarks/history/sidebar/wizard/language/window persistence are unchanged.
- S5.1 built-in themes + compact settings UI are implemented and verified by non-GUI checks plus an offscreen GUI smoke in the project venv:
  - Three local, validated JSON theme presets live in `data/themes/` (`dark`, `light`, `midnight`); stdlib-only `gloom/settings/themes.py` loads/validates them and applies palette + QStyleSheet to the QApplication. Bad/missing presets and unknown ids fall back safely to dark. No custom CSS or network changes.
  - `gloom/settings/ui.py` adds one small translated `SettingsDialog` for language, theme, privacy mode, adblock on/off, sidebar visibility and overlay panel width. It edits the shared config and delegates persistence/live apply to the main window.
  - `gloom/browser/main_window.py` adds a **Settings** menu/action, opens the dialog once per window, applies theme/language live on Save, syncs adblock/cosmetic via the existing toggle path, shows/hides the sidebar and repositions the overlay panel, and retranslates the open dialog on language switch.
  - `gloom/settings/config.py` now validates `general.theme` against built-in ids; old configs without theme/sidebar/privacy keys still load with safe defaults. Settings save is atomic via the existing config writer.
  - `gloom/app.py` applies the configured theme at startup in `create_app()`; the first-run wizard and all S2.1-S4.3 behavior are unchanged. All new UI strings are in `gloom/i18n/strings.py` for `en`/`ru` (127 keys per language).
- S5.2 configurable hotkeys + custom CSS hooks are implemented and verified by non-GUI checks plus an offscreen GUI smoke in the project venv:
  - New stdlib-only `gloom/settings/hotkeys.py`: six actions with safe defaults (`Ctrl+T` new tab, `Ctrl+W` close tab, `Ctrl+R` reload, `Ctrl+L` focus address bar, `Alt+P` toggle panel, `Esc` close panel). Pure validation canonicalizes simple Qt-style sequences and falls back per action for missing/invalid/oversized/modifier-only values; no Qt import needed for parsing.
  - New stdlib-only `gloom/settings/custom_css.py`: reads `$XDG_DATA_HOME/gloom/custom.css` (fallback `~/.local/share/gloom/custom.css`), rejects imports/font-faces/`url(...)`/script-like/markup content and malformed or oversized stylesheets, and returns an empty string for missing/unreadable/bad files. `general.custom_css_enabled` (default true) can disable it; nothing is fetched from the network.
  - `gloom/settings/config.py` now stores/validates `[hotkeys]` and `general.custom_css_enabled` with backward-compatible defaults; `gloom/settings/themes.py` accepts an optional validated extra stylesheet appended after the preset; `gloom/app.py` applies it at startup.
  - `gloom/browser/main_window.py` installs the configured shortcuts (menu QActions for new/close tab, QShortcuts for reload/focus-address/toggle-panel/close-panel), applies changes live after settings Save, adds a focus-address-bar method and a panel toggle that reopens the last (or first enabled) pinned app, and keeps the original click/second-click/Esc overlay behavior.
  - `gloom/settings/ui.py` adds one compact translated "Hotkeys" group with six editable sequences, a custom-CSS checkbox and a format hint; all values load from / save back to config with per-field validation. No large refactor.
  - New `settings.hotkeys*`, `settings.custom_css*` and `hotkeys.no_panel_apps` keys were added to both `en` and `ru` (138 keys per language); no hardcoded user-facing text in UI code. No new dependencies and no architecture changes.
- `python3 -m compileall gloom` passes. Non-GUI self-checks pass for config/session (S2.2), URL normalization (S2.1/S2.2), S2.3 storage (atomic save/load, missing/bad-file fallback, add/list/update/remove/clear, history limit), S3.1 pinned-app model/config round-trip, S3.2 static wiring checks, S4.1 privacy config, S4.2 blocklist matching/toggle round-trip, S4.3 cosmetic/list validation + fallback, S5.1 theme preset load/validation + config round-trip/backward compatibility, S5.2 hotkey validation/fallback + config round-trip + safe custom CSS parsing, and en/ru i18n key parity.
- GUI runtime is now smoke-tested offscreen with the **project venv** (PySide6 6.12.1 + QtWebEngine): wizard on first run, private choice persisted, wizard skipped on second run, tab/session/language/window persistence still work, S5.1 settings dialog saves/reloads theme, language, privacy/adblock and sidebar values, and S5.2 configured shortcuts install live, focus-address/panel toggle/close work, custom CSS applies on startup and is removable on Save, and hotkey edits persist/fall back correctly. The system `python3` still has no PySide6 (same limitation as earlier sessions), so GUI checks must use `.venv/bin/python` here.
- Agreed stack: **Python + PySide6 (QtWebEngine)**, Linux-first.
- Agreed product decisions (unchanged):
  - Name: **Gloom**
  - UI languages: **English + Russian** from day one
  - Sidebar on the **left**, apps pinned by user (empty by default)
  - Sidebar app opens as an overlay **"phone" panel** (does not push page content)
  - Close panel by clicking the icon again or pressing **Esc**
  - Per-panel data/cookies in `~/.local/share/gloom/panels/<id>/`
  - No telemetry; DoH must not block startup
  - Adblock is built-in (network + cosmetic), with YouTube as a priority case

## Roadmap progress
- [x] S0.1 Agent workflow docs
- [x] S1.1 Project scaffold & runnable shell
- [x] S1.2 Config foundation
- [x] S1.3 i18n foundation (ru/en)
- [x] S2.1 Tabbed webview core  **(code-reviewed; GUI smoke pending PySide6+QtWebEngine)**
- [x] S2.2 Basic persistence (session-lite)  **(code-reviewed; GUI smoke pending PySide6+QtWebEngine)**
- [x] S2.3 Bookmarks & history (basic)  **(code/non-GUI verified; GUI smoke pending PySide6+QtWebEngine)**
- [x] S3.1 Sidebar UI shell  **(code/non-GUI verified; GUI smoke pending PySide6+QtWebEngine)**
- [x] S3.2 Overlay phone panel  **(code/non-GUI verified; GUI smoke pending PySide6+QtWebEngine)**
- [x] S3.3 Per-panel isolated profiles + mobile mode  **(code/non-GUI verified; GUI smoke pending PySide6+QtWebEngine)**
- [x] S4.1 First-run privacy wizard  **(non-GUI + offscreen GUI verified)**
- [x] S4.2 Basic built-in adblock (network rules)  **(non-GUI + offscreen GUI verified)**
- [x] S4.3 Cosmetic filtering + list updates (simple)  **(non-GUI + offscreen GUI verified)**
- [x] S5.1 Themes and settings UI  **(non-GUI + offscreen GUI verified)**
- [x] S5.2 Hotkeys + config/custom CSS hooks  **(non-GUI + offscreen GUI verified)**
- [x] S6.1 Browser feature pack  **(non-GUI + offscreen GUI verified)**
- [x] S7.1 Deep customization + browser essentials  **(non-GUI + offscreen GUI verified)**
- [ ] S5.3 Packaging/polish for Linux  **(NEXT)**

## What was done in this session (S7)
- Updated `gloom/settings/config.py`: added/validated new general/privacy/downloads keys and helpers (`normalize_default_zoom`, `normalize_download_dir`, `resolve_download_dir`, `default_download_dir`, zoom bounds).
- Updated `gloom/settings/hotkeys.py`: 16 configurable actions (6 new defaults) with per-field fallback unchanged.
- Updated `gloom/settings/themes.py` + `/tmp/opencode/gen_themes.py` + `data/themes/*.json`: accent colour normalization/overrides (`accent_color`), accent metadata per preset, new bookmark-bar/swatch/settings-info/result QSS; regenerated all three bundled presets.
- Updated `gloom/app.py`: saved accent colour passed to `apply_theme` at startup.
- Updated `gloom/browser/storage.py`: `remove_history_entry` and `update_bookmark` (duplicate/invalid-safe atomic writes).
- Updated `gloom/assets/icons.py`: added `stop`, `document`, `search`, `palette` icon drawings.
- Updated `gloom/browser/main_window.py`: Stop action, optional bookmarks bar, default zoom, favicon toggle, remember-history gate, clear-browsing-data (manual + on exit, default + panel profiles), Downloads folder config/auto-save/open-folder, bookmarks search + edit dialog, history search + single-entry delete, next/prev tab wrap, save page as PDF, new menu/hotkey actions, settings callbacks and `show_settings(page=...)`, `_sync_session_config` honours `restore_tabs`, and responsive `QFormLayout` wrapping fix (also fixed missing `QFormLayout` import found by GUI check).
- Rewrote `gloom/settings/ui.py` with 7 pages and all controls/hints/callbacks preserving legacy attributes (`_theme_combo`, `_language_combo`, `_panel_width_spin`, `_sidebar_check`, `_hotkey_edits`, `_custom_css_check`, `_privacy_combo`, `_adblock_check`, `_preset_combo`, `_search_combo`, `_home_edit`, etc.), wheel-safety, `show_page()`, accent preset/custom sync, and wrapping form layouts for ru/en at 800 px.
- Updated `gloom/i18n/strings.py`: 90 new keys in both `en` and `ru` (308 keys per language in parity).
- Updated `README.md`, `ROADMAP.md`, `STATUS.md`. Scratch checks added under `/tmp/opencode` only; no repo files bloated with screenshots; no new dependencies; no architecture changes.

## What was done in this session (S6.1)
- Updated `gloom/browser/navigation.py` (search engine map/helpers, `normalize_home_url`; `normalize_url_input` gained optional `search_url_template` with old default behavior), `gloom/settings/config.py` (`general.search_engine` default/validation), `gloom/settings/hotkeys.py` (4 new actions/defaults), `gloom/browser/storage.py` (`downloads.json` helpers + state coercion).
- Updated `gloom/browser/main_window.py`: lazy `GloomWebView` (createWindow, mouse back/forward, Esc hook), favicons, find bar + debounce + result handling, per-tab zoom, closed-tab stack/reopen, tab context menu/middle-click close, duplicate/mute/reload/close others/close right, address autocomplete, configured search template, downloads manager dialog + download recording (completed/failed/cancelled), fullscreen toggle, link hover status, new menu actions/shortcuts and retranslation. Existing sidebar overlay/per-panel isolation, adblock/cosmetic/list updates, session persistence, bookmarks/history, wizard and settings remain intact.
- Updated `gloom/settings/ui.py`: search engine combo + home page field (General), wheel-safe registration, validation/save/load/retranslate, four new hotkey labels (`HOTKEY_LABEL_KEYS`). Updated `gloom/assets/icons.py` (`download`), `gloom/i18n/strings.py` (en/ru parity, 218 keys), `/tmp/opencode/gen_themes.py` + regenerated `data/themes/*.json`, `README.md`, `ROADMAP.md`.
- No new dependencies, no architecture changes, no telemetry/network work.

## What was done in this session (S5.2)
- Added `gloom/settings/hotkeys.py` (stdlib-only): safe defaults for six actions, per-action validation/canonicalization with no Qt dependency, and defensive config-section normalization. Invalid/missing values never raise.
- Added `gloom/settings/custom_css.py` (stdlib-only): XDG data-dir path (`$XDG_DATA_HOME/gloom/custom.css`), strict local-only sanitization (no `@import`, `url(...)`, markup, script expressions, font-faces, unbalanced braces or oversized payloads), defensive read and a config-aware helper (`general.custom_css_enabled`).
- Updated `gloom/settings/config.py`: default `[hotkeys]` table and `general.custom_css_enabled`, validated on load with backward-compatible fallbacks; atomic save and old configs unchanged.
- Updated `gloom/settings/themes.py` and `gloom/app.py`: `apply_theme()` takes an optional extra stylesheet (appended after the preset), and startup loads validated user CSS without network/blocking work.
- Updated `gloom/browser/main_window.py`: config-driven shortcuts for new tab, close tab, reload, focus address, panel toggle and panel close; live reapply on settings Save; address-bar focus helper; panel toggle reuses the last pinned app (or first enabled one) and the existing click/second-click/Esc overlay path.
- Updated `gloom/settings/ui.py`: compact "Hotkeys" group with six editable fields, custom-CSS checkbox and translated hint; values round-trip through config with per-field fallback. Existing settings groups/callbacks unchanged.
- Updated `gloom/i18n/strings.py`: 11 new keys in both `en` and `ru` (138 keys per language); no hardcoded UI text.
- Updated `README.md`: documented default hotkeys, `[hotkeys]` config, the local custom CSS path/flag and safety rules; no packaging polish (S5.3).
- No new dependencies, no new architecture decisions, no packaging changes. Tabs/navigation/session/downloads/bookmarks/history/sidebar overlay/per-panel profiles/privacy wizard/adblock/cosmetic/list updates/themes/language/window persistence were not refactored.

## S5.1 work (previous session)
- Added `data/themes/dark.json`, `data/themes/light.json`, `data/themes/midnight.json`: three built-in local presets with a small Qt palette + QStyleSheet each. No CSS is fetched or executed from remote/user sources.
- Added stdlib-only `gloom/settings/themes.py`: XDG-independent repo-data lookup with a package-assets fallback, strict JSON/palette/stylesheet validation, deterministic fallback to dark for unknown/corrupt presets, and `apply_theme()` for a QApplication.
- Added `gloom/settings/ui.py`: compact translated `SettingsDialog` with language, theme, privacy mode, adblock checkbox, sidebar visibility and panel-width controls. All labels are i18n keys; the dialog writes to the shared config and calls a single apply callback on Save.
- Updated `gloom/browser/main_window.py`: added Settings menu/action, dialog lifecycle, live theme/language application, adblock state sync through the existing `_set_adblock_enabled()` path, sidebar visibility/panel-width application, open-dialog retranslation and new translated status keys. Tabs/navigation/session/downloads/bookmarks/history/sidebar overlay/per-panel isolation/privacy wizard/adblock/list updates/window persistence were not refactored.
- Updated `gloom/settings/config.py`: `general.theme` is validated against built-in theme ids; backward-compatible defaults for old configs remain unchanged.
- Updated `gloom/app.py`: `create_app()` applies the configured theme at startup (with optional injected config, no behavior change to `main()`), still no network/DoH work.
- Updated `gloom/i18n/strings.py`: 22 new `settings.*` keys in both `en` and `ru` (en/ru parity: 127 keys each). No new user-facing literals in UI code.
- Updated `README.md` and `ROADMAP.md`: documented the settings dialog/theme presets and marked S5.1 acceptance as met.
- No new dependencies, no new architecture decisions, no hotkeys/custom CSS hooks (S5.2) and no packaging polish (S5.3).

## S4.3 work (previous session)
- Added `gloom/adblock/cosmetic.py` (stdlib-only): conservative bundled selectors for `*` and `youtube.com`, strict selector/domain validation, defensive payload normalization/merge, host-based selection, and a JS snippet that installs/refreshes one identifiable `<style data-gloom-cosmetic="gloom">` with `display: none !important`. Broad/playback containers (`html`, `body`, `*`, `video`, `#movie_player`, `#video-ads`, etc.) are rejected; the snippet cannot break out of the style element.
- Added `gloom/adblock/lists.py` (stdlib-only): `FilterListMeta` metadata for two built-in lists (network + cosmetic, i18n name keys, no remote URL enabled by default), XDG-aware `filter_lists/{staged,remote}/` + `active.json` state, strict domain/pattern/selector parsing, additive-only merging, atomic JSON writes, and `update_filter_lists()` with injectable fetch/cancel hooks and per-list bundled fallback. Protected YouTube/essential domains remain hard-coded in S4.2 code and cannot be overridden by a list.
- Added `gloom/adblock/cosmetic_qt.py`: `CosmeticFilterController` inserts/removes/refreshes one `QWebEngineScript` (DocumentReady, main world, no subframes) per profile. Verified PySide6 6.12 API spelling is `setRunsOnSubFrames`.
- Added `gloom/adblock/updater.py`: `FilterListUpdateWorker(QThread)` with an `updateFinished(object)` signal; started only by an explicit button click, best-effort cancellation on close, short 5 s timeout for any configured https URL. Nothing network-related runs at startup.
- Updated `gloom/adblock/blocklist.py`: `should_block()` gained optional `domains`/`url_patterns` overrides (default = bundled S4.2 rules); protected domains and top-level navigation rules are unchanged. `gloom/adblock/interceptor.py` caches the active rules, exposes `reload_rules()`, and keeps the same block/count signal behavior.
- Updated `gloom/browser/main_window.py`: created the cosmetic controller, installed it on the default tab profile, added an **Update lists** button in the status row, wired the background worker, reloaded rules on completion, cached list metadata for the count-label tooltip, tied cosmetic on/off to the existing adblock toggle, and relabel the new button via i18n. S2.1-S4.2 wiring was not refactored.
- Updated `gloom/sidebar/panel.py`: panel profiles receive the same cosmetic controller and are registered with the window via a small callback; S3.3 storage/cache/download paths, isolated profile identity, mobile UA and overlay geometry are untouched.
- Updated `gloom/i18n/strings.py`: 12 new `adblock.*` keys in both `en` and `ru` (update button/status/metadata names/tooltip); key parity verified (105 keys per language). No hardcoded user-facing UI strings.
- Updated `README.md`: documented cosmetic selectors, the additive/non-blocking update flow, XDG staged-list paths and YouTube limitations.
- No new dependencies, no DoH, no telemetry, no full settings UI (S5.1). Real live YouTube playback was **not** available in this headless env; safety was verified structurally (protected network hosts + no playback selectors + fake-request checks) and is documented below.

## S4.2 work (previous session)
- Added `gloom/adblock/blocklist.py` (stdlib-only): bundled, offline domain/URL-pattern rules; `should_block(url, first_party_url, resource_type)` protects top-level navigation, first-party hosts and YouTube/essential asset domains (googlevideo, ytimg, ggpht, gstatic, googleapis, googleusercontent, duckduckgo). Matching supports exact hosts plus subdomains.
- Added `gloom/adblock/interceptor.py`: `AdblockRequestInterceptor` with `set_enabled()`, `blocked_count()`, `reset_count()` and a `blocked(str)` signal; `interceptRequest()` is defensive and never raises into Chromium.
- Updated `gloom/browser/main_window.py`: creates one shared interceptor from `policy_from_config()`, installs it on `QWebEngineProfile.defaultProfile()` and any tab profile, adds a checkable adblock button + blocked-count label in the status row, persists toggles to `privacy.adblock_enabled`, and counts/limits blocked-request logs. Toggle/label texts come from i18n keys and relabel on language switch.
- Updated `gloom/sidebar/panel.py`: `set_request_interceptor()` shares the browser interceptor with new and existing isolated panel profiles; installation happens before page creation in `_ensure_profile()`. S3.3 storage/cache/download paths, stable profile names, mobile UA and overlay behavior are unchanged.
- Updated `gloom/i18n/strings.py`: 7 new `adblock.*` keys in both `en` and `ru`; key parity verified (93 keys per language).
- Updated `README.md`: documented the offline built-in blocklist, toggle/count UI and that cosmetic filtering/list updates remain for S4.3.
- No new dependencies, no DoH/network work, no telemetry, no cosmetic filtering, no filter-list updates, no settings UI. S2.1-S4.1 wiring (tabs, navigation, session restore, downloads, bookmarks/history, sidebar overlay, per-panel isolation/mobile mode, wizard, ru/en switching, window size/state) was left intact.

## S4.1 work (previous session, non-GUI + offscreen GUI verified)
- Added `gloom/privacy/modes.py` (stdlib-only): mode normalization with an `unset` sentinel, `PrivacyPolicy` defaults (no telemetry, adblock hint on for standard/private and off for custom/unset), `needs_privacy_wizard()`/`wizard_completed()`, `apply_privacy_mode()` and `policy_from_config()` for later steps.
- Added `gloom/privacy/wizard.py`: modal `PrivacyWizard` with Standard/Private/Custom radio buttons, translated intro/descriptions/buttons, preselection of a valid legacy mode, and `show_privacy_wizard()`.
- Updated `gloom/settings/config.py`: `privacy` section now has `mode = "unset"` by default, `wizard_completed = false` and `adblock_enabled = false`; load validation keeps valid modes/flags, coerces bad flags to false, and forces unset/invalid modes back to the wizard. Missing/old `[privacy]` sections still load safely.
- Updated `gloom/app.py`: `_run_first_run_wizard()` runs before `MainWindow` creation, saves a confirmed choice and never blocks startup on network; dismissal leaves the unset state so the wizard reappears next launch.
- Updated `gloom/i18n/strings.py`: 10 new `privacy.wizard.*` keys in both languages; en/ru parity verified.
- Updated `README.md`: documented the first-run wizard, persisted keys, safe reset behavior and that ad blocking itself is still pending S4.2.
- Moved the `QShortcut` import in `gloom/browser/main_window.py` to `PySide6.QtGui` (required by PySide6 6.12 during GUI smoke; no behavior change).
- No new dependencies, no DoH, no telemetry, no adblock/settings UI.

## S3.3 work (previous session, code/non-GUI verified)
- Updated `gloom/browser/storage.py` (stdlib-only): added `sanitize_panel_id()`, `get_panels_dir()`, and `get_panel_profile_dir(app_id)` to resolve XDG-aware per-panel storage under `$XDG_DATA_HOME/gloom/panels/<id>/` (fallback `~/.local/share/gloom/panels/<id>/`), with safe filesystem name sanitization.
- Updated `gloom/sidebar/panel.py`: the overlay panel now creates/reuses one `QWebEngineProfile` + `QWebEnginePage` per pinned app id. Each profile uses a stable `gloom-panel-<id>` storage name, `ForcePersistentCookies`, and isolated persistent storage/cache/download paths in that app's panel dir. The webview swaps to the app's page/profile when switching apps, preventing cookie/login leakage between panels and normal tabs.
- Added mobile-like mode (minimal, no new deps): panel profiles set a mobile Chrome/Android user agent, and the panel webview has a narrow minimum size hint to better fit phone-style layouts. Overlay sizing/positioning behavior remains S3.2-compatible (no page resize).
- Updated `README.md` to document S3.3 isolation/mobile-mode behavior and remove the old S3.2 default-profile limitation note.
- No new dependencies. No new user-facing strings were needed, so `gloom/i18n/strings.py` was not changed (en/ru parity still passes). Existing S2.1-S3.2 behaviors were kept intact.

## S3.2 work (previous session, code/non-GUI verified)
- Added `gloom/sidebar/panel.py` with the overlay `SidebarAppPanel`: narrow phone-like frame, translated header/close button, status label, and `QWebEngineView` loading the selected pinned-app URL.
- Updated `gloom/browser/main_window.py`: wrapped the browser column in a content host and parented the panel to it without a layout (overlay, no page resize); wired sidebar `app_activated`/`apps_changed`, toggle-on-second-click, Esc shortcut, resize repositioning, and ru/en retranslation of panel texts.
- Updated `gloom/sidebar/widget.py`: replaced the S3.1 select-only status no-op with `app_activated(app_id)` for enabled apps, kept the disabled-app status message, added `apps_changed` and `set_active_app()` so sidebar button checks track the open panel.
- Updated `gloom/i18n/strings.py`: added panel keys (`panel.close`, `panel.title_empty`, `panel.opened`, `panel.closed`, `panel.closed_unavailable`) to both `en` and `ru`; no hardcoded user-facing strings in UI code.
- Updated `README.md` to describe click-to-open / second-click-or-Esc-to-close overlay behavior and the S3.2 default-profile limitation.
- No new dependencies. No per-panel profile dirs, no mobile UA/viewport changes (deferred to S3.3). Existing tabs/navigation/session/downloads/bookmarks/history/language/window-size persistence wiring was left intact.

## S3.1 work (previous session, code/non-GUI verified)
- Added `gloom/sidebar/model.py` (stdlib-only): `PinnedApp` frozen dataclass with `id`, `name`, `url`, `icon`, `order`, `enabled`; `normalize_app_url` (http/https/file/about + host-like input -> https; rejects search-like text, unknown schemes, `about:blank`); `coerce_pinned_app` / `normalize_pinned_apps` (skip bad entries, dedupe by id/url, sort by `order`, reindex); `apps_to_config` (six TOML-safe scalars); `add_pinned_app`, `update_pinned_app`, `remove_pinned_app`, `move_pinned_app`, `set_pinned_app_enabled`, `find_pinned_app`.
- Added `gloom/sidebar/widget.py` (PySide6): `SidebarWidget` with a fixed-width 56 px icon strip, a `+` add button, per-app tooltips/status, a context menu (Edit, Enable/Disable, Move up/down, Remove), and a small add/edit dialog (Name, URL, optional Icon). Icon strings are shown as short text/emoji, or loaded as a `QIcon` when they point to an existing file. Clicking an icon emits a status message only (safe no-op; overlay panel deferred to S3.2). Every change writes config immediately and rebuilds buttons; it emits `status_message` for the main window.
- Updated `gloom/settings/config.py`: `_coerce_pinned_apps` now delegates to the shared model, so `sidebar.pinned_apps` is validated/coerced on load with safe fallbacks. Existing keys (`enabled`, `panel_width`), session, window and general settings are unchanged.
- Updated `gloom/browser/main_window.py`: central widget is now a horizontal layout (sidebar + browser column); the browser column keeps the nav toolbar, tab widget and status row exactly as before. Added `_set_browser_status_text` helper, connected sidebar status signals, and retranslate the sidebar with the rest of the UI. Tabs/navigation/session restore/downloads/bookmarks/history/language switch/window size-state persistence remain wired.
- Updated `gloom/i18n/strings.py`: added 25 sidebar keys to both `en` and `ru` (add/edit dialog, field labels, validation errors, context-menu actions, tooltips, status messages). No new dependencies and no architecture changes (no overlay panel, no per-panel profiles).
- Updated `README.md`: documents the empty-by-default sidebar, its context-menu actions, and persistence under `sidebar.pinned_apps` in config.

## S2.3 work (previous session, code/non-GUI verified)
- Added `gloom/browser/storage.py`:
  - XDG data-dir resolution, atomic JSON writer, safe reader with warnings + empty-list fallback, URL/title/timestamp coercion and length limits.
  - Bookmark helpers: `load_bookmarks`, `save_bookmarks`, `add_bookmark` (URL dedupe/update), `remove_bookmark`.
  - History helpers: `load_history`, `save_history`, `record_history_entry` (newest first, 1000-entry cap), `clear_history`.
- Updated `gloom/browser/main_window.py`:
  - Added bookmark/history toolbar actions, menus, `Ctrl+D`, simple `QListWidget` dialogs, double-click/open-in-current-tab, open-in-new-tab, bookmark removal, and history clear.
  - Wired visit recording into `urlChanged` and `loadFinished` (final title capture).
  - Added translated status messages for bookmark add/update/remove/invalid page and history clear.
  - Kept tabs, navigation, session restore, downloads, language switching, and window size/state behavior intact.
- Updated `gloom/i18n/strings.py`: added 22 UI keys to both `en` and `ru` (bookmarks/history menus, dialogs, buttons, and statuses).
- Updated `README.md` to document the XDG data-dir location for bookmarks/history.
- No new dependencies. No sidebar/overlay panels, adblock, privacy wizard, sync, extensions, or architecture changes.

## S2.2 work (previous session, accepted/code-reviewed)
- Updated `gloom/settings/config.py` with `general.home_url`, `session` defaults, URL coercion, active-index clamping, and backward-compatible validation.
- Updated `gloom/browser/main_window.py` with session restore/save on startup/close and basic download handling.
- Added download status/title keys to `gloom/i18n/strings.py` in both languages.

## S2.1 work (previous session, accepted/code-reviewed)
- Added `gloom/browser/main_window.py` tabbed browser shell (`QTabWidget` + `QWebEngineView`, nav toolbar, address bar, new/close tab, title/URL/loading sync).
- Added `gloom/browser/navigation.py` pure URL normalization helper.
- Updated `gloom/app.py` bootstrap to `MainWindow`.
- Added i18n keys for S2.1 in `en`/`ru`.

## S1.2/S1.3 work (previous sessions, accepted)
- Config foundation (`gloom/settings/config.py`) with XDG path, defaults, validation, atomic save.
- i18n foundation (`gloom/i18n/strings.py`, loader) with `en`/`ru`, config-driven language, runtime switch/persist.

## Tech lead review
- S1.2/S1.3/S2.1/S2.2: previously reviewed/accepted (see notes above). GUI smoke still pending on a PySide6+QtWebEngine machine.
- S2.3 acceptance criteria met (code + non-GUI checks): bookmarks/history stored in XDG data dir as JSON (atomic writes, bad/missing fallback), bookmark add/list/open/remove works at storage/UI wiring level, history record/list/clear works, config remains settings-only. `compileall` and storage/i18n checks pass.
- S3.3 acceptance criteria met by code/non-GUI checks: each panel gets a dedicated named `QWebEngineProfile` + `QWebEnginePage` keyed by pinned app id, with XDG-aware persistent storage/cache/download paths under `~/.local/share/gloom/panels/<id>/` (sanitized id). Panel switches pages/profiles (isolated from other panels and normal tabs which keep default profile). Mobile-like UA and narrow webview min-size hint are applied. No new deps, no new strings, no architecture changes.
- Minor note (non-blocking): stored URLs are deliberately strict (`http/https/file/about` schemes); browser input normalization happens before storage, and unsupported schemes are skipped on load.
- Minor UI debt (non-blocking): bookmark/history dialogs are not live-retranslated when language is switched while they are already open (they retranslate on next open). Also history records on startup tab restore and collapses consecutive same-URL entries (simple by design).

- S6.1 feature limits: find bar has no case-sensitive/whole-word toggles, only a result counter and prev/next; zoom is not shown as a persistent toolbar badge (status row shows it briefly) and is not saved across session restore; autocomplete only suggests stored bookmark/history URLs (no inline search suggestions, no dedup by title); downloads manager opens files/folders via `QDesktopServices` and has no resume/cancel UI; fullscreen state is not persisted; popup windows always become tabs (no option to open a separate window); link preview replaces the loading label while hovering (loading state returns on leave); favicons are not cached for session-restored tabs until the site loads. Offscreen tests cannot verify a real window manager's fullscreen or xdg-open behavior.

## Future ideas (recorded, post-MVP)
- Mobile version of Gloom (adapt the same browser UI/logic for phone).
- Account + cross-device sync (desktop/phone): QR-code pairing/login, transfer/sync open tabs, sync passwords/credentials and other browser data. Needs separate security/privacy design (not in MVP).

## Known issues / tech debt
- UI shell remains an intermediate rough pass: tab "+" overflow clamping at many tabs is still approximate, the bottom status bar is mostly empty (only status text) and the shell has not been checked on a real desktop compositor yet. Offscreen screenshots were inspected across dark/light/midnight and ru.
- Settings nav category "Sidebar and panels" is long in Russian; the rail was widened to 276 px and item tooltips show full text, but very narrow windows may still elide it.
- First-run wizard styles are combinations of existing 3 themes + privacy mode + sidebar/adblock/panel width; there is no separate stored preset id in config (effective values are saved, and Settings derives the matching preset or Custom). The wizard has no in-app "re-run setup" button yet: use Settings preset picker, or reset `privacy.mode`/`wizard_completed` in config to see it again.
- The old hidden main-window adblock/language pills remain in memory for programmatic compatibility; they are not visible and should be removed in a later cleanup once no checks rely on them.
- The system `python3` still lacks PySide6; GUI checks here use the project venv (PySide6 6.12.1 + QtWebEngine). Offscreen smoke passed for S4.1, but a real desktop GUI pass is still advisable (window opens, tabs open/close, address bar navigates, back/forward/reload/home work, real site loads, language switch relabels UI and persists, window size/state restored and saved on close). QtWebEngine prints harmless offscreen/Vulkan warnings in this headless environment.
- S2.1/S2.2/S2.3 GUI behavior is code-complete but not GUI-verified here: restore of last tabs/active tab on restart, download dialog/progress, bookmark visible after restart, history open/clear.
- S3.1 GUI behavior is code-complete but not GUI-verified here: sidebar visible on the left, `+` dialog add, right-click menu (edit/enable/up/down/remove), persistence after restart, and correct ru/en relabeling. Needs a PySide6 + QtWebEngine machine.
- S3.2 GUI behavior is code-complete but not GUI-verified here: click opens narrow overlay over the page without resizing tabs, second click closes, `Esc` closes, switching apps reloads the panel webview to the new app URL, and panel/sidebar texts relabel in ru/en. Needs a PySide6 + QtWebEngine machine.
- S3.3 GUI behavior is code-complete but not GUI-verified here: two panels with different logins/cookies do not share sessions with each other or with normal tabs; panel session persists across restart; panel renders mobile-like; overlay toggle/Esc and existing S2/S3 features still work. Needs a PySide6 + QtWebEngine machine.
- S4.1 privacy modes only set transparent baseline defaults; S5.1 adds a settings UI to change the mode and adblock flag, but modes still differ only by the adblock hint (plus the transparent no-telemetry policy). History/bookmarks/session restore intentionally behave the same in all three modes (changing them would break S2-S3 behavior).
- Network blocking itself is still rule-based and the bundled list is small; cosmetic hiding and the update action were added in S4.3 but do not change these network limits. Some ads/in-video YouTube promotions served from first-party/protected hosts will still appear; the blocklist deliberately avoids breaking video playback (googlevideo/ytimg/gstatic are protected). URL patterns are conservative but may still block an innocent third-party subresource whose path contains `/ads/`, `/ad/`, `/track/`, `/pixel`, etc.
- The status-row toggle writes only `privacy.adblock_enabled`; the S5.1 settings dialog can also choose a valid mode (marking `wizard_completed`) and sets adblock to that mode's baseline (adjustable via its checkbox). If the wizard was dismissed (mode `unset`), S4.1 safety rules still reset the flag to false on next config load so the toggle appears off again; this preserves the first-run wizard behavior.
- Blocked counts are per running session only (not persisted) and are not shown separately for tabs vs panels; the first 10 blocked hosts are also logged to stderr to avoid spam.
- Offscreen GUI checks script interception with a fake request-info object; real end-to-end ad blocking on live YouTube was not verified in this headless environment.
- S4.3 cosmetic rules only hide DOM elements with `display: none !important`; they do not remove ads from the video stream and do not inject a MutationObserver. YouTube in-stream ads can therefore still play. This is intentional: `#video-ads`, the player container, `video`, and generic page containers are explicitly excluded so playback/controls/skip buttons keep working. Hidden are only `.ytp-ad-overlay-container`, `#player-ads` and `.ytd-display-ad-renderer` on `youtube.com` (plus generic `ins.adsbygoogle`/`.adsbygoogle`), so some first-party promotions remain visible. A live YouTube playback test was not possible in this offscreen/no-network env; the no-playback-break property was checked structurally by selector blacklist and protected-domain/fake-request checks.
- Filter-list updates are additive only: a staged/remote list cannot remove bundled rules or protected domains, which keeps S4.2 YouTube/essential-asset behavior safe but means obsolete bundled rules cannot be pruned. No remote list URL is enabled by default, so a plain "Update lists" click normally reports bundled fallback; a user/future settings UI can stage `$XDG_DATA_HOME/gloom/filter_lists/staged/<id>.json` to add rules (remote https URLs in metadata are supported and cached under `remote/`).
- Cosmetic scripts are installed per profile; after an update, already-loaded tabs/panels need a reload to pick up newly added cosmetic selectors (network rules apply immediately via `reload_rules()`). The worker uses a 5 s timeout and best-effort cancellation; on close it does not block waiting for an in-flight update.
- Update status is shown in the existing status row; `privacy.adblock_enabled` still controls both network and cosmetic filtering. The S5.1 settings dialog toggles both together; there is no independent cosmetic toggle (deliberately out of scope).
- The wizard is modal before the main window; dismissing it with "Choose later" intentionally leaves the mode unset so it reappears on the next launch. There is no in-app "redo wizard" action yet (manually reset `privacy.wizard_completed`/`privacy.mode` in config).
- S4.1 GUI smoke was offscreen with scripted clicks; visual layout and the wizard under a real desktop compositor were not manually inspected.
- S3.3 panel width uses `sidebar.panel_width` config as a hint but clamps to a reasonable range (280-460 px) and never exceeds the host width; there is no drag-to-resize handle yet.
- Pinned-app add/edit/remove still happen via the sidebar `+` button and each icon's context menu; the S5.1 settings dialog only covers sidebar visibility and overlay panel width, not app management. Disabled apps are greyed text and their tooltip says "(disabled)", but there is no icon overlay/badge.
- An add/edit dialog already open while the language is switched is not live-retranslated (same existing pattern as bookmark/history dialogs); it relabels on next open.
- Pinned-app URLs are validated as http/https/file/about or host-like input; arbitrary schemes and free-text "search" input are rejected for apps (by design, to avoid pinning a search results page). Config entries without a usable URL are dropped on load.
- Bookmark duplicates are updated in place (same URL); there is no bookmark edit dialog, folders, tags, or search yet.
- History has no date grouping or search; it is a flat newest-first list. Consecutive visits to the same top URL are collapsed/title-updated rather than appending duplicate rows.
- Clearing history is immediate (no confirmation dialog) and rewrites `history.json` with an empty list.
- Corrupted bookmark/history JSON is logged to stderr and treated as empty; the bad file is replaced only on the next save/clear.
- Download handling records metadata in `downloads.json` and provides the `Ctrl+J` manager, but files are still written by QtWebEngine. It relies on QtWebEngine download signals; some platform builds may expose slightly different signal behavior. Handler is defensive (try/except) to avoid crashes. Remove/Clear only edit the list (files stay on disk), there is no cancel/resume/pause UI, no per-download progress bars in the list, and the download Save dialog still blocks the request handler synchronously.
- Session persistence stores URL strings only (no per-tab history/back-forward state, no scroll position, no pinned-tab metadata).
- Active download progress still uses one simple status/progress row shared across downloads (latest update wins); the downloads manager lists completed/failed/cancelled entries without live progress.
- Home URL and search engine are editable in **Settings → General** (S6.1); typing a query in the address bar uses the configured search engine, while invalid home-page input falls back to `https://duckduckgo.com/`.
- PySide6 version is loosely pinned (`>=6.6`); may need adjustment to match target Linux distro/QtWebEngine availability during later steps.
- Config writer is intentionally minimal (limited TOML shape) and may need extension when more complex config structures are introduced.
- Broken TOML config is not auto-healed on load (safe defaults are used; file is overwritten on next successful save).
- Language UI is still duplicated minimally (menu + status-row buttons) as a small carry-over from S1.3; the S5.1 settings dialog adds another place to switch it. Configurable hotkeys and custom CSS hooks were added in S5.2.
- Config save failures during a language switch / close are silently ignored (same pattern as before); no error UI yet.
- URL normalization is intentionally simple (https assumption for domain-like input; query routed via configurable search engine template). There are no live search suggestions; autocomplete is local bookmarks+history URL matching only, and home-page input accepts http/https/file/about URLs or host-like text.
- No automated test suite yet; self-checks are ad-hoc Python scripts documented below.
- S5.1 theme presets are QStyleSheet/palette only: no live preview while choosing a theme and no custom theme upload. User CSS is now a separate validated local file (S5.2). Theme files are read from the repo `data/themes/` directory (or a package-assets fallback later); packaging/installation of that data directory remains part of S5.3.
- Settings (full-window since the UI pass) has General (preset/style, language, theme, search engine, home page), Privacy (mode, adblock toggle/status, Update lists), Sidebar and panels, and Hotkeys. There is still no filter-list management page beyond the Privacy Update lists action and no independent cosmetic toggle. Config is written atomically on Save; write failures are logged to stderr and reported via a translated status message.
- Changing privacy mode in the S5.1 dialog only updates `privacy.mode`, marks the wizard completed and resets the adblock checkbox to that mode's baseline; it does not alter bookmarks/history/session behavior (intentionally, to preserve S2-S3 behavior).
- Hiding the left sidebar via settings hides the widget but pinned apps remain in config; the overlay panel is closed if open. There is no separate collapse animation or drag-to-resize handle for the overlay panel.
- The settings dialog is created once per main window and reopened with current config values. An already-open dialog is retranslated on language switch, but changing language inside the dialog only takes effect after Save (by design for this compact dialog).
- S5.2 hotkey syntax is intentionally simple: short Qt-style `Name+Name` combinations (for example `Ctrl+Shift+A`, `Alt+P`, `F5`, `Esc`). Exotic sequences (chords, long key names, single literal `+`) are rejected and fall back to defaults; there is no visual key-capture widget (fields are plain line edits) and no duplicate/conflict detection if the user assigns the same sequence to two actions.
- The panel toggle hotkey reopens the last used enabled pinned app, or the first enabled one if none was used yet. It does not choose an app by name/ID from config; if all apps are disabled it reports a translated status message and does nothing.
- Custom CSS is validated structurally, not fully parsed: balanced braces and a local-only keyword blacklist are enforced, but a syntactically odd yet "safe" stylesheet may simply be ignored by Qt. Editing `custom.css` while the app is running requires a settings Save (or restart) to reapply; there is no file watcher and no in-app CSS editor. The settings checkbox only turns loading on/off — it does not create or edit the file.
- Custom CSS is appended after the selected preset's QStyleSheet, so user rules can override theme rules; it applies to the whole Qt application (including dialogs), not only web pages. It is not injected into web content — page cosmetic filtering remains the S4.3 mechanism.

## How to run
```bash
cd /home/void/My-Broyzer
python -m venv .venv
. .venv/bin/activate
pip install -e .
python -m gloom
```

## Checks run
```bash
cd /home/void/My-Broyzer && python3 -m compileall -q gloom
# PASS after settings/presets/wizard/i18n/theme updates.

# UI shell + settings + setup pass (project venv; offscreen 800x800):
cd /home/void/My-Broyzer && QT_QPA_PLATFORM=offscreen QTWEBENGINE_DISABLE_SANDBOX=1 \
  QTWEBENGINE_CHROMIUM_FLAGS='--no-sandbox --disable-gpu --disable-dev-shm-usage' \
  .venv/bin/python /tmp/opencode/gloom_ui_full_check.py
# - PASS (106 assertions; scratch expectations updated: tab bar is _tab_bar,
#   wizard uses fit-to-screen width, settings dialog fits 800x800).
QT_QPA_PLATFORM=offscreen ... .venv/bin/python /tmp/opencode/gloom_s52_gui_check.py
# - PASS (26 assertions: hotkeys/custom CSS + live settings unchanged).
# - Ad hoc setup/settings combined check: PASS 19/19 (dismiss keeps unset;
#   preset + fine-tune maps to config/disk; small settings dialog wheel scrolls
#   without changing combo; nav icons survive retranslate; preselect standard/gaming).
# - python3 /tmp/opencode/gloom_s41_wizard_i18n_check.py (venv + offscreen): PASS.
# - python3 /tmp/opencode/gloom_s41_check.py: PASS (65); gloom_s52_check.py: PASS (85).
# - Preset module sanity: 7 presets + custom; all name/description keys present
#   in both en/ru; 167 keys per language, no empty values.
# - Screenshots inspected: /tmp/opencode/shots/setup_*.png, set2_*.png,
#   dark_main.png / dark_panel.png / ru_main.png (earlier shell pass).
```
```bash
cd /home/void/My-Broyzer && python3 -m compileall gloom
# PASS (S5.2: new gloom/settings/hotkeys.py and gloom/settings/custom_css.py,
# plus app.py, settings/config.py, settings/themes.py, settings/ui.py,
# i18n/strings.py and browser/main_window.py recompiled).

# S5.2 non-GUI self-check — PASS (85 assertions, stdlib, isolated temp XDG dirs):
cd /home/void/My-Broyzer && python3 /tmp/opencode/gloom_s52_check.py
# - hotkeys: defaults, canonicalization (ctrl+t -> Ctrl+T), valid modifiers/function
#   keys, invalid types/empty/oversized/modifier-only tokens fall back per action;
#   config round-trip, legacy config -> defaults, broken TOML -> full defaults.
# - custom CSS: XDG path, missing/unreadable/binary/invalid/unsafe files -> empty,
#   valid CSS loaded verbatim, 200k-char cap, config flag disables loading.
# - apply_theme(None, extra_css) safe; en/ru key parity and all 11 new keys present.
# - static wiring: no hardcoded new/close-tab QKeySequences remain.

# S5.2 offscreen GUI check — PASS (26 assertions, project venv):
cd /home/void/My-Broyzer && QT_QPA_PLATFORM=offscreen QTWEBENGINE_DISABLE_SANDBOX=1 \
  QTWEBENGINE_CHROMIUM_FLAGS='--no-sandbox --disable-gpu --disable-dev-shm-usage' \
  timeout 60 .venv/bin/python /tmp/opencode/gloom_s52_gui_check.py
# - custom CSS marker applied at startup by create_app(); all six configured
#   sequences installed on actions/QShortcuts (including Alt+Escape -> Alt+Esc);
#   address bar focus, panel toggle open/close/reopen and close-panel shortcut work.
# - settings edits save live: Ctrl+Y applied, invalid reload falls back to Ctrl+R,
#   disabling custom CSS removes the stylesheet, config persists all values and
#   pinned apps; ru labels retranslated in the open dialog. Harmless offscreen warnings.

# S5.2 real launch probe — PASS (no gloom errors; exit 124 = still running):
# QT_QPA_PLATFORM=offscreen QTWEBENGINE_DISABLE_SANDBOX=1 \
#   QTWEBENGINE_CHROMIUM_FLAGS='--no-sandbox --disable-gpu --disable-dev-shm-usage' \
#   XDG_CONFIG_HOME=<tmp>/config XDG_DATA_HOME=<tmp>/data \
#   timeout 8 .venv/bin/python -m gloom
# - prepared config (ru, midnight, wizard completed, Ctrl+N hotkey) plus a valid
#   custom.css: app stayed alive until timeout, no traceback in log.

# S5.1 non-GUI self-check — PASS (stdlib, isolated temp XDG dirs):
cd /home/void/My-Broyzer && python3 /tmp/opencode/gloom_s51_check.py
# - 3 built-in JSON presets load/validate; theme name keys exist in en/ru;
#   normalize/fallback for unknown theme ids; apply_theme(None, ...) safe.
# - config round-trip for general.language/theme/home_url, privacy mode/flag/
#   adblock, sidebar enabled/panel_width/pinned_apps (temp XDG dirs).
# - legacy config without new keys keeps safe theme/sidebar/privacy defaults.
# - invalid theme/language/sidebar/privacy values are coerced and survive
#   another save/load; en/ru key parity (127 keys).

# S5.1 offscreen GUI smoke — PASS (project venv, PySide6 6.12.1 + QtWebEngine):
cd /home/void/My-Broyzer && QT_QPA_PLATFORM=offscreen QTWEBENGINE_DISABLE_SANDBOX=1 \
  timeout 25 .venv/bin/python /tmp/opencode/gloom_s51_gui_smoke.py
# - first-run wizard accepted, Settings dialog opened, theme changed to midnight,
#   language to ru, adblock off, panel width 340; Save applied live and config
#   reloaded from disk with all values intact. Harmless offscreen Vulkan/GLX warnings.

# S5.1 real launch probe — PASS (no gloom errors; exit 124 = still running):
# QT_QPA_PLATFORM=offscreen QTWEBENGINE_DISABLE_SANDBOX=1 \
#   QTWEBENGINE_CHROMIUM_FLAGS='--no-sandbox --disable-gpu --disable-dev-shm-usage' \
#   XDG_CONFIG_HOME=<tmp>/config XDG_DATA_HOME=<tmp>/data \
#   timeout 8 .venv/bin/python -m gloom
# - prepared config with wizard_completed=true, theme=midnight, language=ru;
#   app stayed alive until timeout (expected), no traceback in log.

# S4.3 non-GUI self-check — PASS (101 assertions, stdlib, isolated temp XDG dirs):
cd /home/void/My-Broyzer && python3 /tmp/opencode/gloom_s43_check.py
# - cosmetic: domain/subdomain selection, generic + YouTube selectors, no playback
#   containers hidden, selector/domain/markup sanitization, payload cap/dedupe,
#   merge preserving bundled rules, JS snippet source safety.
# - network: bundled rules still block; protection of YouTube/essential hosts;
#   optional active rules apply staged additions while keeping protected domains.
# - metadata: 2 built-in lists, i18n name keys in en/ru, XDG paths, atomic writes.
# - update: no-source -> bundled; valid staged -> applied; invalid -> per-list
#   bundled fallback (partial); injected fetch success/failure; cancellation;
#   checked_at persistence; no leftover *.tmp files.

# S4.3 offscreen GUI check — PASS (43 assertions, project venv):
cd /home/void/My-Broyzer && QT_QPA_PLATFORM=offscreen timeout 60 .venv/bin/python /tmp/opencode/gloom_s43_gui_check.py
# - S4.2 interceptor/count/toggle still work; YouTube player request allowed.
# - one cosmetic script installed on default + isolated panel profile
#   (DocumentReady, main world); toggle removes/restores both scripts.
# - Update lists button starts a QThread, finishes without freezing; staged
#   network+cosmetic rules apply; corrupt list falls back per-list; en/ru labels.

# S4.3 real launch probe — PASS (no gloom errors; exit 124 = still running):
# QT_QPA_PLATFORM=offscreen XDG_CONFIG_HOME=<tmp>/config XDG_DATA_HOME=<tmp>/data \
#   timeout 8 .venv/bin/python -m gloom
# - harmless offscreen Vulkan/GLX warnings only after fixing PySide6
#   setRunsOnSubFrames API spelling.

# S4.2 non-GUI self-check — PASS (55 assertions):
cd /home/void/My-Broyzer && python3 /tmp/opencode/gloom_s42_check.py
# - bundled rules present; subdomain/exact matching; URL patterns; malformed
#   and empty URLs safe; YouTube/essential assets and first-party hosts never
#   blocked; top-level navigation never blocked, ad iframes blocked.
# - temp XDG_CONFIG_HOME/XDG_DATA_HOME under /tmp/opencode: toggle flag round-trips
#   via save_config/load_config; policy_from_config follows it; legacy config
#   without [privacy], bad flag and unset-mode stale flag fall back safely.
# - en/ru key parity (93 keys), all 7 new adblock keys present and non-empty.

# S4.2 offscreen GUI check — PASS (21 assertions, project venv):
cd /home/void/My-Broyzer && QT_QPA_PLATFORM=offscreen timeout 60 .venv/bin/python /tmp/opencode/gloom_s42_gui_check.py
# - interceptor created from S4.1 policy, default tab profile hooked, count label
#   starts at 0; fake ad request blocked + counted via signal; YouTube player
#   request allowed; a pinned app's isolated panel profile is hooked too.
# - button click disables interceptor, persists privacy.adblock_enabled=false,
#   further requests are not blocked/counted; ru labels verified; re-enable persists true.
# - harmless offscreen Vulkan/GLX warnings only.

# S4.2 real launch probe — PASS (no traceback; config unchanged):
# QT_QPA_PLATFORM=offscreen XDG_CONFIG_HOME=<tmp>/config XDG_DATA_HOME=<tmp>/data \
#   timeout 8 .venv/bin/python -m gloom   # exit 124 = still running as expected
# - privacy.mode=private, wizard_completed=true, adblock_enabled=true preserved.

# S4.1 non-GUI self-check — PASS (65 assertions):
cd /home/void/My-Broyzer && python3 /tmp/opencode/gloom_s41_check.py
# - temp XDG_CONFIG_HOME/XDG_DATA_HOME under /tmp/opencode: default privacy
#   mode=unset, flag=false; config created at XDG path; round-trip persists
#   mode/flag/adblock hint; en/ru key parity (10 new wizard keys, non-empty).
# - legacy config without [privacy], legacy mode without flag, invalid mode,
#   non-bool flag, explicit reset to unset -> wizard needed, safe fallbacks.
# - apply_privacy_mode rejects invalid values without mutating a confirmed config.
# - no telemetry key written to config; policy defaults verified per mode.

# S4.1 offscreen GUI smoke — PASS (project venv has PySide6 6.12.1 + QtWebEngine):
cd /home/void/My-Broyzer && timeout 100 .venv/bin/python /tmp/opencode/gloom_s41_gui_check.py
# - run 1: wizard_seen -> picked_private -> main window with 1 tab;
#   config.toml gets privacy.mode=private, wizard_completed=true, adblock_enabled=true.
# - run 2: no_wizard -> main window with 1 tab; clicking Русский persists
#   general.language=ru; session/window keys survive.
# - real launch probe: timeout 6 .venv/bin/python -m gloom (QT_QPA_PLATFORM=offscreen,
#   QTWEBENGINE_CHROMIUM_FLAGS=--no-sandbox ...) -> no traceback; first-run config
#   stays unset/false while the modal wizard waits.
cd /home/void/My-Broyzer && .venv/bin/python /tmp/opencode/gloom_s41_wizard_i18n_check.py
# PASS: wizard en/ru titles/buttons, legacy preselection, custom selection.

cd /home/void/My-Broyzer && python3 -c "import PySide6"
# System python3: still ModuleNotFoundError (earlier sessions limitation);
# use .venv/bin/python for GUI runs here.

# S3.3 non-GUI checks — PASS:
# - i18n en/ru key sets identical (76 keys), no new strings required, no empties.
# - temp XDG_DATA_HOME self-check (/tmp, stdlib tempfile): get_panels_dir()/get_panel_profile_dir()
#   resolve to $XDG_DATA_HOME/gloom/panels/<id>/ and sanitize_panel_id() makes unsafe names filesystem-safe
#   (../evil, dot-only, slashes, spaces) while preserving stable normal IDs.

# S3.2 non-GUI checks (previous, still relevant) — PASS:
# - compileall covered S3.2 panel/widget/main_window/strings wiring
# - i18n en/ru key sets identical (76 keys) with all 5 S3.2 panel keys present/non-empty
# - non-GUI script /tmp/opencode/gloom_s32_check.py (PYTHONPATH project root): PASS
# - static wiring checks: panel is parented as a non-layout overlay child, Esc shortcut wired,
#   sidebar app_activated -> main window toggle/close, panel close path unchecks sidebar button

# Non-GUI S3.1 self-check (script: /tmp/opencode/gloom_s31_check.py;
# temp XDG_CONFIG_HOME=/tmp/opencode/gloom-s31-check.*/config,
# XDG_DATA_HOME=/tmp/opencode/gloom-s31-check.*/data) — PASS (45 assertions):
# - app URL normalization (https/domain/localhost kept; search-like/unknown
#   scheme/about:blank/scheme-only URLs rejected)
# - model coercion of partial/bad entries with safe defaults; non-list -> []
# - raw-list normalization: bad/duplicate-id/duplicate-url entries skipped,
#   order reindexed to 0..n-1, enabled preserved
# - add/edit/remove/up/down/enable/disable; no-op moves and duplicate-URL edits
#   rejected; serialization round-trip preserves all six fields
# - config created at XDG path, pinned apps serialized as inline TOML tables,
#   enabled=false round-trips, general/window/session keys survive unchanged
# - old config without [sidebar], incomplete pinned entries and broken TOML all
#   fall back safely; sidebar.enabled/panel_width defaults still validated
# - en/ru key sets identical; all 25 sidebar keys present and non-empty

# Non-GUI S2.3 storage self-check (temp XDG_DATA_HOME=/tmp/opencode/gloom-s23-check.*/data,
# XDG_CONFIG_HOME=/tmp/opencode/gloom-s23-check.*/config) — PASS:
# - data dir/path resolution is XDG-aware
# - missing bookmarks/history files load as empty lists
# - malformed JSON and non-list/wrong-scheme entries fall back safely
# - add/list/update/remove bookmarks; duplicate URL updates in place; reload from disk survives
# - record/list/clear history; newest-first order; 1000-entry cap; reload from disk survives
# - atomic writes leave no *.tmp files
# - config.toml contains no bookmark/history keys after load/save

# Non-GUI S2.3 i18n check — PASS:
# - en/ru string tables have identical key sets
# - all 22 new S2.3 keys exist and are non-empty in both languages

# Non-GUI S2.1/S2.2 URL normalization sanity (PASS):
# normalize_url_input() cases:
# "" / "   " -> https://duckduckgo.com/
# "https://example.com/path?q=1" -> unchanged
# "http://example.com" -> unchanged
# "about:blank" -> unchanged
# "example.com" -> https://example.com
# "localhost:8080/test" -> https://localhost:8080/test
# "duck duck go" / "python docs" -> DuckDuckGo search URL
```

## Next session should do
Android polish/follow-up (S8.2): test the APK on a real Android device and across API 26/29/33/35 (including Android 9 storage permission flow for downloads), verify panel profile isolation behavior on devices with and without WebView Multi-Profile support, check Russian search placeholder/tab/panel layouts on small screens, exercise add/remove sidebar app, bookmarks/history dialogs, clear-on-exit, new-tab modes, share/external-link intents, and rotation/process-death session restore; consider release signing config and a JVM unit-test setup for `UrlHelper`/`AdBlocker`/`BrowserData`. Desktop follow-up remains the real-desktop visual QA of S7/S6.1 settings, downloads, PDF export, hotkeys and launcher; keep overlay panels, per-panel isolation, adblock, i18n parity and no-telemetry/no-blocking-startup rules intact on both platforms.
