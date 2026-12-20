package com.gloom.browser;

import android.content.Context;
import android.content.SharedPreferences;

/** Persistent browser settings (backward-compatible defaults for missing keys). */
final class Settings {
    private static final String PREFS = "gloom_settings";
    private final SharedPreferences prefs;

    Settings(Context context) {
        Context app = context.getApplicationContext();
        if (app == null) app = context;
        prefs = app.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    String getString(String key, String def) {
        String v = prefs.getString(key, null);
        return v == null ? def : v;
    }

    void putString(String key, String value) {
        prefs.edit().putString(key, value == null ? "" : value).apply();
    }

    boolean getBool(String key, boolean def) {
        return prefs.getBoolean(key, def);
    }

    void putBool(String key, boolean value) {
        prefs.edit().putBoolean(key, value).apply();
    }

    String theme() { return getString("theme", "dark"); }
    void setTheme(String v) { putString("theme", v); }

    String language() { return getString("language", "system"); }
    void setLanguage(String v) { putString("language", v); }

    boolean showSidebar() { return getBool("show_sidebar", true); }
    void setShowSidebar(boolean v) { putBool("show_sidebar", v); }

    String engine() { return getString("search_engine", "duckduckgo"); }
    void setEngine(String v) { putString("search_engine", v); }

    String customSearchUrl() { return getString("custom_search_url", ""); }
    void setCustomSearchUrl(String v) { putString("custom_search_url", v); }

    String homeUrl() { return getString("home_url", "https://duckduckgo.com/"); }
    void setHomeUrl(String v) { putString("home_url", v); }

    String newTabMode() { return getString("new_tab_mode", "start"); }
    void setNewTabMode(String v) { putString("new_tab_mode", v); }

    boolean restoreTabs() { return getBool("restore_tabs", true); }
    void setRestoreTabs(boolean v) { putBool("restore_tabs", v); }

    boolean confirmClose() { return getBool("confirm_close", false); }
    void setConfirmClose(boolean v) { putBool("confirm_close", v); }

    boolean javascript() { return getBool("javascript", true); }
    void setJavascript(boolean v) { putBool("javascript", v); }

    boolean images() { return getBool("images", true); }
    void setImages(boolean v) { putBool("images", v); }

    boolean autoplay() { return getBool("autoplay", false); }
    void setAutoplay(boolean v) { putBool("autoplay", v); }

    boolean domStorage() { return getBool("dom_storage", true); }
    void setDomStorage(boolean v) { putBool("dom_storage", v); }

    boolean forceDark() { return getBool("force_dark", false); }
    void setForceDark(boolean v) { putBool("force_dark", v); }

    boolean adblock() { return getBool("adblock", true); }
    void setAdblock(boolean v) { putBool("adblock", v); }

    boolean cosmetic() { return getBool("cosmetic", true); }
    void setCosmetic(boolean v) { putBool("cosmetic", v); }

    boolean dnt() { return getBool("send_dnt", false); }
    void setDnt(boolean v) { putBool("send_dnt", v); }

    boolean gpc() { return getBool("send_gpc", false); }
    void setGpc(boolean v) { putBool("send_gpc", v); }

    boolean rememberHistory() { return getBool("remember_history", true); }
    void setRememberHistory(boolean v) { putBool("remember_history", v); }

    boolean clearCookiesOnExit() { return getBool("clear_cookies_on_exit", false); }
    void setClearCookiesOnExit(boolean v) { putBool("clear_cookies_on_exit", v); }

    boolean clearCacheOnExit() { return getBool("clear_cache_on_exit", false); }
    void setClearCacheOnExit(boolean v) { putBool("clear_cache_on_exit", v); }

    boolean newtabMascot() { return getBool("newtab_mascot", true); }
    void setNewtabMascot(boolean v) { putBool("newtab_mascot", v); }

    boolean newtabTiles() { return getBool("newtab_tiles", true); }
    void setNewtabTiles(boolean v) { putBool("newtab_tiles", v); }

    boolean newtabBookmarks() { return getBool("newtab_bookmarks", true); }
    void setNewtabBookmarks(boolean v) { putBool("newtab_bookmarks", v); }

    boolean newtabHomeLink() { return getBool("newtab_home_link", true); }
    void setNewtabHomeLink(boolean v) { putBool("newtab_home_link", v); }

    boolean newtabClock() { return getBool("newtab_clock", true); }
    void setNewtabClock(boolean v) { putBool("newtab_clock", v); }

    boolean newtabSearch() { return getBool("newtab_search", true); }
    void setNewtabSearch(boolean v) { putBool("newtab_search", v); }
}
