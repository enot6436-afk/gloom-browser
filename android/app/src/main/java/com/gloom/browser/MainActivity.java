package com.gloom.browser;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.Dialog;
import android.app.DownloadManager;
import android.content.Context;
import android.content.Intent;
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
import android.text.InputType;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.Menu;
import android.view.MenuItem;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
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
import android.widget.AdapterView;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.ImageButton;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.PopupMenu;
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
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;

/** Main Gloom Android browser window: tabs, toolbar, sidebar overlay panels and settings. */
public class MainActivity extends Activity {
    private static final int MAX_TABS = 16;
    private static final int REQ_WRITE_STORAGE = 91;
    private static final int MENU_NEW_TAB = 1;
    private static final int MENU_HOME = 2;
    private static final int MENU_ADD_BOOKMARK = 3;
    private static final int MENU_BOOKMARKS = 4;
    private static final int MENU_HISTORY = 5;
    private static final int MENU_ADD_SIDEBAR = 6;
    private static final int MENU_SHARE = 7;
    private static final int MENU_SETTINGS = 8;
    private static final int MENU_BLOCKED = 100;

    private Settings settings;
    private ThemeManager themes;
    private BrowserData data;

    private LinearLayout root;
    private LinearLayout toolbar;
    private HorizontalScrollView tabScroll;
    private LinearLayout tabStrip;
    private EditText address;
    private ImageButton btnSidebar, btnBack, btnForward, btnReload, btnMenu;
    private ProgressBar progress;
    private FrameLayout contentFrame, webContainer, panelWebContainer;
    private LinearLayout sidebar, panelOverlay, panelHeader;
    private TextView panelTitle;
    private ImageView panelIcon;
    private ImageButton panelClose;
    private ProgressBar panelProgress;

    private final List<Tab> tabs = new ArrayList<>();
    private final Map<String, Panel> panels = new HashMap<>();
    private Tab activeTab;
    private int activeIndex = -1;
    private int nextTabId = 1;
    private String openPanelAppId = null;
    private final AtomicInteger blockedCount = new AtomicInteger(0);
    private String lastIntentUrl = null;

    // Pending download waiting for storage permission on Android 8/9.
    private String pendingDlUrl, pendingDlUserAgent, pendingDlDisposition, pendingDlMime;
    private long pendingDlLength;

    private final class Tab {
        int id;
        WebView webView;
        LinearLayout view;
        TextView titleView;
        String title;
        String url = "";
        boolean isStart = false;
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
            Tab t = openNewTabFromSettings();
            if (t != null) activateTab(tabs.indexOf(t));
        }
        handleIntent(getIntent());
    }

    private void setupEdgeToEdge() {
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            root.setOnApplyWindowInsetsListener((v, insets) -> {
                Insets bars = insets.getInsets(WindowInsets.Type.systemBars());
                v.setPadding(bars.left, bars.top, bars.right, bars.bottom);
                return insets;
            });
            root.requestApplyInsets();
        }
    }

    private void bindViews() {
        root = findViewById(R.id.root);
        toolbar = findViewById(R.id.toolbar);
        tabScroll = findViewById(R.id.tab_scroll);
        tabStrip = findViewById(R.id.tab_strip);
        address = findViewById(R.id.address);
        btnSidebar = findViewById(R.id.btn_sidebar);
        btnBack = findViewById(R.id.btn_back);
        btnForward = findViewById(R.id.btn_forward);
        btnReload = findViewById(R.id.btn_reload);
        btnMenu = findViewById(R.id.btn_menu);
        progress = findViewById(R.id.progress);
        contentFrame = findViewById(R.id.content_frame);
        webContainer = findViewById(R.id.web_container);
        panelWebContainer = findViewById(R.id.panel_web_container);
        sidebar = findViewById(R.id.sidebar);
        panelOverlay = findViewById(R.id.panel_overlay);
        panelHeader = findViewById(R.id.panel_header);
        panelTitle = findViewById(R.id.panel_title);
        panelIcon = findViewById(R.id.panel_icon);
        panelClose = findViewById(R.id.panel_close);
        panelProgress = findViewById(R.id.panel_progress);
    }

    private int dp(float value) {
        return Math.round(TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, value, getResources().getDisplayMetrics()));
    }

    private int themeColor(String token, int fallback) {
        return themes.color(settings.theme(), token, fallback);
    }

    private void toast(String message) {
        Toast.makeText(this, message, Toast.LENGTH_SHORT).show();
    }

    private void setupListeners() {
        btnSidebar.setOnClickListener(v -> {
            boolean newValue = !settings.showSidebar();
            settings.setShowSidebar(newValue);
            if (!newValue) hidePanel();
            applyChromeTheme();
            rebuildSidebar();
        });
        btnBack.setOnClickListener(v -> {
            if (activeTab != null && activeTab.webView.canGoBack()) {
                activeTab.webView.goBack();
            }
        });
        btnForward.setOnClickListener(v -> {
            if (activeTab != null && activeTab.webView.canGoForward()) {
                activeTab.webView.goForward();
            }
        });
        btnReload.setOnClickListener(v -> reloadActive());
        btnMenu.setOnClickListener(v -> showMenu());
        panelClose.setOnClickListener(v -> hidePanel());
        address.setOnEditorActionListener((v, actionId, event) -> {
            if (actionId == EditorInfo.IME_ACTION_GO || actionId == EditorInfo.IME_ACTION_DONE || actionId == EditorInfo.IME_ACTION_SEARCH) {
                submitAddress();
                return true;
            }
            return false;
        });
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
        if (activeTab.webView.getProgress() < 100 && activeTab.webView.getProgress() > 0 && !activeTab.isStart) {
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

    private void applyChromeTheme() {
        String themeId = settings.theme();
        int bg = themes.bg(themeId);
        int surface = themes.surface(themeId);
        int card = themes.card(themeId);
        int text = themes.text(themeId);
        int muted = themes.muted(themeId);
        int accent = themes.accent(themeId);
        int border = themes.border(themeId);
        themes.applyWindow(this, themeId);
        root.setBackgroundColor(bg);
        toolbar.setBackgroundColor(surface);
        tabScroll.setBackgroundColor(surface);
        sidebar.getParent();
        address.setTextColor(text);
        address.setHintTextColor(muted);
        for (ImageButton b : new ImageButton[]{btnSidebar, btnBack, btnForward, btnReload, btnMenu}) {
            b.setColorFilter(text);
        }
        progress.setProgressTintList(ColorStateList.valueOf(accent));
        progress.setProgressBackgroundTintList(ColorStateList.valueOf(border));
        panelOverlay.setBackground(ThemeManager.rounded(card, dp(18), dp(1), border));
        panelOverlay.setElevation(dp(16));
        panelHeader.setBackground(ThemeManager.rounded(card, dp(18), 0, 0));
        panelTitle.setTextColor(text);
        panelIcon.setColorFilter(null);
        panelClose.setColorFilter(muted);
        panelProgress.setProgressTintList(ColorStateList.valueOf(accent));
        panelProgress.setProgressBackgroundTintList(ColorStateList.valueOf(border));
        if (sidebar.getParent() instanceof View) ((View) sidebar.getParent()).setBackgroundColor(surface);
        rebuildSidebar();
        refreshTabViews();
        updateAddressBar();
        updateNavButtons();
    }

    // ------------------------------------------------------------------ Tabs

    private Tab createTab(String targetUrl, boolean activate) {
        if (tabs.size() >= MAX_TABS) {
            toast(getString(R.string.toast_max_tabs));
            return null;
        }
        Tab tab = new Tab();
        tab.id = nextTabId++;
        tab.title = getString(R.string.tab_title_start);
        WebView wv = new WebView(this);
        FrameLayout.LayoutParams wlp = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
        wv.setLayoutParams(wlp);
        wv.setVisibility(View.GONE);
        configureNewWebView(wv, false, null, tab, null);
        webContainer.addView(wv);
        tab.webView = wv;

        LinearLayout tabView = new LinearLayout(this);
        tabView.setOrientation(LinearLayout.HORIZONTAL);
        tabView.setGravity(Gravity.CENTER_VERTICAL);
        tabView.setPadding(dp(10), 0, dp(4), 0);
        LinearLayout.LayoutParams tlp = new LinearLayout.LayoutParams(dp(152), dp(32));
        tlp.setMargins(dp(3), dp(3), dp(3), dp(3));
        tabView.setLayoutParams(tlp);
        TextView title = new TextView(this);
        title.setSingleLine(true);
        title.setEllipsize(android.text.TextUtils.TruncateAt.END);
        title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12.5f);
        title.setText(tab.title);
        tabView.addView(title, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        TextView close = new TextView(this);
        close.setText("×");
        close.setGravity(Gravity.CENTER);
        close.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17f);
        int closeSize = dp(26);
        tabView.addView(close, new LinearLayout.LayoutParams(closeSize, closeSize));
        tabView.setOnClickListener(v -> activateTab(tabs.indexOf(tab)));
        close.setOnClickListener(v -> closeTab(tab));
        tab.view = tabView;
        tab.titleView = title;
        tabStrip.addView(tabView);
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

    private Tab openNewTabFromSettings() {
        String mode = settings.newTabMode();
        if ("home".equals(mode)) {
            return createTab(settings.homeUrl(), true);
        }
        if ("blank".equals(mode)) {
            return createTab("about:blank", true);
        }
        return createTab(null, true);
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
            // Avoid auto-opening non-http garbage from old sessions.
            if (target != null && !UrlHelper.isHttpUrl(target) && !"about:blank".equals(target)) target = null;
            Tab t = createTab(target, false);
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
        for (Tab t : tabs) {
            if (t.isStart || t.url == null) urls.add("");
            else urls.add(t.url);
        }
        int active = activeTab == null ? 0 : Math.max(0, tabs.indexOf(activeTab));
        data.saveSession(urls, active);
    }

    private void activateTab(int index) {
        if (index < 0 || index >= tabs.size()) return;
        activeIndex = index;
        activeTab = tabs.get(index);
        for (Tab t : tabs) {
            t.webView.setVisibility(t == activeTab ? View.VISIBLE : View.GONE);
        }
        updateAddressBar();
        updateNavButtons();
        refreshTabViews();
        View tabView = activeTab.view;
        tabScroll.post(() -> tabScroll.smoothScrollTo(Math.max(0, tabView.getLeft() - dp(24)), 0));
    }

    private void closeTab(Tab tab) {
        int idx = tabs.indexOf(tab);
        if (idx < 0) return;
        boolean wasActive = tab == activeTab;
        tabs.remove(idx);
        webContainer.removeView(tab.webView);
        tabStrip.removeView(tab.view);
        try {
            tab.webView.stopLoading();
            tab.webView.destroy();
        } catch (Exception ignored) {}
        if (tabs.isEmpty()) {
            activeTab = null;
            activeIndex = -1;
            Tab fresh = openNewTabFromSettings();
            if (fresh != null) activateTab(tabs.indexOf(fresh));
            return;
        }
        if (wasActive) {
            int newIndex = Math.min(idx, tabs.size() - 1);
            activateTab(newIndex);
        } else {
            activeIndex = tabs.indexOf(activeTab);
            refreshTabViews();
        }
    }

    private void refreshTabViews() {
        String themeIdStr = settings.theme();
        int card = themes.card(themeIdStr);
        int hover = themes.hover(themeIdStr);
        int accent = themes.accent(themeIdStr);
        int border = themes.border(themeIdStr);
        int text = themes.text(themeIdStr);
        int muted = themes.muted(themeIdStr);
        for (Tab t : tabs) {
            boolean active = t == activeTab;
            t.view.setBackground(ThemeManager.rounded(active ? hover : card, dp(10), dp(1), active ? accent : border));
            if (t.titleView != null) {
                t.titleView.setTextColor(active ? text : muted);
                t.titleView.setText(t.title == null ? "" : t.title);
            }
            if (t.view.getChildCount() > 1) {
                View close = t.view.getChildAt(1);
                if (close instanceof TextView) ((TextView) close).setTextColor(active ? text : muted);
            }
        }
    }

    private void updateTabTitle(Tab tab) {
        if (tab == null) return;
        if (tab.titleView != null) tab.titleView.setText(tab.title == null ? "" : tab.title);
    }

    private void updateAddressBar() {
        if (activeTab == null) {
            address.setText("");
            return;
        }
        if (activeTab.isStart) address.setText("");
        else address.setText(activeTab.url == null ? "" : activeTab.url);
        address.setHint(activeTab.isStart ? getString(R.string.address_hint) : getString(R.string.address_hint));
    }

    private void updateNavButtons() {
        boolean loading = activeTab != null && !activeTab.isStart && activeTab.webView.getProgress() > 0 && activeTab.webView.getProgress() < 100;
        btnBack.setAlpha(activeTab != null && activeTab.webView.canGoBack() ? 1f : 0.35f);
        btnForward.setAlpha(activeTab != null && activeTab.webView.canGoForward() ? 1f : 0.35f);
        btnReload.setContentDescription(getString(loading ? R.string.menu_stop : R.string.tab_new));
        if (activeTab != null && !activeTab.isStart) {
            progress.setVisibility(loading ? View.VISIBLE : View.GONE);
            if (loading) progress.setProgress(activeTab.webView.getProgress());
        } else {
            progress.setVisibility(View.GONE);
        }
    }

    // -------------------------------------------------------------- WebViews

    private void configureNewWebView(WebView wv, boolean isPanel, String panelId, Tab tab, Panel panel) {
        if (isPanel && panelId != null) {
            try {
                if (WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE)) {
                    WebViewCompat.setProfile(wv, "panel_" + panelId);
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
        tab.title = getString(R.string.tab_title_start);
        try {
            // The bundled start page is trusted local HTML and needs JS for its
            // search field/tiles/clock even when scripts are disabled for websites.
            tab.webView.getSettings().setJavaScriptEnabled(true);
        } catch (Exception ignored) {}
        String html = StartPage.build(this, settings, themes, data.pinnedApps(), data.bookmarks());
        tab.webView.loadDataWithBaseURL("file:///android_asset/", html, "text/html", "utf-8", null);
        updateTabTitle(tab);
        if (tab == activeTab) {
            updateAddressBar();
            updateNavButtons();
            progress.setVisibility(View.GONE);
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
                    tab.title = getString(R.string.tab_title_start);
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
                if (url != null && (url.startsWith("http://") || url.startsWith("https://"))) {
                    if (settings.rememberHistory()) data.addHistory(tab.title, url);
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
            }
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

    // --------------------------------------------------------------- Sidebar

    private Drawable drawableForApp(PinnedApp app) {
        if (app.iconKey != null && !app.iconKey.isEmpty()) {
            int resId = getResources().getIdentifier(app.iconKey, "drawable", getPackageName());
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

    private void rebuildSidebar() {
        if (sidebar == null) return;
        sidebar.removeAllViews();
        View scrollParent = sidebar.getParent() instanceof ScrollView ? (View) sidebar.getParent() : sidebar;
        if (!settings.showSidebar()) {
            scrollParent.setVisibility(View.GONE);
            return;
        }
        scrollParent.setVisibility(View.VISIBLE);
        int muted = themes.muted(settings.theme());
        int hover = themes.hover(settings.theme());
        int accent = themes.accent(settings.theme());
        int text = themes.text(settings.theme());
        for (PinnedApp app : data.pinnedApps()) {
            if (!app.enabled) continue;
            ImageButton btn = new ImageButton(this);
            btn.setScaleType(ImageView.ScaleType.FIT_CENTER);
            btn.setPadding(dp(7), dp(7), dp(7), dp(7));
            btn.setImageDrawable(drawableForApp(app));
            btn.setContentDescription(app.name);
            boolean selected = app.id.equals(openPanelAppId) && panelOverlay.getVisibility() == View.VISIBLE;
            btn.setBackground(ThemeManager.rounded(selected ? hover : Color.TRANSPARENT, dp(14), selected ? dp(1) : 0, accent));
            btn.setOnClickListener(v -> togglePanel(app));
            btn.setOnLongClickListener(v -> {
                showRemoveSidebarDialog(app);
                return true;
            });
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(44), dp(44));
            lp.setMargins(0, dp(2), 0, dp(2));
            sidebar.addView(btn, lp);
        }
        TextView add = new TextView(this);
        add.setText("+");
        add.setTextSize(TypedValue.COMPLEX_UNIT_SP, 24f);
        add.setGravity(Gravity.CENTER);
        add.setTextColor(muted);
        add.setContentDescription(getString(R.string.sidebar_add_title));
        add.setBackground(ThemeManager.rounded(Color.TRANSPARENT, dp(14), 0, 0));
        add.setOnClickListener(v -> showAddSidebarDialog(activeTab != null && !activeTab.isStart ? activeTab.title : "", activeTab != null && !activeTab.isStart ? activeTab.url : ""));
        add.setOnLongClickListener(v -> { toast(getString(R.string.sidebar_add_hint)); return true; });
        LinearLayout.LayoutParams alp = new LinearLayout.LayoutParams(dp(42), dp(42));
        alp.setMargins(0, dp(2), 0, dp(2));
        sidebar.addView(add, alp);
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
            configureNewWebView(wv, true, app.id, null, panel);
            panels.put(app.id, panel);
        }
        panelWebContainer.removeAllViews();
        if (panel.webView.getParent() instanceof ViewGroup) {
            ((ViewGroup) panel.webView.getParent()).removeView(panel.webView);
        }
        panelWebContainer.addView(panel.webView, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        panelTitle.setText(panel.app.name);
        panelIcon.setImageDrawable(drawableForApp(panel.app));
        panelOverlay.animate().cancel();
        panelOverlay.setVisibility(View.VISIBLE);
        panelOverlay.setAlpha(0f);
        panelOverlay.animate().alpha(1f).setDuration(140).start();
        openPanelAppId = app.id;
        positionPanel();
        rebuildSidebar();
        if (!panel.loaded) {
            panel.loaded = true;
            loadUrlWithHeaders(panel.webView, panel.app.url);
        }
    }

    private void positionPanel() {
        if (panelOverlay == null || contentFrame == null) return;
        int width = contentFrame.getWidth();
        if (width <= 0) return;
        int panelWidth = Math.min(dp(392), Math.max(dp(230), width - dp(62)));
        ViewGroup.LayoutParams lp = panelOverlay.getLayoutParams();
        if (lp.width != panelWidth) {
            lp.width = panelWidth;
            panelOverlay.setLayoutParams(lp);
        }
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
            boolean ok = data.addPinnedApp(n, u, "");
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
        String title = activeTab.title == null || activeTab.title.trim().isEmpty() ? UrlHelper.hostOf(activeTab.url) : activeTab.title;
        boolean added = data.addBookmark(title, activeTab.url);
        toast(getString(added ? R.string.toast_bookmark_added : R.string.toast_bookmark_exists));
        if (added) refreshStartPages();
    }

    private void openLinkInActiveTab(String url) {
        if (url == null || url.isEmpty()) return;
        if (activeTab == null) createTab(url, true);
        else navigate(activeTab, url);
    }

    private void showBookmarksDialog() {
        List<LinkItem> items = data.bookmarks();
        if (items.isEmpty()) {
            new AlertDialog.Builder(this).setTitle(R.string.dialog_bookmarks_title)
                    .setMessage(R.string.dialog_none)
                    .setPositiveButton(R.string.common_ok, null).show();
            return;
        }
        String[] labels = new String[items.size()];
        for (int i = 0; i < items.size(); i++) {
            LinkItem it = items.get(i);
            labels[i] = (it.title == null || it.title.isEmpty() ? UrlHelper.hostOf(it.url) : it.title) + "\n" + it.url;
        }
        AlertDialog.Builder b = new AlertDialog.Builder(this)
                .setTitle(R.string.dialog_bookmarks_title)
                .setItems(labels, (d, which) -> openLinkInActiveTab(items.get(which).url))
                .setPositiveButton(R.string.common_ok, null);
        b.show();
    }

    private void showHistoryDialog() {
        List<LinkItem> items = data.history();
        if (items.isEmpty()) {
            new AlertDialog.Builder(this).setTitle(R.string.dialog_history_title)
                    .setMessage(R.string.dialog_none)
                    .setPositiveButton(R.string.common_ok, null).show();
            return;
        }
        String[] labels = new String[items.size()];
        for (int i = 0; i < items.size(); i++) {
            LinkItem it = items.get(i);
            labels[i] = (it.title == null || it.title.isEmpty() ? UrlHelper.hostOf(it.url) : it.title) + "\n" + it.url;
        }
        new AlertDialog.Builder(this)
                .setTitle(R.string.dialog_history_title)
                .setItems(labels, (d, which) -> openLinkInActiveTab(items.get(which).url))
                .setNeutralButton(R.string.dialog_clear_history, (d, w) -> data.clearHistory())
                .setPositiveButton(R.string.common_ok, null)
                .show();
    }

    private void showMenu() {
        PopupMenu popup = new PopupMenu(this, btnMenu);
        Menu menu = popup.getMenu();
        menu.add(0, MENU_BLOCKED, 0, getString(R.string.toast_blocked_count, blockedCount.get())).setEnabled(false);
        menu.add(0, MENU_NEW_TAB, 1, R.string.menu_new_tab);
        menu.add(0, MENU_HOME, 2, R.string.menu_home);
        menu.add(0, MENU_ADD_BOOKMARK, 3, R.string.menu_add_bookmark);
        menu.add(0, MENU_BOOKMARKS, 4, R.string.menu_bookmarks);
        menu.add(0, MENU_HISTORY, 5, R.string.menu_history);
        menu.add(0, MENU_ADD_SIDEBAR, 6, R.string.menu_add_sidebar);
        menu.add(0, MENU_SHARE, 7, R.string.menu_share);
        menu.add(0, MENU_SETTINGS, 8, R.string.menu_settings);
        popup.setOnMenuItemClickListener(this::onMenuItemClick);
        popup.show();
    }

    private boolean onMenuItemClick(MenuItem item) {
        switch (item.getItemId()) {
            case MENU_NEW_TAB:
                openNewTabFromSettings();
                return true;
            case MENU_HOME:
                if (activeTab != null) navigate(activeTab, settings.homeUrl());
                return true;
            case MENU_ADD_BOOKMARK:
                showAddBookmark();
                return true;
            case MENU_BOOKMARKS:
                showBookmarksDialog();
                return true;
            case MENU_HISTORY:
                showHistoryDialog();
                return true;
            case MENU_ADD_SIDEBAR:
                showAddSidebarDialog(
                        activeTab != null && !activeTab.isStart ? (activeTab.title == null ? UrlHelper.hostOf(activeTab.url) : activeTab.title) : "",
                        activeTab != null && !activeTab.isStart ? activeTab.url : "");
                return true;
            case MENU_SHARE:
                if (activeTab != null && !activeTab.isStart && activeTab.url != null) {
                    Intent send = new Intent(Intent.ACTION_SEND);
                    send.setType("text/plain");
                    send.putExtra(Intent.EXTRA_TEXT, activeTab.url);
                    startActivity(Intent.createChooser(send, getString(R.string.menu_share)));
                }
                return true;
            case MENU_SETTINGS:
                showSettingsDialog();
                return true;
            default:
                return false;
        }
    }

    private void handleIntent(Intent intent) {
        if (intent == null) return;
        Uri uri = intent.getData();
        if (uri == null) return;
        String url = uri.toString();
        if (lastIntentUrl != null && lastIntentUrl.equals(url)) return;
        if (!UrlHelper.isHttpUrl(url)) return;
        lastIntentUrl = url;
        Tab t = createTab(url, true);
        if (t != null) activateTab(tabs.indexOf(t));
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleIntent(intent);
    }

    // -------------------------------------------------------------- Settings

    private interface CheckSupplier { boolean get(); }
    private interface BoolSetter { void set(boolean v); }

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
        int bg = themes.bg(themeId);
        int surface = themes.surface(themeId);
        int card = themes.card(themeId);
        int hover = themes.hover(themeId);
        int border = themes.border(themeId);
        int text = themes.text(themeId);
        int muted = themes.muted(themeId);
        int accent = themes.accent(themeId);
        int onAccent = themes.onAccent(themeId);
        int onBg = themes.text(themeId);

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
    protected void onPause() {
        saveSession();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        if (isFinishing()) {
            if (settings.clearCookiesOnExit()) clearCookiesOnExit();
            if (settings.clearCacheOnExit()) clearCacheOnExit();
            if (!settings.restoreTabs()) data.clearSession();
        }
        super.onDestroy();
    }
}
