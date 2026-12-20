package com.gloom.browser;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** JSON persistence for pinned sidebar apps, bookmarks, history and session tabs. */
final class BrowserData {
    private static final String PREFS = "gloom_data";
    private final SharedPreferences prefs;

    static final class Session {
        final List<String> urls = new ArrayList<>();
        int active = 0;
    }

    BrowserData(Context context) {
        Context app = context.getApplicationContext();
        if (app == null) app = context;
        prefs = app.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    private JSONArray readArray(String key) {
        String raw = prefs.getString(key, "[]");
        try {
            return new JSONArray(raw == null ? "[]" : raw);
        } catch (Exception e) {
            return new JSONArray();
        }
    }

    private void writeArray(String key, JSONArray arr) {
        prefs.edit().putString(key, arr.toString()).apply();
    }

    List<PinnedApp> pinnedApps() {
        List<PinnedApp> list = new ArrayList<>();
        if (!prefs.contains("pinned_apps")) {
            list = defaultPinnedApps();
            savePinnedApps(list);
            return list;
        }
        JSONArray arr = readArray("pinned_apps");
        for (int i = 0; i < arr.length(); i++) {
            JSONObject o = arr.optJSONObject(i);
            if (o == null) continue;
            PinnedApp a = PinnedApp.fromJson(o);
            if (!a.id.isEmpty() && !a.url.isEmpty() && !a.name.isEmpty()) list.add(a);
        }
        return list;
    }

    static List<PinnedApp> defaultPinnedApps() {
        List<PinnedApp> list = new ArrayList<>();
        list.add(new PinnedApp("youtube", "YouTube", "https://m.youtube.com/", "youtube"));
        list.add(new PinnedApp("telegram", "Telegram", "https://web.telegram.org/", "telegram"));
        list.add(new PinnedApp("whatsapp", "WhatsApp", "https://web.whatsapp.com/", "whatsapp"));
        list.add(new PinnedApp("tiktok", "TikTok", "https://www.tiktok.com/", "tiktok"));
        list.add(new PinnedApp("instagram", "Instagram", "https://www.instagram.com/", "instagram"));
        list.add(new PinnedApp("discord", "Discord", "https://discord.com/app", "discord"));
        list.add(new PinnedApp("spotify", "Spotify", "https://open.spotify.com/", "spotify"));
        list.add(new PinnedApp("twitch", "Twitch", "https://www.twitch.tv/", "twitch"));
        return list;
    }

    void savePinnedApps(List<PinnedApp> apps) {
        JSONArray arr = new JSONArray();
        for (PinnedApp a : apps) arr.put(a.toJson());
        writeArray("pinned_apps", arr);
    }

    boolean addPinnedApp(String name, String url, String iconKey) {
        String cleanUrl = url == null ? "" : url.trim();
        String cleanName = name == null ? "" : name.trim();
        if (cleanName.isEmpty() || !UrlHelper.isHttpUrl(cleanUrl)) return false;
        List<PinnedApp> list = pinnedApps();
        for (PinnedApp a : list) {
            if (a.url.equalsIgnoreCase(cleanUrl)) return false;
        }
        String id = cleanName.toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9]+", "-");
        if (id.isEmpty()) id = "app";
        String base = id;
        int n = 2;
        boolean exists;
        do {
            exists = false;
            for (PinnedApp a : list) if (a.id.equals(id)) { exists = true; break; }
            if (exists) id = base + "-" + (n++);
        } while (exists);
        list.add(new PinnedApp(id, cleanName, cleanUrl, iconKey == null ? "" : iconKey));
        savePinnedApps(list);
        return true;
    }

    void removePinnedApp(String id) {
        List<PinnedApp> list = pinnedApps();
        List<PinnedApp> out = new ArrayList<>();
        for (PinnedApp a : list) if (!a.id.equals(id)) out.add(a);
        savePinnedApps(out);
    }

    List<LinkItem> bookmarks() {
        List<LinkItem> list = new ArrayList<>();
        JSONArray arr = readArray("bookmarks");
        for (int i = 0; i < arr.length(); i++) {
            JSONObject o = arr.optJSONObject(i);
            if (o == null) continue;
            LinkItem l = LinkItem.fromJson(o);
            if (!l.url.isEmpty()) list.add(l);
        }
        return list;
    }

    boolean hasBookmark(String url) {
        for (LinkItem l : bookmarks()) if (l.url.equals(url)) return true;
        return false;
    }

    boolean addBookmark(String title, String url) {
        if (url == null || !UrlHelper.isHttpUrl(url)) return false;
        if (hasBookmark(url)) return false;
        JSONArray arr = readArray("bookmarks");
        LinkItem item = new LinkItem(title == null || title.trim().isEmpty() ? UrlHelper.hostOf(url) : title.trim(), url);
        arr.put(item.toJson());
        writeArray("bookmarks", arr);
        return true;
    }

    void removeBookmark(String url) {
        JSONArray arr = readArray("bookmarks");
        JSONArray out = new JSONArray();
        for (int i = 0; i < arr.length(); i++) {
            JSONObject o = arr.optJSONObject(i);
            if (o != null && !url.equals(o.optString("url"))) out.put(o);
        }
        writeArray("bookmarks", out);
    }

    List<LinkItem> history() {
        List<LinkItem> list = new ArrayList<>();
        JSONArray arr = readArray("history");
        for (int i = 0; i < arr.length(); i++) {
            JSONObject o = arr.optJSONObject(i);
            if (o == null) continue;
            LinkItem l = LinkItem.fromJson(o);
            if (!l.url.isEmpty()) list.add(l);
        }
        return list;
    }

    void addHistory(String title, String url) {
        if (url == null || !UrlHelper.isHttpUrl(url)) return;
        JSONArray arr = readArray("history");
        JSONArray out = new JSONArray();
        LinkItem item = new LinkItem(title == null || title.trim().isEmpty() ? UrlHelper.hostOf(url) : title.trim(), url);
        // Most recent first; skip consecutive duplicate URL at head.
        boolean skipped = false;
        for (int i = 0; i < arr.length(); i++) {
            JSONObject o = arr.optJSONObject(i);
            if (o == null) continue;
            String u = o.optString("url");
            if (!skipped && url.equals(u)) { skipped = true; out.put(item.toJson()); continue; }
            if (url.equals(u)) continue;
            out.put(o);
            if (out.length() >= 300) break;
        }
        if (!skipped) {
            JSONArray shifted = new JSONArray();
            shifted.put(item.toJson());
            for (int i = 0; i < out.length() && shifted.length() < 300; i++) shifted.put(out.opt(i));
            out = shifted;
        }
        writeArray("history", out);
    }

    void removeHistory(String url) {
        JSONArray arr = readArray("history");
        JSONArray out = new JSONArray();
        for (int i = 0; i < arr.length(); i++) {
            JSONObject o = arr.optJSONObject(i);
            if (o != null && !url.equals(o.optString("url"))) out.put(o);
        }
        writeArray("history", out);
    }

    void clearHistory() {
        writeArray("history", new JSONArray());
    }

    void saveSession(List<String> urls, int active) {
        try {
            JSONObject o = new JSONObject();
            JSONArray arr = new JSONArray();
            for (String u : urls) arr.put(u == null ? "" : u);
            o.put("urls", arr);
            o.put("active", active);
            prefs.edit().putString("session", o.toString()).apply();
        } catch (Exception ignored) {}
    }

    Session loadSession() {
        Session s = new Session();
        try {
            JSONObject o = new JSONObject(prefs.getString("session", "{}"));
            JSONArray arr = o.optJSONArray("urls");
            if (arr != null) {
                for (int i = 0; i < arr.length(); i++) s.urls.add(arr.optString(i, ""));
            }
            s.active = o.optInt("active", 0);
        } catch (Exception ignored) {}
        return s;
    }

    void clearSession() {
        prefs.edit().remove("session").apply();
    }
}
