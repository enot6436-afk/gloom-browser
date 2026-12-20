package com.gloom.browser;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.Dialog;
import android.app.DownloadManager;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.Insets;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.text.TextUtils;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.webkit.CookieManager;
import android.webkit.DownloadListener;
import android.webkit.URLUtil;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebStorage;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.ArrayAdapter;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageButton;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.Toast;

import androidx.webkit.CustomHeader;
import androidx.webkit.Profile;
import androidx.webkit.ProfileStore;
import androidx.webkit.WebSettingsCompat;
import androidx.webkit.WebViewCompat;
import androidx.webkit.WebViewFeature;

import java.io.ByteArrayInputStream;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;

/** Main Gloom Android browser: mobile toolbar, tabs, apps drawer, overlay panels and settings. */
public class MainActivity extends Activity {
    private static final int MAX_TABS = 16;
    private static final int REQ_WRITE_STORAGE = 91;

    // Incognito chrome (always dark purple, recognizable in any theme).
    private static final int INCOGNITO_BAR = 0xFF221C33;
    private static final int INCOGNITO_PILL = 0xFF342C4D;
    private static final int INCOGNITO_TEXT = 0xFFF5F2FF;
    private static final int INCOGNITO_MUTED = 0xFFB9AFD6;
    private static final int INCOGNITO_ACCENT = 0xFFA78BFA;
    private static final int INCOGNITO_BORDER = 0xFF4A4068;
    private static final int INCOGNITO_BUTTON = 0xFF6D4FD8;
    private static final String INCOGNITO_PREFIX = "gloom_incognito_";

    private Settings settings;
    private ThemeManager themes;
    private BrowserData data;

    private LinearLayout root, appBar, bottomBar;
    private LinearLayout addressPill;
    private ImageView siteIcon;
    private EditText address;
    private ImageButton btnApps, btnReload, btnMenu, btnBack, btnForward, btnHome, btnNewTab, btnTabs;
    private View bottomDivider;
    private FrameLayout tabsButton;
    private TextView tabCount;
    private ProgressBar progress;

    private FrameLayout contentFrame, webContainer, appsOverlay;
    private LinearLayout panelOverlay, panelHeader;
    private ImageView panelIcon;
    private TextView panelTitle;
    private ImageButton panelClose, panelOpenTab;
    private ProgressBar panelProgress;
    private FrameLayout panelWebContainer;

    private LinearLayout appsDrawer, appsGrid;
    private TextView appsTitle, appsSubtitle, appsAdd;
    private ImageButton appsClose;
    private View appsScrim;

    private LinearLayout tabsOverlay, tabsHeader, tabsFooter, tabsColumns;
    private TextView tabsTitle;
    private ImageButton tabsClose;
    private ScrollView tabsScroll;

    private final List<Tab> tabs = new ArrayList<>();
    private final Map<String, Panel> panels = new HashMap<>();
    private Tab activeTab;
    private int nextTabId = 1;
    private String openPanelAppId = null;
    private String incognitoProfile = null;
    private final AtomicInteger blockedCount = new AtomicInteger(0);
    private String lastIntentUrl = null;

    // HTML5 video / Fullscreen API overlay managed by WebChromeClient callbacks.
    private FrameLayout fullscreenContainer;
    private View fullscreenView;
    private WebChromeClient.CustomViewCallback fullscreenCallback;
    private int savedOrientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED;

    // Pending download waiting for storage permission on Android 8/9.
    private String pendingDlUrl, pendingDlUserAgent, pendingDlDisposition, pendingDlMime;
    private long pendingDlLength;

    private final class Tab {
        int id;
        WebView webView;
        String title;
        String url = "";
        boolean isStart = false;
        boolean incognito = false;
        String profileName = null;
    }

    private final class Panel {
        final PinnedApp app;
        final WebView webView;
        String title;
        boolean loaded = false;

        Panel(PinnedApp app, WebView webView) {
            this.app = app;
            this.webView = webView;
            this.title = app.name;
        }
    }

    @Override
    protected void attachBaseContext(Context base) {
        Settings s = new Settings(base);
        String lang = s.language();
        if ("en".equals(lang) || "ru".equals(lang)) {
            Locale locale = new Locale(lang);
            Locale.setDefault(locale);
            Configuration config = new Configuration(base.getResources().getConfiguration());
            config.setLocale(locale);
            super.attachBaseContext(base.createConfigurationContext(config));
        } else {
            super.attachBaseContext(base);
        }
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        settings = new Settings(this);
        themes = new ThemeManager(this);
        data = new BrowserData(this);
        setContentView(R.layout.activity_main);
        bindViews();
        setupEdgeToEdge();
        setupListeners();
        applyChromeTheme();
        rebuildSidebar();
        if (!restoreSession()) {
            Tab t = openNewTabFromSettings(false);
            if (t != null) activateTab(tabs.indexOf(t));
        }
        handleIntent(getIntent());
        // Delete leftover temporary incognito profiles after the UI is up (never blocks startup).
        root.post(this::cleanupStaleIncognitoProfiles);
    }

    private void setupEdgeToEdge() {
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            root.setOnApplyWindowInsetsListener((v, insets) -> {
                Insets bars = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.ime());
                v.setPadding(bars.left, bars.top, bars.right, bars.bottom);
                return insets;
            });
            root.requestApplyInsets();
        }
    }

    private void bindViews() {
        root = findViewById(R.id.root);
        appBar = findViewById(R.id.app_bar);
        btnApps = findViewById(R.id.btn_apps);
        addressPill = findViewById(R.id.address_pill);
        siteIcon = findViewById(R.id.site_icon);
        address = findViewById(R.id.address);
        btnReload = findViewById(R.id.btn_reload);
        btnMenu = findViewById(R.id.btn_menu);
        progress = findViewById(R.id.progress);
        contentFrame = findViewById(R.id.content_frame);
        webContainer = findViewById(R.id.web_container);
        panelOverlay = findViewById(R.id.panel_overlay);
        panelHeader = findViewById(R.id.panel_header);
        panelIcon = findViewById(R.id.panel_icon);
        panelTitle = findViewById(R.id.panel_title);
        panelOpenTab = findViewById(R.id.panel_open_tab);
        panelClose = findViewById(R.id.panel_close);
        panelProgress = findViewById(R.id.panel_progress);
        panelWebContainer = findViewById(R.id.panel_web_container);
        appsOverlay = findViewById(R.id.apps_overlay);
        appsScrim = findViewById(R.id.apps_scrim);
        appsDrawer = findViewById(R.id.apps_drawer);
        appsTitle = findViewById(R.id.apps_title);
        appsSubtitle = findViewById(R.id.apps_subtitle);
        appsClose = findViewById(R.id.apps_close);
        appsGrid = findViewById(R.id.apps_grid);
        appsAdd = findViewById(R.id.apps_add);
        tabsOverlay = findViewById(R.id.tabs_overlay);
        tabsHeader = findViewById(R.id.tabs_header);
        tabsTitle = findViewById(R.id.tabs_title);
        tabsClose = findViewById(R.id.tabs_close);
        tabsScroll = findViewById(R.id.tabs_scroll);
        tabsColumns = findViewById(R.id.tabs_columns);
        tabsFooter = findViewById(R.id.tabs_footer);
        bottomDivider = findViewById(R.id.bottom_divider);
        bottomBar = findViewById(R.id.bottom_bar);
        btnBack = findViewById(R.id.btn_back);
        btnForward = findViewById(R.id.btn_forward);
        btnHome = findViewById(R.id.btn_home);
        btnNewTab = findViewById(R.id.btn_new_tab);
        tabsButton = findViewById(R.id.tabs_button);
        btnTabs = findViewById(R.id.btn_tabs);
        tabCount = findViewById(R.id.tab_count);
    }

    private int dp(float value) {
        return Math.round(TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, value, getResources().getDisplayMetrics()));
    }

    private void toast(String message) {
        Toast.makeText(this, message, Toast.LENGTH_SHORT).show();
    }

    private void setupListeners() {
        btnApps.setOnClickListener(v -> toggleAppsDrawer());
        btnBack.setOnClickListener(v -> {
            if (activeTab != null && activeTab.webView.canGoBack()) activeTab.webView.goBack();
        });
        btnForward.setOnClickListener(v -> {
            if (activeTab != null && activeTab.webView.canGoForward()) activeTab.webView.goForward();
        });
        btnHome.setOnClickListener(v -> {
            if (activeTab != null) navigate(activeTab, settings.homeUrl());
        });
        btnReload.setOnClickListener(v -> reloadActive());
        btnNewTab.setOnClickListener(v -> newNormalTab());
        btnNewTab.setOnLongClickListener(v -> {
            newIncognitoTab();
            return true;
        });
        tabsButton.setOnClickListener(v -> toggleTabsOverlay());
        btnMenu.setOnClickListener(v -> showMenu());
        address.setOnEditorActionListener((v, actionId, event) -> {
            if (actionId == EditorInfo.IME_ACTION_GO || actionId == EditorInfo.IME_ACTION_DONE || actionId == EditorInfo.IME_ACTION_SEARCH) {
                submitAddress();
                return true;
            }
            return false;
        });
        address.setOnFocusChangeListener((v, hasFocus) -> {
            styleAddressPill();
            if (hasFocus) {
                // Mobile-browser behaviour: selecting the address field highlights the whole URL
                // so typing replaces it instead of appending to the old address.
                address.post(() -> {
                    if (address.hasFocus()) address.selectAll();
                });
            }
        });
        panelClose.setOnClickListener(v -> hidePanel());
        panelOpenTab.setOnClickListener(v -> openPanelInTab());
        appsScrim.setOnClickListener(v -> hideAppsDrawer());
        appsClose.setOnClickListener(v -> hideAppsDrawer());
        appsAdd.setOnClickListener(v -> showAddSidebarDialog(
                activeTab != null && !activeTab.isStart ? activeTab.title : "",
                activeTab != null && !activeTab.isStart ? activeTab.url : ""));
        tabsClose.setOnClickListener(v -> hideTabsOverlay());
        contentFrame.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> positionPanel());
    }

    private void submitAddress() {
        String text = address.getText() == null ? "" : address.getText().toString().trim();
        if (text.isEmpty() || activeTab == null) return;
        String url = UrlHelper.normalize(text, settings.engine(), settings.customSearchUrl());
        navigate(activeTab, url);
        address.clearFocus();
        InputMethodManager imm = (InputMethodManager) getSystemService(INPUT_METHOD_SERVICE);
        if (imm != null) imm.hideSoftInputFromWindow(address.getWindowToken(), 0);
    }

    private void reloadActive() {
        if (activeTab == null) return;
        int p = activeTab.webView.getProgress();
        if (!activeTab.isStart && p > 0 && p < 100) {
            activeTab.webView.stopLoading();
            return;
        }
        if (activeTab.isStart) {
            loadStartPage(activeTab);
        } else if (activeTab.url != null && !activeTab.url.isEmpty()) {
            activeTab.webView.reload();
        } else {
            loadStartPage(activeTab);
        }
    }

    // ------------------------------------------------------- Mobile chrome theme

    private boolean isIncognitoActive() {
        return activeTab != null && activeTab.incognito;
    }

    private int incognitoTabCount() {
        int c = 0;
        for (Tab t : tabs) if (t.incognito) c++;
        return c;
    }

    private void styleAddressPill() {
        boolean incognito = isIncognitoActive();
        String theme = settings.theme();
        int fill, stroke, text, muted;
        if (incognito) {
            fill = INCOGNITO_PILL;
            stroke = address.hasFocus() ? INCOGNITO_ACCENT : INCOGNITO_BORDER;
            text = INCOGNITO_TEXT;
            muted = INCOGNITO_MUTED;
        } else {
            fill = themes.card(theme);
            stroke = address.hasFocus() ? themes.accent(theme) : themes.border(theme);
            text = themes.text(theme);
            muted = themes.muted(theme);
        }
        addressPill.setBackground(ThemeManager.rounded(fill, dp(21), dp(1), stroke));
        address.setTextColor(text);
        address.setHintTextColor(muted);
    }

    private void applySystemBars(int color) {
        Window w = getWindow();
        boolean light = ThemeManager.isLight(color);
        if (Build.VERSION.SDK_INT >= 30) {
            w.setStatusBarColor(Color.TRANSPARENT);
            w.setNavigationBarColor(Color.TRANSPARENT);
            WindowInsetsController c = w.getInsetsController();
            if (c != null) {
                int mask = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                        | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
                c.setSystemBarsAppearance(light ? mask : 0, mask);
            }
        } else {
            w.setStatusBarColor(color);
            w.setNavigationBarColor(color);
            View decor = w.getDecorView();
            int flags = decor.getSystemUiVisibility();
            if (light) flags |= View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
            else flags &= ~View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
            if (Build.VERSION.SDK_INT >= 26) {
                if (light) flags |= View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
                else flags &= ~View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
            }
            decor.setSystemUiVisibility(flags);
        }
    }

    private void applyChromeTheme() {
        boolean incognito = isIncognitoActive();
        String themeId = settings.theme();
        int bg = themes.bg(themeId);
        int surface = themes.surface(themeId);
        int card = themes.card(themeId);
        int text = themes.text(themeId);
        int muted = themes.muted(themeId);
        int accent = themes.accent(themeId);
        int border = themes.border(themeId);
        int onAccent = themes.onAccent(themeId);

        int barColor, barText, barAccent, onBarAccent;
        if (incognito) {
            barColor = INCOGNITO_BAR;
            barText = INCOGNITO_TEXT;
            barAccent = INCOGNITO_ACCENT;
            onBarAccent = 0xFF1D1830;
        } else {
            barColor = surface;
            barText = text;
            barAccent = accent;
            onBarAccent = onAccent;
        }

        try {
            themes.applyWindow(this, themeId);
        } catch (Exception ignored) {}
        applySystemBars(barColor);

        root.setBackgroundColor(barColor);
        appBar.setBackgroundColor(barColor);
        bottomBar.setBackgroundColor(barColor);
        bottomDivider.setBackgroundColor(incognito ? 0xFF3B3354 : border);
        contentFrame.setBackgroundColor(bg);

        for (ImageButton b : new ImageButton[]{btnApps, btnReload, btnMenu, btnBack, btnForward, btnHome, btnTabs}) {
            b.setColorFilter(barText);
        }
        btnNewTab.setColorFilter(barAccent);
        tabCount.setTextColor(onBarAccent);
        tabCount.setBackground(ThemeManager.rounded(barAccent, dp(10), 0, 0));
        btnApps.setVisibility(settings.showSidebar() ? View.VISIBLE : View.GONE);

        styleAddressPill();
        progress.setProgressTintList(ColorStateList.valueOf(barAccent));
        progress.setProgressBackgroundTintList(ColorStateList.valueOf(incognito ? INCOGNITO_BORDER : border));

        // Overlay app panel (always follows the active site theme, not incognito chrome).
        panelOverlay.setBackground(ThemeManager.rounded(card, dp(18), dp(1), border));
        panelOverlay.setClipToOutline(true);
        panelHeader.setBackgroundColor(card);
        panelWebContainer.setBackgroundColor(bg);
        panelTitle.setTextColor(text);
        panelClose.setColorFilter(muted);
        panelOpenTab.setColorFilter(muted);
        panelProgress.setProgressTintList(ColorStateList.valueOf(accent));
        panelProgress.setProgressBackgroundTintList(ColorStateList.valueOf(border));

        // Apps drawer.
        appsDrawer.setBackground(ThemeManager.roundedCorners(card, 0, dp(24), dp(24), 0, dp(1), border));
        appsDrawer.setClipToOutline(true);
        appsTitle.setTextColor(text);
        appsSubtitle.setTextColor(muted);
        appsClose.setColorFilter(muted);
        appsAdd.setText("＋  " + getString(R.string.sidebar_add_title));
        appsAdd.setTextColor(onAccent);
        appsAdd.setBackground(ThemeManager.rounded(accent, dp(14), 0, 0));

        // Tabs switcher.
        tabsOverlay.setBackgroundColor(bg);
        tabsTitle.setTextColor(text);
        tabsClose.setColorFilter(muted);
        tabsScroll.setBackgroundColor(bg);
        tabsFooter.setBackgroundColor(bg);

        rebuildSidebar();
        refreshTabViews();
        updateAddressBar();
        updateNavButtons();
    }

    // ------------------------------------------------------------------ Tabs

    private Tab createTab(String targetUrl, boolean activate, boolean incognito) {
        if (tabs.size() >= MAX_TABS) {
            toast(getString(R.string.toast_max_tabs));
            return null;
        }
        Tab tab = new Tab();
        tab.id = nextTabId++;
        tab.incognito = incognito;
        if (incognito) tab.profileName = ensureIncognitoProfile();
        tab.title = getString(incognito ? R.string.tab_title_incognito : R.string.tab_title_start);
        WebView wv = new WebView(this);
        wv.setVisibility(View.GONE);
        configureNewWebView(wv, tab.profileName, tab, null);
        webContainer.addView(wv, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        tab.webView = wv;
        tabs.add(tab);

        if (targetUrl == null || targetUrl.isEmpty()) {
            loadStartPage(tab);
        } else if ("about:blank".equals(targetUrl)) {
            tab.url = "about:blank";
            tab.isStart = false;
            tab.title = getString(R.string.newtab_blank);
            wv.loadUrl("about:blank");
            updateTabTitle(tab);
        } else {
            navigate(tab, targetUrl);
        }
        refreshTabViews();
        if (activate) activateTab(tabs.indexOf(tab));
        return tab;
    }

    private Tab openNewTabFromSettings(boolean incognito) {
        if (incognito) return createTab(null, true, true);
        String mode = settings.newTabMode();
        if ("home".equals(mode)) return createTab(settings.homeUrl(), true, false);
        if ("blank".equals(mode)) return createTab("about:blank", true, false);
        return createTab(null, true, false);
    }

    private void newNormalTab() {
        hideTabsOverlay();
        hideAppsDrawer();
        Tab t = openNewTabFromSettings(false);
        if (t != null) activateTab(tabs.indexOf(t));
    }

    private void newIncognitoTab() {
        hideTabsOverlay();
        hideAppsDrawer();
        Tab t = openNewTabFromSettings(true);
        if (t != null) activateTab(tabs.indexOf(t));
    }

    private boolean restoreSession() {
        if (!settings.restoreTabs()) return false;
        BrowserData.Session session = data.loadSession();
        if (session.urls.isEmpty()) return false;
        int activeSaved = Math.max(0, Math.min(session.active, session.urls.size() - 1));
        Tab active = null;
        for (int i = 0; i < session.urls.size() && tabs.size() < MAX_TABS; i++) {
            String u = session.urls.get(i);
            String target = (u == null || u.isEmpty()) ? null : u;
            if (target != null && !UrlHelper.isHttpUrl(target) && !"about:blank".equals(target)) target = null;
            Tab t = createTab(target, false, false);
            if (i == activeSaved) active = t;
        }
        if (tabs.isEmpty()) return false;
        if (active == null) active = tabs.get(0);
        activateTab(tabs.indexOf(active));
        return true;
    }

    private void saveSession() {
        if (!settings.restoreTabs()) {
            data.clearSession();
            return;
        }
        List<String> urls = new ArrayList<>();
        int active = 0;
        for (Tab t : tabs) {
            if (t.incognito) continue;
            if (t == activeTab) active = urls.size();
            if (t.isStart || t.url == null) urls.add("");
            else urls.add(t.url);
        }
        if (urls.isEmpty()) {
            data.clearSession();
            return;
        }
        data.saveSession(urls, Math.min(active, urls.size() - 1));
    }

    private void activateTab(int index) {
        if (index < 0 || index >= tabs.size()) return;
        activeTab = tabs.get(index);
        for (Tab t : tabs) {
            t.webView.setVisibility(t == activeTab ? View.VISIBLE : View.GONE);
        }
        applyChromeTheme();
    }

    private void closeTab(Tab tab) {
        int idx = tabs.indexOf(tab);
        if (idx < 0) return;
        boolean wasActive = tab == activeTab;
        boolean wasIncognito = tab.incognito;
        tabs.remove(idx);
        webContainer.removeView(tab.webView);
        try {
            tab.webView.stopLoading();
            tab.webView.destroy();
        } catch (Exception ignored) {}
        if (wasIncognito && incognitoTabCount() == 0) cleanupIncognitoSession();

        if (tabs.isEmpty()) {
            activeTab = null;
            hideTabsOverlay();
            Tab fresh = openNewTabFromSettings(false);
            if (fresh != null) activateTab(tabs.indexOf(fresh));
            refreshTabViews();
            return;
        }
        if (wasActive) {
            int newIndex = Math.min(idx, tabs.size() - 1);
            activateTab(newIndex);
        } else {
            refreshTabViews();
        }
    }

    private void closeAllIncognitoTabs() {
        List<Tab> toClose = new ArrayList<>();
        for (Tab t : tabs) if (t.incognito) toClose.add(t);
        for (Tab t : toClose) closeTab(t);
    }

    private void refreshTabViews() {
        if (tabCount != null) {
            tabCount.setText(String.valueOf(tabs.size()));
            tabCount.setVisibility(tabs.isEmpty() ? View.INVISIBLE : View.VISIBLE);
        }
        if (tabsOverlay != null && tabsOverlay.getVisibility() == View.VISIBLE) rebuildTabsOverlay();
    }

    private void updateTabTitle(Tab tab) {
        if (tab == null) return;
        if (tabsOverlay != null && tabsOverlay.getVisibility() == View.VISIBLE) rebuildTabsOverlay();
    }

    // -------------------------------------------------------- Tabs switcher

    private void toggleTabsOverlay() {
        if (tabsOverlay.getVisibility() == View.VISIBLE) hideTabsOverlay();
        else showTabsOverlay();
    }

    private void showTabsOverlay() {
        hideAppsDrawer();
        rebuildTabsOverlay();
        tabsOverlay.animate().cancel();
        tabsOverlay.setVisibility(View.VISIBLE);
        tabsOverlay.setAlpha(0f);
        tabsOverlay.animate().alpha(1f).setDuration(150).start();
    }

    private void hideTabsOverlay() {
        if (tabsOverlay == null || tabsOverlay.getVisibility() != View.VISIBLE) return;
        tabsOverlay.animate().cancel();
        tabsOverlay.setVisibility(View.GONE);
    }

    private void rebuildTabsOverlay() {
        if (tabsColumns == null) return;
        String themeId = settings.theme();
        int bg = themes.bg(themeId);
        int card = themes.card(themeId);
        int hover = themes.hover(themeId);
        int border = themes.border(themeId);
        int text = themes.text(themeId);
        int muted = themes.muted(themeId);
        int accent = themes.accent(themeId);
        int onAccent = themes.onAccent(themeId);

        tabsOverlay.setBackgroundColor(bg);
        tabsTitle.setText(getString(R.string.tabs_title) + " · " + tabs.size());
        tabsTitle.setTextColor(text);
        tabsClose.setColorFilter(muted);
        tabsScroll.setBackgroundColor(bg);
        tabsFooter.setBackgroundColor(bg);

        tabsColumns.removeAllViews();
        LinearLayout left = new LinearLayout(this);
        left.setOrientation(LinearLayout.VERTICAL);
        LinearLayout right = new LinearLayout(this);
        right.setOrientation(LinearLayout.VERTICAL);
        tabsColumns.addView(left, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        tabsColumns.addView(right, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        for (int i = 0; i < tabs.size(); i++) {
            final Tab tab = tabs.get(i);
            boolean active = tab == activeTab;
            int activeColor = tab.incognito ? INCOGNITO_ACCENT : accent;

            LinearLayout cardView = new LinearLayout(this);
            cardView.setOrientation(LinearLayout.VERTICAL);
            cardView.setPadding(dp(11), dp(9), dp(7), dp(9));
            cardView.setBackground(ThemeManager.rounded(active ? hover : card, dp(16),
                    active ? dp(2) : dp(1), active ? activeColor : border));
            cardView.setClickable(true);
            cardView.setFocusable(true);

            LinearLayout top = new LinearLayout(this);
            top.setOrientation(LinearLayout.HORIZONTAL);
            top.setGravity(Gravity.CENTER_VERTICAL);
            ImageView smallIcon = new ImageView(this);
            if (tab.incognito) {
                smallIcon.setImageResource(R.drawable.ic_incognito);
                smallIcon.setColorFilter(INCOGNITO_ACCENT);
            } else if (tab.isStart) {
                smallIcon.setImageResource(R.drawable.ic_gloom);
            } else {
                smallIcon.setImageResource(R.drawable.ic_globe);
                smallIcon.setColorFilter(muted);
            }
            top.addView(smallIcon, new LinearLayout.LayoutParams(dp(17), dp(17)));

            TextView host = new TextView(this);
            String hostText;
            if (tab.isStart) hostText = getString(tab.incognito ? R.string.start_incognito_title : R.string.tab_title_start);
            else hostText = UrlHelper.hostOf(tab.url);
            host.setText(hostText);
            host.setTextColor(muted);
            host.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11f);
            host.setMaxLines(1);
            host.setEllipsize(TextUtils.TruncateAt.END);
            LinearLayout.LayoutParams hlp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            hlp.leftMargin = dp(6);
            top.addView(host, hlp);

            ImageButton closeBtn = new ImageButton(this);
            closeBtn.setImageResource(R.drawable.ic_close);
            closeBtn.setColorFilter(muted);
            closeBtn.setScaleType(ImageView.ScaleType.CENTER_INSIDE);
            closeBtn.setPadding(dp(5), dp(5), dp(5), dp(5));
            closeBtn.setBackground(null);
            closeBtn.setContentDescription(getString(R.string.tab_close));
            closeBtn.setOnClickListener(v -> {
                closeTab(tab);
                if (tabsOverlay.getVisibility() == View.VISIBLE) rebuildTabsOverlay();
            });
            top.addView(closeBtn, new LinearLayout.LayoutParams(dp(26), dp(26)));
            cardView.addView(top, new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

            TextView title = new TextView(this);
            String titleText = tab.title == null || tab.title.isEmpty() ? hostText : tab.title;
            title.setText(titleText);
            title.setTextColor(text);
            title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13.5f);
            title.setTypeface(Typeface.DEFAULT_BOLD);
            title.setMaxLines(2);
            title.setEllipsize(TextUtils.TruncateAt.END);
            title.setLineSpacing(0f, 1.05f);
            LinearLayout.LayoutParams tlp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f);
            tlp.topMargin = dp(6);
            cardView.addView(title, tlp);

            cardView.setOnClickListener(v -> {
                activateTab(tabs.indexOf(tab));
                hideTabsOverlay();
            });

            LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, dp(122));
            clp.setMargins(dp(4), dp(4), dp(4), dp(4));
            (i % 2 == 0 ? left : right).addView(cardView, clp);
        }

        tabsFooter.removeAllViews();
        TextView newNormal = sheetPillButton("＋  " + getString(R.string.tabs_new), accent, onAccent);
        newNormal.setOnClickListener(v -> {
            hideTabsOverlay();
            openNewTabFromSettings(false);
        });
        tabsFooter.addView(newNormal, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        TextView newIncog = sheetPillButton("＋  " + getString(R.string.tabs_new_incognito), INCOGNITO_BUTTON, 0xFFFFFFFF);
        newIncog.setOnClickListener(v -> {
            hideTabsOverlay();
            openNewTabFromSettings(true);
        });
        LinearLayout.LayoutParams frp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        frp.leftMargin = dp(8);
        tabsFooter.addView(newIncog, frp);
    }

    private void updateAddressBar() {
        if (activeTab == null) {
            if (!address.hasFocus()) address.setText("");
            return;
        }
        if (!address.hasFocus()) {
            address.setText(activeTab.isStart ? "" : (activeTab.url == null ? "" : activeTab.url));
        }
        boolean incognito = activeTab.incognito;
        String theme = settings.theme();
        String hint = getString(incognito ? R.string.address_hint_incognito : R.string.address_hint);
        address.setHint(hint);
        int iconRes;
        int tint;
        if (incognito) {
            iconRes = R.drawable.ic_incognito;
            tint = INCOGNITO_MUTED;
        } else if (activeTab.isStart) {
            iconRes = R.drawable.ic_search;
            tint = themes.muted(theme);
        } else if (activeTab.url != null && activeTab.url.startsWith("https://")) {
            iconRes = R.drawable.ic_lock;
            tint = themes.muted(theme);
        } else {
            iconRes = R.drawable.ic_globe;
            tint = themes.muted(theme);
        }
        siteIcon.setImageResource(iconRes);
        siteIcon.setColorFilter(tint);
    }

    private void updateNavButtons() {
        boolean loading = activeTab != null && !activeTab.isStart
                && activeTab.webView.getProgress() > 0 && activeTab.webView.getProgress() < 100;
        boolean canBack = activeTab != null && activeTab.webView.canGoBack();
        boolean canForward = activeTab != null && activeTab.webView.canGoForward();
        btnBack.setAlpha(canBack ? 1f : 0.35f);
        btnForward.setAlpha(canForward ? 1f : 0.35f);
        btnReload.setImageResource(loading ? R.drawable.ic_close : R.drawable.ic_refresh);
        btnReload.setContentDescription(getString(loading ? R.string.menu_stop : R.string.menu_reload));
        if (activeTab != null && !activeTab.isStart) {
            progress.setVisibility(loading ? View.VISIBLE : View.GONE);
            if (loading) progress.setProgress(activeTab.webView.getProgress());
        } else {
            progress.setVisibility(View.GONE);
        }
    }

    // --------------------------------------------------- Incognito profile lifecycle

    private String ensureIncognitoProfile() {
        try {
            if (!WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE)) return null;
        } catch (Exception e) {
            return null;
        }
        if (incognitoProfile == null) {
            incognitoProfile = INCOGNITO_PREFIX + System.currentTimeMillis();
        }
        return incognitoProfile;
    }

    private void purgeIncognitoProfile(String name) {
        if (name == null) return;
        try {
            if (!WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE)) return;
            ProfileStore store = ProfileStore.getInstance();
            boolean deleted = false;
            try {
                deleted = store.deleteProfile(name);
            } catch (Exception ignored) {}
            if (!deleted) {
                // Profile may still be referenced in this process: at least wipe its storage.
                try {
                    Profile p = store.getProfile(name);
                    if (p != null) {
                        try {
                            p.getCookieManager().removeAllCookies(null);
                            p.getCookieManager().flush();
                        } catch (Exception ignored) {}
                        try {
                            p.getWebStorage().deleteAllData();
                        } catch (Exception ignored) {}
                    }
                } catch (Exception ignored) {}
            }
        } catch (Exception ignored) {}
    }

    private void cleanupIncognitoSession() {
        String name = incognitoProfile;
        incognitoProfile = null;
        purgeIncognitoProfile(name);
    }

    private void cleanupStaleIncognitoProfiles() {
        try {
            if (!WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE)) return;
            ProfileStore store = ProfileStore.getInstance();
            for (String name : new ArrayList<>(store.getAllProfileNames())) {
                if (name != null && name.startsWith(INCOGNITO_PREFIX) && !name.equals(incognitoProfile)) {
                    purgeIncognitoProfile(name);
                }
            }
        } catch (Exception ignored) {}
    }

    // -------------------------------------------------------------- WebViews

    private void configureNewWebView(WebView wv, String profileName, Tab tab, Panel panel) {
        if (profileName != null) {
            try {
                if (WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE)) {
                    WebViewCompat.setProfile(wv, profileName);
                }
            } catch (Exception ignored) {}
        }
        applyWebSettings(wv);
        applyPrivacyHeaders(wv);
        wv.setWebViewClient(new GloomClient(tab, panel));
        wv.setWebChromeClient(new GloomChrome(tab, panel));
        wv.setDownloadListener(new GloomDownloadListener());
        wv.setBackgroundColor(themes.bg(settings.theme()));
    }

    private void applyWebSettings(WebView wv) {
        try {
            WebSettings ws = wv.getSettings();
            ws.setJavaScriptEnabled(settings.javascript());
            ws.setLoadsImagesAutomatically(settings.images());
            ws.setDomStorageEnabled(settings.domStorage());
            ws.setDatabaseEnabled(settings.domStorage());
            ws.setMediaPlaybackRequiresUserGesture(!settings.autoplay());
            ws.setJavaScriptCanOpenWindowsAutomatically(true);
            ws.setSupportMultipleWindows(false);
            ws.setAllowFileAccess(true);
            ws.setAllowContentAccess(true);
            ws.setBuiltInZoomControls(true);
            ws.setDisplayZoomControls(false);
            ws.setSupportZoom(true);
            ws.setUseWideViewPort(true);
            ws.setLoadWithOverviewMode(true);
            ws.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
            ws.setSafeBrowsingEnabled(true);
            try {
                WebSettingsCompat.setAlgorithmicDarkeningAllowed(ws, settings.forceDark());
            } catch (Exception ignored) {}
        } catch (Exception ignored) {}
    }

    private void applyPrivacyHeaders(WebView wv) {
        boolean dnt = settings.dnt();
        boolean gpc = settings.gpc();
        if (!WebViewFeature.isFeatureSupported(WebViewFeature.CUSTOM_REQUEST_HEADERS)) return;
        try {
            Profile profile = WebViewCompat.getProfile(wv);
            if (profile == null) return;
            profile.clearAllCustomHeaders();
            Set<String> rules = new HashSet<>(Arrays.asList("https://*", "http://*"));
            if (dnt) profile.addCustomHeader(new CustomHeader("DNT", "1", rules));
            if (gpc) profile.addCustomHeader(new CustomHeader("Sec-GPC", "1", rules));
        } catch (Exception ignored) {
            // Older WebViews: main-document headers are still sent by loadUrl below.
        }
    }

    private void applySettingsToAllWebViews() {
        for (Tab t : tabs) {
            applyWebSettings(t.webView);
            applyPrivacyHeaders(t.webView);
            if (t.isStart) {
                try {
                    t.webView.getSettings().setJavaScriptEnabled(true);
                } catch (Exception ignored) {}
            }
            t.webView.setBackgroundColor(themes.bg(settings.theme()));
        }
        for (Panel p : panels.values()) {
            applyWebSettings(p.webView);
            applyPrivacyHeaders(p.webView);
            p.webView.setBackgroundColor(themes.bg(settings.theme()));
        }
    }

    private Map<String, String> privacyHeaders() {
        Map<String, String> headers = new HashMap<>();
        if (settings.dnt()) headers.put("DNT", "1");
        if (settings.gpc()) headers.put("Sec-GPC", "1");
        return headers;
    }

    private void loadUrlWithHeaders(WebView wv, String url) {
        Map<String, String> headers = privacyHeaders();
        if (headers.isEmpty()) wv.loadUrl(url);
        else wv.loadUrl(url, headers);
    }

    private void loadStartPage(Tab tab) {
        tab.isStart = true;
        tab.url = "";
        tab.title = getString(tab.incognito ? R.string.tab_title_incognito : R.string.tab_title_start);
        try {
            // The bundled start page is trusted local HTML and needs JS for its
            // search field/clock even when scripts are disabled for websites.
            tab.webView.getSettings().setJavaScriptEnabled(true);
        } catch (Exception ignored) {}
        String html = StartPage.build(this, settings, themes, data.pinnedApps(), data.bookmarks(), tab.incognito);
        tab.webView.loadDataWithBaseURL("file:///android_asset/", html, "text/html", "utf-8", null);
        updateTabTitle(tab);
        if (tab == activeTab) {
            updateAddressBar();
            updateNavButtons();
        }
    }

    private void refreshStartPages() {
        for (Tab t : new ArrayList<>(tabs)) {
            if (t.isStart) loadStartPage(t);
        }
    }

    private void navigate(Tab tab, String url) {
        if (tab == null) return;
        String target = url == null ? "" : url.trim();
        if (target.isEmpty()) return;
        boolean wasStart = tab.isStart;
        tab.isStart = false;
        tab.url = target;
        tab.title = UrlHelper.hostOf(target).isEmpty() ? target : UrlHelper.hostOf(target);
        updateTabTitle(tab);
        if (wasStart) {
            try {
                tab.webView.getSettings().setJavaScriptEnabled(settings.javascript());
            } catch (Exception ignored) {}
        }
        loadUrlWithHeaders(tab.webView, target);
        if (tab == activeTab) {
            updateAddressBar();
            updateNavButtons();
        }
    }

    private void injectCosmetic(WebView wv) {
        if (settings.adblock() && settings.cosmetic()) {
            try {
                wv.evaluateJavascript(AdBlocker.cosmeticJs(), null);
            } catch (Exception ignored) {}
        }
    }

    private void handleStartAction(String url) {
        Uri uri = Uri.parse(url);
        String host = uri.getHost() == null ? "" : uri.getHost();
        if (activeTab == null) return;
        if ("search".equals(host)) {
            String q = uri.getQueryParameter("q");
            if (q != null && !q.trim().isEmpty()) {
                String target = UrlHelper.normalize(q, settings.engine(), settings.customSearchUrl());
                navigate(activeTab, target);
            }
        } else if ("open".equals(host)) {
            String target = uri.getQueryParameter("url");
            if (target != null && !target.trim().isEmpty()) {
                String u = target.trim();
                if (!UrlHelper.isHttpUrl(u) && !u.startsWith("file://")) {
                    if (UrlHelper.looksLikeHost(u)) u = "https://" + u;
                    else u = UrlHelper.normalize(u, settings.engine(), settings.customSearchUrl());
                }
                navigate(activeTab, u);
            }
        } else if ("home".equals(host)) {
            navigate(activeTab, settings.homeUrl());
        }
    }

    private boolean handleNavigation(WebView view, String url) {
        if (url == null) return false;
        if (url.startsWith("gloom-action://")) {
            handleStartAction(url);
            return true;
        }
        if (url.startsWith("http://") || url.startsWith("https://") || url.startsWith("about:")) {
            return false;
        }
        try {
            if (url.startsWith("intent:")) {
                Intent intent = Intent.parseUri(url, Intent.URI_INTENT_SCHEME);
                startActivity(intent);
            } else {
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
            }
        } catch (Exception ignored) {}
        return true;
    }

    private final class GloomClient extends WebViewClient {
        private final Tab tab;
        private final Panel panel;

        GloomClient(Tab tab, Panel panel) {
            this.tab = tab;
            this.panel = panel;
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            return handleNavigation(view, request.getUrl().toString());
        }

        @Override
        @SuppressWarnings("deprecation")
        public boolean shouldOverrideUrlLoading(WebView view, String url) {
            return handleNavigation(view, url);
        }

        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            if (settings.adblock() && !request.isForMainFrame()) {
                String url = request.getUrl() == null ? null : request.getUrl().toString();
                if (AdBlocker.shouldBlock(url)) {
                    blockedCount.incrementAndGet();
                    Map<String, String> headers = new HashMap<>();
                    headers.put("Cache-Control", "no-store");
                    return new WebResourceResponse("text/plain", "utf-8", 204, "No Content",
                            headers, new ByteArrayInputStream(new byte[0]));
                }
            }
            return null;
        }

        @Override
        public void onPageStarted(WebView view, String url, android.graphics.Bitmap favicon) {
            if (tab != null) {
                if (url != null && url.startsWith("file:///android_asset/")) {
                    tab.isStart = true;
                    tab.url = "";
                    tab.title = getString(tab.incognito ? R.string.tab_title_incognito : R.string.tab_title_start);
                    updateTabTitle(tab);
                    if (tab == activeTab) {
                        updateAddressBar();
                        updateNavButtons();
                    }
                } else if (url != null && (url.startsWith("http://") || url.startsWith("https://"))) {
                    tab.isStart = false;
                    tab.url = url;
                    if (tab == activeTab) {
                        updateAddressBar();
                        updateNavButtons();
                    }
                }
                if (tab == activeTab) {
                    progress.setVisibility(View.VISIBLE);
                    progress.setProgress(Math.max(5, view.getProgress()));
                }
            } else if (panel != null) {
                if (panelOverlay.getVisibility() == View.VISIBLE && openPanelAppId != null && openPanelAppId.equals(panel.app.id)) {
                    panelProgress.setVisibility(View.VISIBLE);
                }
            }
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            if (tab != null) {
                if (tab == activeTab) {
                    progress.setVisibility(View.GONE);
                    updateNavButtons();
                    updateAddressBar();
                }
                if (!tab.incognito && url != null && (url.startsWith("http://") || url.startsWith("https://"))) {
                    if (settings.rememberHistory()) data.addHistory(tab.title, url);
                    injectCosmetic(view);
                } else if (url != null && (url.startsWith("http://") || url.startsWith("https://"))) {
                    injectCosmetic(view);
                }
            } else if (panel != null) {
                if (openPanelAppId != null && openPanelAppId.equals(panel.app.id)) {
                    panelProgress.setVisibility(View.GONE);
                }
                injectCosmetic(view);
            }
        }
    }

    private final class GloomChrome extends WebChromeClient {
        private final Tab tab;
        private final Panel panel;

        GloomChrome(Tab tab, Panel panel) {
            this.tab = tab;
            this.panel = panel;
        }

        @Override
        public void onProgressChanged(WebView view, int newProgress) {
            if (tab != null && tab == activeTab && !tab.isStart) {
                progress.setVisibility(newProgress >= 100 ? View.GONE : View.VISIBLE);
                progress.setProgress(newProgress);
                updateNavButtons();
            } else if (panel != null && openPanelAppId != null && openPanelAppId.equals(panel.app.id)) {
                panelProgress.setVisibility(newProgress >= 100 ? View.GONE : View.VISIBLE);
                panelProgress.setProgress(newProgress);
            }
        }

        @Override
        public void onReceivedTitle(WebView view, String title) {
            if (title == null || title.trim().isEmpty()) return;
            if (tab != null) {
                if (!tab.isStart) {
                    tab.title = title;
                    updateTabTitle(tab);
                }
            } else if (panel != null) {
                panel.title = title;
                if (openPanelAppId != null && openPanelAppId.equals(panel.app.id) && panelOverlay.getVisibility() == View.VISIBLE) {
                    panelTitle.setText(title);
                }
            }
        }

        @Override
        public void onShowCustomView(View view, WebChromeClient.CustomViewCallback callback) {
            enterFullscreen(view, callback);
        }

        @Override
        @SuppressWarnings("deprecation")
        public void onShowCustomView(View view, int requestedOrientation, WebChromeClient.CustomViewCallback callback) {
            enterFullscreen(view, callback);
        }

        @Override
        public void onHideCustomView() {
            exitFullscreen();
        }
    }

    // ------------------------------------------------------------ Fullscreen video

    private void enterFullscreen(View view, WebChromeClient.CustomViewCallback callback) {
        if (view == null || callback == null) return;
        if (fullscreenView != null) {
            callback.onCustomViewHidden();
            return;
        }
        fullscreenView = view;
        fullscreenCallback = callback;
        savedOrientation = getRequestedOrientation();

        try {
            InputMethodManager imm = (InputMethodManager) getSystemService(INPUT_METHOD_SERVICE);
            if (imm != null && address != null) imm.hideSoftInputFromWindow(address.getWindowToken(), 0);
        } catch (Exception ignored) {}

        fullscreenContainer = new FrameLayout(this);
        fullscreenContainer.setBackgroundColor(Color.BLACK);
        fullscreenContainer.setClickable(true);
        fullscreenContainer.addView(view, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        ViewGroup content = findViewById(android.R.id.content);
        content.addView(fullscreenContainer, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        fullscreenContainer.requestFocus();

        setFullscreenBars(true);
        try {
            // Rotate to landscape like mobile Chrome when entering video fullscreen.
            setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
        } catch (Exception ignored) {}
    }

    private void exitFullscreen() {
        if (fullscreenView == null) return;
        WebChromeClient.CustomViewCallback callback = fullscreenCallback;
        fullscreenView = null;
        fullscreenCallback = null;
        try {
            if (fullscreenContainer != null) {
                fullscreenContainer.removeAllViews();
                ViewGroup content = findViewById(android.R.id.content);
                if (content != null) content.removeView(fullscreenContainer);
            }
        } catch (Exception ignored) {}
        fullscreenContainer = null;
        setFullscreenBars(false);
        try {
            setRequestedOrientation(savedOrientation);
        } catch (Exception ignored) {}
        if (callback != null) {
            try {
                callback.onCustomViewHidden();
            } catch (Exception ignored) {}
        }
        if (!isFinishing()) {
            try {
                applyChromeTheme();
            } catch (Exception ignored) {}
        }
    }

    @SuppressWarnings("deprecation")
    private void setFullscreenBars(boolean fullscreen) {
        Window window = getWindow();
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController controller = window.getInsetsController();
            if (controller != null) {
                if (fullscreen) {
                    controller.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                    controller.hide(WindowInsets.Type.systemBars());
                } else {
                    controller.show(WindowInsets.Type.systemBars());
                }
            }
        } else {
            View decor = window.getDecorView();
            int flags = decor.getSystemUiVisibility();
            if (fullscreen) {
                flags |= View.SYSTEM_UI_FLAG_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                        | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY;
            } else {
                flags &= ~(View.SYSTEM_UI_FLAG_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                        | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
            }
            decor.setSystemUiVisibility(flags);
        }
        if (!fullscreen) {
            try {
                applySystemBars(isIncognitoActive() ? INCOGNITO_BAR : themes.surface(settings.theme()));
            } catch (Exception ignored) {}
        }
    }

    private final class GloomDownloadListener implements DownloadListener {
        @Override
        public void onDownloadStart(String url, String userAgent, String contentDisposition, String mimetype, long contentLength) {
            startDownload(url, userAgent, contentDisposition, mimetype, contentLength);
        }
    }

    // ------------------------------------------------------------- Downloads

    private void startDownload(String url, String userAgent, String contentDisposition, String mimetype, long contentLength) {
        if (Build.VERSION.SDK_INT < 29 && checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED) {
            pendingDlUrl = url;
            pendingDlUserAgent = userAgent;
            pendingDlDisposition = contentDisposition;
            pendingDlMime = mimetype;
            pendingDlLength = contentLength;
            requestPermissions(new String[]{Manifest.permission.WRITE_EXTERNAL_STORAGE}, REQ_WRITE_STORAGE);
            return;
        }
        enqueueDownload(url, userAgent, contentDisposition, mimetype);
    }

    private void enqueueDownload(String url, String userAgent, String contentDisposition, String mimetype) {
        try {
            String fileName = URLUtil.guessFileName(url, contentDisposition, mimetype);
            DownloadManager.Request req = new DownloadManager.Request(Uri.parse(url));
            if (mimetype != null) req.setMimeType(mimetype);
            if (userAgent != null) req.addRequestHeader("User-Agent", userAgent);
            String cookie = CookieManager.getInstance().getCookie(url);
            if (cookie != null) req.addRequestHeader("Cookie", cookie);
            if (settings.dnt()) req.addRequestHeader("DNT", "1");
            if (settings.gpc()) req.addRequestHeader("Sec-GPC", "1");
            req.setTitle(fileName);
            req.setDescription(getString(R.string.app_name));
            req.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
            req.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, fileName);
            DownloadManager dm = (DownloadManager) getSystemService(DOWNLOAD_SERVICE);
            if (dm != null) dm.enqueue(req);
            toast(getString(R.string.toast_download_started, fileName));
        } catch (Exception e) {
            toast(String.valueOf(e.getMessage()));
        }
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_WRITE_STORAGE && pendingDlUrl != null) {
            if (grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
                String u = pendingDlUrl, ua = pendingDlUserAgent, cd = pendingDlDisposition, m = pendingDlMime;
                pendingDlUrl = null;
                enqueueDownload(u, ua, cd, m);
            } else {
                pendingDlUrl = null;
                toast(getString(R.string.toast_download_denied));
            }
        }
    }

    // ---------------------------------------------------- Pinned apps & panels

    private Drawable drawableForApp(PinnedApp app) {
        String key = app.iconKey == null ? "" : app.iconKey;
        if (key.isEmpty()) key = inferIconKey(app.url);
        if (!key.isEmpty()) {
            int resId = getResources().getIdentifier(key, "drawable", getPackageName());
            if (resId != 0) {
                try {
                    return getDrawable(resId);
                } catch (Exception ignored) {}
            }
        }
        try {
            return getDrawable(R.drawable.ic_gloom);
        } catch (Exception e) {
            return null;
        }
    }

    private String inferIconKey(String url) {
        String host = UrlHelper.hostOf(url);
        if (host.startsWith("www.")) host = host.substring(4);
        if (host.startsWith("m.")) host = host.substring(2);
        if (host.startsWith("mobile.")) host = host.substring(7);
        if (host.endsWith("youtube.com") || host.endsWith("youtu.be")) return "youtube";
        if (host.endsWith("telegram.org") || host.endsWith("t.me") || host.endsWith("telegram.me")) return "telegram";
        if (host.endsWith("whatsapp.com") || host.endsWith("wa.me")) return "whatsapp";
        if (host.endsWith("tiktok.com")) return "tiktok";
        if (host.endsWith("instagram.com")) return "instagram";
        if (host.endsWith("discord.com") || host.endsWith("discord.gg")) return "discord";
        if (host.endsWith("spotify.com")) return "spotify";
        if (host.endsWith("twitch.tv")) return "twitch";
        if (host.endsWith("x.com") || host.endsWith("twitter.com")) return "x";
        if (host.endsWith("vk.com") || host.endsWith("vk.ru")) return "vk";
        if (host.endsWith("reddit.com")) return "reddit";
        if (host.endsWith("pinterest.com")) return "pinterest";
        if (host.endsWith("gmail.com") || host.endsWith("mail.google.com")) return "gmail";
        if (host.endsWith("chatgpt.com") || host.endsWith("openai.com")) return "chatgpt";
        if (host.endsWith("github.com")) return "github";
        if (host.endsWith("netflix.com")) return "netflix";
        return "";
    }

    private void rebuildSidebar() {
        if (appsGrid == null) return;
        appsGrid.removeAllViews();
        String theme = settings.theme();
        int text = themes.text(theme);
        int muted = themes.muted(theme);
        int card = themes.card(theme);
        int surface = themes.surface(theme);
        int border = themes.border(theme);
        int accent = themes.accent(theme);
        List<PinnedApp> apps = data.pinnedApps();
        int shown = 0;
        LinearLayout row = null;
        for (PinnedApp app : apps) {
            if (!app.enabled) continue;
            if (shown % 3 == 0) {
                row = new LinearLayout(this);
                row.setOrientation(LinearLayout.HORIZONTAL);
                appsGrid.addView(row, new LinearLayout.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
            }
            LinearLayout tile = new LinearLayout(this);
            tile.setOrientation(LinearLayout.VERTICAL);
            tile.setGravity(Gravity.CENTER_HORIZONTAL);
            tile.setPadding(dp(2), dp(8), dp(2), dp(8));
            tile.setClickable(true);
            tile.setFocusable(true);
            tile.setContentDescription(app.name);
            tile.setBackground(ThemeManager.rounded(0x00000000, dp(16), 0, 0));

            FrameLayout box = new FrameLayout(this);
            box.setBackground(ThemeManager.rounded(surface, dp(17), dp(1), border));
            ImageView icon = new ImageView(this);
            icon.setImageDrawable(drawableForApp(app));
            icon.setScaleType(ImageView.ScaleType.FIT_CENTER);
            int pad = dp(10);
            icon.setPadding(pad, pad, pad, pad);
            box.addView(icon, new FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
            LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(dp(54), dp(54));
            tile.addView(box, blp);

            TextView name = new TextView(this);
            name.setText(app.name);
            name.setTextColor(text);
            name.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11.5f);
            name.setGravity(Gravity.CENTER);
            name.setMaxLines(1);
            name.setEllipsize(TextUtils.TruncateAt.END);
            LinearLayout.LayoutParams nlp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            nlp.topMargin = dp(6);
            tile.addView(name, nlp);

            tile.setOnClickListener(v -> {
                hideAppsDrawer();
                showPanel(app);
            });
            tile.setOnLongClickListener(v -> {
                showRemoveSidebarDialog(app);
                return true;
            });
            LinearLayout.LayoutParams tlp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            row.addView(tile, tlp);
            shown++;
        }
        // Fill remaining cells in last row with empty spacers for even 3-column grid.
        while (shown % 3 != 0 && row != null) {
            View spacer = new View(this);
            row.addView(spacer, new LinearLayout.LayoutParams(0, 1, 1f));
            shown++;
        }
        if (apps.isEmpty()) {
            TextView empty = new TextView(this);
            empty.setText(R.string.sidebar_add_hint);
            empty.setTextColor(muted);
            empty.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13f);
            empty.setPadding(dp(8), dp(12), dp(8), dp(12));
            appsGrid.addView(empty, new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        }
    }

    private void toggleAppsDrawer() {
        if (appsOverlay.getVisibility() == View.VISIBLE) hideAppsDrawer();
        else showAppsDrawer();
    }

    private void showAppsDrawer() {
        hideTabsOverlay();
        rebuildSidebar();
        appsOverlay.animate().cancel();
        appsDrawer.animate().cancel();
        appsOverlay.setVisibility(View.VISIBLE);
        appsOverlay.setAlpha(0f);
        appsDrawer.setTranslationX(-dp(28));
        appsOverlay.animate().alpha(1f).setDuration(150).start();
        appsDrawer.animate().translationX(0f).setDuration(180).start();
    }

    private void hideAppsDrawer() {
        if (appsOverlay.getVisibility() != View.VISIBLE) return;
        appsOverlay.animate().cancel();
        appsDrawer.animate().cancel();
        appsOverlay.animate().alpha(0f).setDuration(120).withEndAction(() -> {
            if (appsOverlay != null) appsOverlay.setVisibility(View.GONE);
        }).start();
    }

    private void togglePanel(PinnedApp app) {
        if (openPanelAppId != null && openPanelAppId.equals(app.id) && panelOverlay.getVisibility() == View.VISIBLE) {
            hidePanel();
        } else {
            showPanel(app);
        }
    }

    private void showPanel(PinnedApp app) {
        Panel panel = panels.get(app.id);
        if (panel == null) {
            WebView wv = new WebView(this);
            panel = new Panel(app, wv);
            configureNewWebView(wv, "panel_" + app.id, null, panel);
            panels.put(app.id, panel);
        }
        panelWebContainer.removeAllViews();
        if (panel.webView.getParent() instanceof ViewGroup) {
            ((ViewGroup) panel.webView.getParent()).removeView(panel.webView);
        }
        panelWebContainer.addView(panel.webView, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        panelTitle.setText(panel.title != null && !panel.title.isEmpty() ? panel.title : panel.app.name);
        panelIcon.setImageDrawable(drawableForApp(panel.app));
        panelOverlay.animate().cancel();
        panelOverlay.setVisibility(View.VISIBLE);
        panelOverlay.setAlpha(0f);
        panelOverlay.setTranslationY(dp(14));
        panelOverlay.animate().alpha(1f).translationY(0f).setDuration(170).start();
        openPanelAppId = app.id;
        positionPanel();
        rebuildSidebar();
        if (!panel.loaded) {
            panel.loaded = true;
            loadUrlWithHeaders(panel.webView, panel.app.url);
        }
    }

    private void positionPanel() {
        // Panel fills the content area as an overlay; the page underneath is never resized.
    }

    private void hidePanel() {
        if (panelOverlay.getVisibility() != View.VISIBLE) return;
        openPanelAppId = null;
        panelOverlay.animate().cancel();
        panelOverlay.animate().alpha(0f).setDuration(110).withEndAction(() -> {
            if (openPanelAppId == null) panelOverlay.setVisibility(View.GONE);
        }).start();
        panelProgress.setVisibility(View.GONE);
        rebuildSidebar();
    }

    private void openPanelInTab() {
        if (openPanelAppId == null) return;
        Panel p = panels.get(openPanelAppId);
        String url = p != null && p.webView.getUrl() != null ? p.webView.getUrl() : null;
        if (url == null || !UrlHelper.isHttpUrl(url)) url = p != null ? p.app.url : null;
        hidePanel();
        if (url != null && !url.isEmpty()) {
            Tab t = createTab(url, true, false);
            if (t != null) activateTab(tabs.indexOf(t));
        }
    }

    private void showRemoveSidebarDialog(PinnedApp app) {
        new AlertDialog.Builder(this)
                .setTitle(R.string.sidebar_remove_title)
                .setMessage(getString(R.string.sidebar_remove_message, app.name))
                .setPositiveButton(R.string.common_remove, (d, w) -> {
                    data.removePinnedApp(app.id);
                    Panel p = panels.remove(app.id);
                    if (p != null) {
                        try {
                            p.webView.destroy();
                        } catch (Exception ignored) {}
                    }
                    if (app.id.equals(openPanelAppId)) {
                        panelOverlay.setVisibility(View.GONE);
                        openPanelAppId = null;
                        panelWebContainer.removeAllViews();
                    }
                    rebuildSidebar();
                    refreshStartPages();
                })
                .setNegativeButton(R.string.common_cancel, null)
                .show();
    }

    private void showAddSidebarDialog(String prefillName, String prefillUrl) {
        LinearLayout box = dialogFieldsBox();
        EditText name = dialogEdit(getString(R.string.sidebar_add_name), prefillName);
        EditText url = dialogEdit(getString(R.string.sidebar_add_url), prefillUrl);
        box.addView(name);
        box.addView(url);
        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle(R.string.sidebar_add_title)
                .setView(box)
                .setPositiveButton(R.string.common_save, null)
                .setNegativeButton(R.string.common_cancel, null)
                .create();
        dialog.setOnShowListener(d -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            String n = name.getText().toString().trim();
            String u = url.getText().toString().trim();
            if (!UrlHelper.isHttpUrl(u) && UrlHelper.looksLikeHost(u)) u = "https://" + u;
            if (n.isEmpty() || !UrlHelper.isHttpUrl(u)) {
                toast(getString(R.string.address_hint));
                return;
            }
            boolean ok = data.addPinnedApp(n, u, inferIconKey(u));
            toast(getString(ok ? R.string.toast_sidebar_added : R.string.toast_sidebar_exists));
            if (ok) {
                dialog.dismiss();
                rebuildSidebar();
                refreshStartPages();
            }
        }));
        dialog.show();
    }

    // --------------------------------------------------------------- Dialogs

    private LinearLayout dialogFieldsBox() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(20), dp(8), dp(20), dp(4));
        return box;
    }

    private EditText dialogEdit(String hint, String value) {
        EditText e = new EditText(this);
        e.setHint(hint);
        e.setText(value == null ? "" : value);
        e.setSingleLine(true);
        e.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15f);
        return e;
    }

    private void showAddBookmark() {
        if (activeTab == null || activeTab.isStart || !UrlHelper.isHttpUrl(activeTab.url)) return;
        String title = activeTab.title == null || activeTab.title.trim().isEmpty()
                ? UrlHelper.hostOf(activeTab.url) : activeTab.title;
        boolean added = data.addBookmark(title, activeTab.url);
        toast(getString(added ? R.string.toast_bookmark_added : R.string.toast_bookmark_exists));
        if (added) refreshStartPages();
    }

    private void openLinkInActiveTab(String url) {
        if (url == null || url.isEmpty()) return;
        if (activeTab == null) {
            Tab t = createTab(url, true, false);
            if (t != null) activateTab(tabs.indexOf(t));
        } else {
            navigate(activeTab, url);
        }
    }

    // Bottom-sheet helpers for the mobile menu and bookmarks/history lists.

    private Drawable selectableItemBackground() {
        TypedValue tv = new TypedValue();
        if (getTheme().resolveAttribute(android.R.attr.selectableItemBackground, tv, true) && tv.resourceId != 0) {
            try {
                return getDrawable(tv.resourceId);
            } catch (Exception ignored) {}
        }
        return null;
    }

    private LinearLayout makeBottomSheet() {
        String theme = settings.theme();
        int surface = themes.surface(theme);
        int border = themes.border(theme);
        LinearLayout sheet = new LinearLayout(this);
        sheet.setOrientation(LinearLayout.VERTICAL);
        sheet.setBackground(ThemeManager.roundedCorners(surface, dp(22), dp(22), 0, 0, 0, 0));
        final int baseBottom = dp(12);
        sheet.setPadding(dp(10), dp(10), dp(10), baseBottom);
        sheet.setOnApplyWindowInsetsListener((v, insets) -> {
            if (Build.VERSION.SDK_INT >= 30) {
                Insets bars = insets.getInsets(WindowInsets.Type.systemBars());
                v.setPadding(v.getPaddingLeft(), v.getPaddingTop(), v.getPaddingRight(), baseBottom + bars.bottom);
            }
            return insets;
        });
        View handle = new View(this);
        handle.setBackground(ThemeManager.rounded(border, dp(2), 0, 0));
        LinearLayout.LayoutParams hlp = new LinearLayout.LayoutParams(dp(38), dp(4));
        hlp.gravity = Gravity.CENTER_HORIZONTAL;
        hlp.bottomMargin = dp(10);
        sheet.addView(handle, hlp);
        return sheet;
    }

    private Dialog presentBottomSheet(LinearLayout sheet) {
        Dialog dialog = new Dialog(this);
        dialog.requestWindowFeature(Window.FEATURE_NO_TITLE);
        dialog.setContentView(sheet);
        Window w = dialog.getWindow();
        if (w != null) {
            w.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
            w.setGravity(Gravity.BOTTOM);
            w.addFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND);
            WindowManager.LayoutParams lp = w.getAttributes();
            lp.dimAmount = 0.45f;
            w.setAttributes(lp);
        }
        dialog.show();
        if (w != null) {
            w.setLayout(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        }
        return dialog;
    }

    private void addMenuDivider(LinearLayout sheet, int color) {
        View div = new View(this);
        div.setBackgroundColor(color);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1));
        lp.setMargins(dp(12), dp(6), dp(12), dp(6));
        sheet.addView(div, lp);
    }

    private void addMenuRow(LinearLayout sheet, int iconRes, String label, int textColor, int iconColor, Runnable action) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(dp(12), 0, dp(12), 0);
        ImageView icon = new ImageView(this);
        icon.setImageResource(iconRes);
        icon.setColorFilter(iconColor);
        row.addView(icon, new LinearLayout.LayoutParams(dp(22), dp(22)));
        TextView tv = new TextView(this);
        tv.setText(label);
        tv.setTextColor(textColor);
        tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15.5f);
        tv.setMaxLines(1);
        tv.setEllipsize(TextUtils.TruncateAt.END);
        LinearLayout.LayoutParams tlp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        tlp.leftMargin = dp(14);
        row.addView(tv, tlp);
        if (action != null) {
            row.setClickable(true);
            row.setFocusable(true);
            Drawable bg = selectableItemBackground();
            if (bg != null) row.setBackground(bg);
            row.setOnClickListener(v -> action.run());
        }
        sheet.addView(row, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(50)));
    }

    private void addSheetTitle(LinearLayout sheet, String title, int color) {
        TextView tv = new TextView(this);
        tv.setText(title);
        tv.setTextColor(color);
        tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18f);
        tv.setTypeface(Typeface.DEFAULT_BOLD);
        tv.setPadding(dp(12), dp(2), dp(12), dp(8));
        sheet.addView(tv, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
    }

    private TextView sheetPillButton(String label, int bg, int textColor) {
        TextView b = new TextView(this);
        b.setText(label);
        b.setTextColor(textColor);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14.5f);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setGravity(Gravity.CENTER);
        b.setPadding(dp(10), dp(12), dp(10), dp(12));
        b.setBackground(ThemeManager.rounded(bg, dp(14), 0, 0));
        b.setClickable(true);
        b.setFocusable(true);
        return b;
    }

    private void showMenu() {
        hideAppsDrawer();
        String theme = settings.theme();
        int text = themes.text(theme);
        int muted = themes.muted(theme);
        int accent = themes.accent(theme);
        int border = themes.border(theme);
        final int purple = 0xFF8B5CF6;
        final int red = 0xFFE5484D;
        LinearLayout sheet = makeBottomSheet();
        Dialog dialog = presentBottomSheet(sheet);
        boolean hasPage = activeTab != null && !activeTab.isStart && UrlHelper.isHttpUrl(activeTab.url);
        int incogTabs = incognitoTabCount();

        addMenuRow(sheet, R.drawable.ic_add, getString(R.string.menu_new_tab), text, accent, () -> {
            dialog.dismiss();
            newNormalTab();
        });
        addMenuRow(sheet, R.drawable.ic_incognito, getString(R.string.menu_new_incognito), text, purple, () -> {
            dialog.dismiss();
            newIncognitoTab();
        });
        addMenuDivider(sheet, border);
        addMenuRow(sheet, R.drawable.ic_bookmarks, getString(R.string.menu_bookmarks), text, muted, () -> {
            dialog.dismiss();
            showBookmarksSheet();
        });
        addMenuRow(sheet, R.drawable.ic_history, getString(R.string.menu_history), text, muted, () -> {
            dialog.dismiss();
            showHistorySheet();
        });
        if (hasPage) {
            addMenuRow(sheet, R.drawable.ic_bookmark, getString(R.string.menu_add_bookmark), text, muted, () -> {
                dialog.dismiss();
                showAddBookmark();
            });
            addMenuRow(sheet, R.drawable.ic_apps, getString(R.string.menu_add_sidebar), text, muted, () -> {
                dialog.dismiss();
                showAddSidebarDialog(activeTab.title == null ? UrlHelper.hostOf(activeTab.url) : activeTab.title, activeTab.url);
            });
            addMenuRow(sheet, R.drawable.ic_share, getString(R.string.menu_share), text, muted, () -> {
                dialog.dismiss();
                if (activeTab != null && !activeTab.isStart && activeTab.url != null) {
                    Intent send = new Intent(Intent.ACTION_SEND);
                    send.setType("text/plain");
                    send.putExtra(Intent.EXTRA_TEXT, activeTab.url);
                    startActivity(Intent.createChooser(send, getString(R.string.menu_share)));
                }
            });
        }
        addMenuDivider(sheet, border);
        addMenuRow(sheet, R.drawable.ic_shield, getString(R.string.toast_blocked_count, blockedCount.get()), muted, accent, null);
        if (incogTabs > 0) {
            addMenuRow(sheet, R.drawable.ic_incognito, getString(R.string.menu_close_incognito), red, red, () -> {
                dialog.dismiss();
                closeAllIncognitoTabs();
            });
        }
        addMenuRow(sheet, R.drawable.ic_settings, getString(R.string.menu_settings), text, muted, () -> {
            dialog.dismiss();
            showSettingsDialog();
        });
    }

    private void showBookmarksSheet() {
        List<LinkItem> items = data.bookmarks();
        showLinkListSheet(getString(R.string.dialog_bookmarks_title), items, false);
    }

    private void showHistorySheet() {
        List<LinkItem> items = data.history();
        showLinkListSheet(getString(R.string.dialog_history_title), items, true);
    }

    private void showLinkListSheet(String title, List<LinkItem> items, boolean history) {
        String theme = settings.theme();
        int text = themes.text(theme);
        int muted = themes.muted(theme);
        int accent = themes.accent(theme);
        int hover = themes.hover(theme);
        LinearLayout sheet = makeBottomSheet();
        addSheetTitle(sheet, title, text);
        final Dialog[] holder = new Dialog[1];

        if (items.isEmpty()) {
            TextView empty = new TextView(this);
            empty.setText(R.string.dialog_none);
            empty.setTextColor(muted);
            empty.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f);
            empty.setPadding(dp(12), dp(12), dp(12), dp(16));
            sheet.addView(empty, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        } else {
            ScrollView sv = new ScrollView(this);
            LinearLayout list = new LinearLayout(this);
            list.setOrientation(LinearLayout.VERTICAL);
            list.setPadding(0, 0, 0, dp(6));
            for (LinkItem item : items) {
                LinearLayout row = new LinearLayout(this);
                row.setOrientation(LinearLayout.HORIZONTAL);
                row.setGravity(Gravity.CENTER_VERTICAL);
                row.setPadding(dp(12), dp(9), dp(12), dp(9));
                row.setClickable(true);
                row.setFocusable(true);
                Drawable bg = selectableItemBackground();
                if (bg != null) row.setBackground(bg);

                ImageView icon = new ImageView(this);
                icon.setImageResource(R.drawable.ic_globe);
                icon.setColorFilter(muted);
                row.addView(icon, new LinearLayout.LayoutParams(dp(20), dp(20)));

                LinearLayout texts = new LinearLayout(this);
                texts.setOrientation(LinearLayout.VERTICAL);
                TextView t = new TextView(this);
                t.setText(item.title == null || item.title.isEmpty() ? UrlHelper.hostOf(item.url) : item.title);
                t.setTextColor(text);
                t.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14.5f);
                t.setMaxLines(1);
                t.setEllipsize(TextUtils.TruncateAt.END);
                texts.addView(t, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
                TextView u = new TextView(this);
                u.setText(item.url);
                u.setTextColor(muted);
                u.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11.5f);
                u.setMaxLines(1);
                u.setEllipsize(TextUtils.TruncateAt.END);
                texts.addView(u, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
                LinearLayout.LayoutParams tlp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
                tlp.leftMargin = dp(12);
                row.addView(texts, tlp);
                row.setOnClickListener(v -> {
                    if (holder[0] != null) holder[0].dismiss();
                    openLinkInActiveTab(item.url);
                });
                list.addView(row, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
            }
            sv.addView(list);
            int maxH = (int) (getResources().getDisplayMetrics().heightPixels * 0.48f);
            int wanted = dp(8) + items.size() * dp(58);
            sheet.addView(sv, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, Math.min(maxH, wanted)));
        }

        if (history && !items.isEmpty()) {
            TextView clear = sheetPillButton(getString(R.string.dialog_clear_history), hover, accent);
            LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            clp.setMargins(dp(10), dp(8), dp(10), dp(2));
            clear.setOnClickListener(v -> {
                data.clearHistory();
                if (holder[0] != null) holder[0].dismiss();
            });
            sheet.addView(clear, clp);
        }
        holder[0] = presentBottomSheet(sheet);
    }

    private void handleIntent(Intent intent) {
        if (intent == null) return;
        Uri uri = intent.getData();
        if (uri == null) return;
        String url = uri.toString();
        if (lastIntentUrl != null && lastIntentUrl.equals(url)) return;
        if (!UrlHelper.isHttpUrl(url)) return;
        lastIntentUrl = url;
        Tab t = createTab(url, true, false);
        if (t != null) activateTab(tabs.indexOf(t));
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleIntent(intent);
    }

    // -------------------------------------------------------------- Settings

    private TextView sectionTitle(String text) {
        TextView tv = new TextView(this);
        tv.setText(text);
        tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12f);
        tv.setTypeface(Typeface.DEFAULT_BOLD);
        tv.setAllCaps(true);
        tv.setLetterSpacing(0.08f);
        tv.setTextColor(themes.accent(settings.theme()));
        tv.setPadding(0, dp(18), 0, dp(6));
        return tv;
    }

    private TextView fieldLabel(String text, int muted) {
        TextView tv = new TextView(this);
        tv.setText(text);
        tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13f);
        tv.setTextColor(muted);
        tv.setPadding(0, dp(8), 0, dp(2));
        return tv;
    }

    private CheckBox addCheck(LinearLayout parent, String text, boolean checked, int textColor, int accent, int border) {
        CheckBox cb = new CheckBox(this);
        cb.setText(text);
        cb.setTextColor(textColor);
        cb.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14.5f);
        cb.setChecked(checked);
        cb.setPadding(0, dp(6), 0, dp(6));
        try {
            cb.setButtonTintList(new ColorStateList(
                    new int[][]{new int[]{android.R.attr.state_checked}, new int[]{-android.R.attr.state_checked}},
                    new int[]{accent, border}));
        } catch (Exception ignored) {}
        parent.addView(cb, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        return cb;
    }

    private EditText addEdit(LinearLayout parent, String hint, String value, int textColor, int muted, int accent) {
        EditText edit = new EditText(this);
        edit.setHint(hint);
        edit.setText(value == null ? "" : value);
        edit.setSingleLine(true);
        edit.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14.5f);
        edit.setTextColor(textColor);
        edit.setHintTextColor(muted);
        edit.setBackgroundTintList(ColorStateList.valueOf(accent));
        edit.setPadding(dp(4), dp(10), dp(4), dp(10));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, dp(4), 0, dp(6));
        parent.addView(edit, lp);
        return edit;
    }

    private Spinner addSpinner(LinearLayout parent, String label, String[] items, int selected, int textColor, int surface, int accent, int muted) {
        parent.addView(fieldLabel(label, muted));
        Spinner spinner = new Spinner(this);
        ArrayAdapter<String> adapter = new ArrayAdapter<String>(this, android.R.layout.simple_spinner_item, items) {
            @Override
            public View getView(int position, View convertView, ViewGroup parentView) {
                TextView tv = (TextView) super.getView(position, convertView, parentView);
                tv.setTextColor(textColor);
                tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14.5f);
                tv.setPadding(dp(2), dp(8), dp(2), dp(8));
                return tv;
            }

            @Override
            public View getDropDownView(int position, View convertView, ViewGroup parentView) {
                TextView tv = (TextView) super.getDropDownView(position, convertView, parentView);
                tv.setTextColor(textColor);
                tv.setBackgroundColor(surface);
                tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14.5f);
                tv.setPadding(dp(14), dp(12), dp(14), dp(12));
                return tv;
            }
        };
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        spinner.setAdapter(adapter);
        if (selected >= 0 && selected < items.length) spinner.setSelection(selected);
        try {
            spinner.setBackgroundTintList(ColorStateList.valueOf(accent));
        } catch (Exception ignored) {}
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, 0, 0, dp(4));
        parent.addView(spinner, lp);
        return spinner;
    }

    private TextView accentButton(String label, int bg, int textColor, int radius) {
        TextView b = new TextView(this);
        b.setText(label);
        b.setTextColor(textColor);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14.5f);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setGravity(Gravity.CENTER);
        b.setPadding(dp(16), dp(11), dp(16), dp(11));
        b.setBackground(ThemeManager.rounded(bg, dp(radius), 0, 0));
        b.setClickable(true);
        b.setFocusable(true);
        return b;
    }

    private void showSettingsDialog() {
        String themeId = settings.theme();
        int surface = themes.surface(themeId);
        int text = themes.text(themeId);
        int muted = themes.muted(themeId);
        int accent = themes.accent(themeId);
        int onAccent = themes.onAccent(themeId);
        int hover = themes.hover(themeId);
        int border = themes.border(themeId);

        Dialog dialog = new Dialog(this);
        dialog.requestWindowFeature(Window.FEATURE_NO_TITLE);
        LinearLayout shell = new LinearLayout(this);
        shell.setOrientation(LinearLayout.VERTICAL);
        shell.setPadding(dp(18), dp(14), dp(18), dp(10));
        shell.setBackground(ThemeManager.rounded(surface, dp(20), dp(1), border));

        LinearLayout header = new LinearLayout(this);
        header.setOrientation(LinearLayout.HORIZONTAL);
        header.setGravity(Gravity.CENTER_VERTICAL);
        TextView title = new TextView(this);
        title.setText(R.string.settings_title);
        title.setTextColor(text);
        title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20f);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        header.addView(title, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        TextView cancel = accentButton(getString(R.string.common_cancel), hover, text, 12);
        TextView save = accentButton(getString(R.string.common_save), accent, onAccent, 12);
        LinearLayout.LayoutParams btnLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        btnLp.setMargins(dp(6), 0, 0, 0);
        header.addView(cancel, btnLp);
        LinearLayout.LayoutParams saveLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        saveLp.setMargins(dp(6), 0, 0, 0);
        header.addView(save, saveLp);
        shell.addView(header);

        ScrollView scroll = new ScrollView(this);
        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(0, dp(4), 0, dp(16));
        scroll.addView(content);
        shell.addView(scroll, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        // Appearance
        content.addView(sectionTitle(getString(R.string.settings_appearance)));
        List<ThemeManager.Theme> themeList = themes.themes();
        String[] themeIds = new String[themeList.size()];
        String[] themeNames = new String[themeList.size()];
        int themeIndex = 0;
        for (int i = 0; i < themeList.size(); i++) {
            themeIds[i] = themeList.get(i).id;
            int resId = getResources().getIdentifier("theme_" + themeIds[i], "string", getPackageName());
            themeNames[i] = resId != 0 ? getString(resId) : themeIds[i];
            if (themeIds[i].equals(themeId)) themeIndex = i;
        }
        Spinner themeSpinner = addSpinner(content, getString(R.string.settings_theme), themeNames, themeIndex, text, surface, accent, muted);
        String[] langCodes = {"system", "en", "ru"};
        String[] langNames = {getString(R.string.settings_language_system), "English", "Русский"};
        int langIndex = 0;
        for (int i = 0; i < langCodes.length; i++) if (langCodes[i].equals(settings.language())) langIndex = i;
        Spinner langSpinner = addSpinner(content, getString(R.string.settings_language), langNames, langIndex, text, surface, accent, muted);
        CheckBox showSidebar = addCheck(content, getString(R.string.settings_show_sidebar), settings.showSidebar(), text, accent, border);

        // General
        content.addView(sectionTitle(getString(R.string.settings_general)));
        String[] engineNames = new String[UrlHelper.ENGINE_IDS.length];
        int engineIndex = 0;
        for (int i = 0; i < UrlHelper.ENGINE_IDS.length; i++) {
            int resId = getResources().getIdentifier("engine_" + UrlHelper.ENGINE_IDS[i], "string", getPackageName());
            engineNames[i] = resId != 0 ? getString(resId) : UrlHelper.ENGINE_IDS[i];
            if (UrlHelper.ENGINE_IDS[i].equals(settings.engine())) engineIndex = i;
        }
        Spinner engineSpinner = addSpinner(content, getString(R.string.settings_search_engine), engineNames, engineIndex, text, surface, accent, muted);
        EditText customSearch = addEdit(content, getString(R.string.settings_custom_search), settings.customSearchUrl(), text, muted, accent);
        EditText homeUrl = addEdit(content, getString(R.string.settings_home_url), settings.homeUrl(), text, muted, accent);
        String[] newTabModes = {"start", "home", "blank"};
        String[] newTabNames = {getString(R.string.newtab_start), getString(R.string.newtab_home), getString(R.string.newtab_blank)};
        int newTabIndex = 0;
        for (int i = 0; i < newTabModes.length; i++) if (newTabModes[i].equals(settings.newTabMode())) newTabIndex = i;
        Spinner newTabSpinner = addSpinner(content, getString(R.string.settings_new_tab_mode), newTabNames, newTabIndex, text, surface, accent, muted);
        CheckBox restoreTabs = addCheck(content, getString(R.string.settings_restore_tabs), settings.restoreTabs(), text, accent, border);
        CheckBox confirmClose = addCheck(content, getString(R.string.settings_confirm_close), settings.confirmClose(), text, accent, border);

        // Websites
        content.addView(sectionTitle(getString(R.string.settings_content)));
        CheckBox js = addCheck(content, getString(R.string.settings_javascript), settings.javascript(), text, accent, border);
        CheckBox images = addCheck(content, getString(R.string.settings_images), settings.images(), text, accent, border);
        CheckBox autoplay = addCheck(content, getString(R.string.settings_autoplay), settings.autoplay(), text, accent, border);
        CheckBox domStorage = addCheck(content, getString(R.string.settings_dom_storage), settings.domStorage(), text, accent, border);
        CheckBox forceDark = addCheck(content, getString(R.string.settings_force_dark), settings.forceDark(), text, accent, border);

        // Privacy
        content.addView(sectionTitle(getString(R.string.settings_privacy)));
        CheckBox adblock = addCheck(content, getString(R.string.settings_adblock), settings.adblock(), text, accent, border);
        CheckBox cosmetic = addCheck(content, getString(R.string.settings_cosmetic), settings.cosmetic(), text, accent, border);
        CheckBox dnt = addCheck(content, getString(R.string.settings_dnt), settings.dnt(), text, accent, border);
        CheckBox gpc = addCheck(content, getString(R.string.settings_gpc), settings.gpc(), text, accent, border);
        CheckBox rememberHistory = addCheck(content, getString(R.string.settings_remember_history), settings.rememberHistory(), text, accent, border);
        CheckBox clearCookiesExit = addCheck(content, getString(R.string.settings_clear_cookies_on_exit), settings.clearCookiesOnExit(), text, accent, border);
        CheckBox clearCacheExit = addCheck(content, getString(R.string.settings_clear_cache_on_exit), settings.clearCacheOnExit(), text, accent, border);
        TextView blockedLabel = new TextView(this);
        blockedLabel.setText(getString(R.string.settings_blocked_session, blockedCount.get()));
        blockedLabel.setTextColor(muted);
        blockedLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12.5f);
        blockedLabel.setPadding(0, dp(4), 0, dp(4));
        content.addView(blockedLabel);

        // New tab page
        content.addView(sectionTitle(getString(R.string.settings_newtab)));
        CheckBox ntMascot = addCheck(content, getString(R.string.settings_newtab_mascot), settings.newtabMascot(), text, accent, border);
        CheckBox ntTiles = addCheck(content, getString(R.string.settings_newtab_tiles), settings.newtabTiles(), text, accent, border);
        CheckBox ntBookmarks = addCheck(content, getString(R.string.settings_newtab_bookmarks), settings.newtabBookmarks(), text, accent, border);
        CheckBox ntHome = addCheck(content, getString(R.string.settings_newtab_home_link), settings.newtabHomeLink(), text, accent, border);
        CheckBox ntClock = addCheck(content, getString(R.string.settings_newtab_clock), settings.newtabClock(), text, accent, border);
        CheckBox ntSearch = addCheck(content, getString(R.string.settings_newtab_search), settings.newtabSearch(), text, accent, border);

        // Data
        content.addView(sectionTitle(getString(R.string.settings_data)));
        TextView clearBtn = accentButton(getString(R.string.settings_clear_data), hover, text, 12);
        LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        clp.setMargins(0, dp(4), 0, dp(4));
        content.addView(clearBtn, clp);
        clearBtn.setOnClickListener(v -> new AlertDialog.Builder(this)
                .setTitle(R.string.settings_clear_data)
                .setMessage(R.string.settings_clear_data_desc)
                .setPositiveButton(R.string.common_clear, (d, w) -> {
                    clearBrowsingData();
                    blockedCount.set(0);
                    blockedLabel.setText(getString(R.string.settings_blocked_session, blockedCount.get()));
                    toast(getString(R.string.settings_clear_done));
                })
                .setNegativeButton(R.string.common_cancel, null)
                .show());

        // About
        content.addView(sectionTitle(getString(R.string.settings_about)));
        TextView about = new TextView(this);
        about.setText(R.string.settings_about_text);
        about.setTextColor(muted);
        about.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13f);
        about.setLineSpacing(0f, 1.15f);
        content.addView(about);
        TextView version = new TextView(this);
        try {
            String ver = getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
            version.setText(getString(R.string.settings_version, ver));
        } catch (Exception e) {
            version.setText("");
        }
        version.setTextColor(muted);
        version.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12f);
        version.setPadding(0, dp(8), 0, 0);
        content.addView(version);

        cancel.setOnClickListener(v -> dialog.dismiss());
        save.setOnClickListener(v -> {
            boolean newLangDiffers = !langCodes[langSpinner.getSelectedItemPosition()].equals(settings.language());
            settings.setTheme(themeIds[themeSpinner.getSelectedItemPosition()]);
            settings.setLanguage(langCodes[langSpinner.getSelectedItemPosition()]);
            settings.setShowSidebar(showSidebar.isChecked());

            settings.setEngine(UrlHelper.ENGINE_IDS[engineSpinner.getSelectedItemPosition()]);
            String customRaw = customSearch.getText().toString().trim();
            settings.setCustomSearchUrl(UrlHelper.normalizeTemplate(customRaw));
            String homeRaw = homeUrl.getText().toString().trim();
            if (!UrlHelper.isHttpUrl(homeRaw) && UrlHelper.looksLikeHost(homeRaw)) homeRaw = "https://" + homeRaw;
            if (UrlHelper.isHttpUrl(homeRaw)) settings.setHomeUrl(homeRaw);
            settings.setNewTabMode(newTabModes[newTabSpinner.getSelectedItemPosition()]);
            settings.setRestoreTabs(restoreTabs.isChecked());
            settings.setConfirmClose(confirmClose.isChecked());

            settings.setJavascript(js.isChecked());
            settings.setImages(images.isChecked());
            settings.setAutoplay(autoplay.isChecked());
            settings.setDomStorage(domStorage.isChecked());
            settings.setForceDark(forceDark.isChecked());

            settings.setAdblock(adblock.isChecked());
            settings.setCosmetic(cosmetic.isChecked());
            settings.setDnt(dnt.isChecked());
            settings.setGpc(gpc.isChecked());
            settings.setRememberHistory(rememberHistory.isChecked());
            settings.setClearCookiesOnExit(clearCookiesExit.isChecked());
            settings.setClearCacheOnExit(clearCacheExit.isChecked());

            settings.setNewtabMascot(ntMascot.isChecked());
            settings.setNewtabTiles(ntTiles.isChecked());
            settings.setNewtabBookmarks(ntBookmarks.isChecked());
            settings.setNewtabHomeLink(ntHome.isChecked());
            settings.setNewtabClock(ntClock.isChecked());
            settings.setNewtabSearch(ntSearch.isChecked());

            dialog.dismiss();
            if (newLangDiffers) {
                recreate();
            } else {
                applyChromeTheme();
                applySettingsToAllWebViews();
                refreshStartPages();
            }
        });

        dialog.setContentView(shell);
        dialog.show();
        Window w = dialog.getWindow();
        if (w != null) {
            w.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
            int width = (int) (getResources().getDisplayMetrics().widthPixels * 0.96f);
            int height = (int) (getResources().getDisplayMetrics().heightPixels * 0.9f);
            w.setLayout(width, height);
        }
    }

    // ----------------------------------------------------------- Browsing data

    private void clearBrowsingData() {
        try {
            if (WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE)) {
                ProfileStore store = ProfileStore.getInstance();
                for (String name : new ArrayList<>(store.getAllProfileNames())) {
                    Profile p = store.getProfile(name);
                    if (p == null) continue;
                    try {
                        p.getCookieManager().removeAllCookies(null);
                        p.getCookieManager().flush();
                    } catch (Exception ignored) {}
                    try {
                        p.getWebStorage().deleteAllData();
                    } catch (Exception ignored) {}
                }
            } else {
                CookieManager.getInstance().removeAllCookies(null);
                CookieManager.getInstance().flush();
                WebStorage.getInstance().deleteAllData();
            }
        } catch (Exception ignored) {
            try {
                CookieManager.getInstance().removeAllCookies(null);
                CookieManager.getInstance().flush();
                WebStorage.getInstance().deleteAllData();
            } catch (Exception ignored2) {}
        }
        for (Tab t : tabs) {
            try {
                t.webView.clearCache(true);
                t.webView.clearHistory();
            } catch (Exception ignored) {}
        }
        for (Panel p : panels.values()) {
            try {
                p.webView.clearCache(true);
                p.webView.clearHistory();
            } catch (Exception ignored) {}
        }
        data.clearHistory();
        refreshStartPages();
        updateNavButtons();
    }

    private void clearCookiesOnExit() {
        try {
            if (WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE)) {
                ProfileStore store = ProfileStore.getInstance();
                for (String name : new ArrayList<>(store.getAllProfileNames())) {
                    Profile p = store.getProfile(name);
                    if (p == null) continue;
                    try {
                        p.getCookieManager().removeAllCookies(null);
                        p.getCookieManager().flush();
                    } catch (Exception ignored) {}
                }
            } else {
                CookieManager cm = CookieManager.getInstance();
                cm.removeAllCookies(null);
                cm.flush();
            }
        } catch (Exception ignored) {}
    }

    private void clearCacheOnExit() {
        for (Tab t : tabs) {
            try {
                t.webView.clearCache(true);
            } catch (Exception ignored) {}
        }
        for (Panel p : panels.values()) {
            try {
                p.webView.clearCache(true);
            } catch (Exception ignored) {}
        }
        try {
            WebView probe = new WebView(this);
            probe.clearCache(true);
            probe.destroy();
        } catch (Exception ignored) {}
    }

    // --------------------------------------------------------------- Lifecycle

    private void confirmExit() {
        if (settings.confirmClose() && tabs.size() > 1) {
            new AlertDialog.Builder(this)
                    .setTitle(R.string.close_tabs_title)
                    .setMessage(getString(R.string.close_tabs_message, tabs.size()))
                    .setPositiveButton(R.string.close_tabs_exit, (d, w) -> finish())
                    .setNegativeButton(R.string.common_cancel, null)
                    .show();
        } else {
            finish();
        }
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        if (fullscreenView != null) {
            exitFullscreen();
            return;
        }
        if (appsOverlay.getVisibility() == View.VISIBLE) {
            hideAppsDrawer();
            return;
        }
        if (tabsOverlay.getVisibility() == View.VISIBLE) {
            hideTabsOverlay();
            return;
        }
        if (panelOverlay.getVisibility() == View.VISIBLE) {
            hidePanel();
            return;
        }
        if (activeTab != null && activeTab.webView.canGoBack()) {
            activeTab.webView.goBack();
            return;
        }
        confirmExit();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (fullscreenView != null) setFullscreenBars(true);
    }

    @Override
    protected void onPause() {
        saveSession();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        if (fullscreenView != null) exitFullscreen();
        if (isFinishing()) {
            if (settings.clearCookiesOnExit()) clearCookiesOnExit();
            if (settings.clearCacheOnExit()) clearCacheOnExit();
            if (!settings.restoreTabs()) data.clearSession();
        }
        for (Panel p : new ArrayList<>(panels.values())) {
            try {
                p.webView.destroy();
            } catch (Exception ignored) {}
        }
        panels.clear();
        for (Tab t : new ArrayList<>(tabs)) {
            try {
                t.webView.stopLoading();
                t.webView.destroy();
            } catch (Exception ignored) {}
        }
        tabs.clear();
        cleanupIncognitoSession();
        super.onDestroy();
    }
}
