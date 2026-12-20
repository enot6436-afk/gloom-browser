package com.gloom.browser;

import org.json.JSONObject;

final class PinnedApp {
    String id;
    String name;
    String url;
    String iconKey;
    boolean enabled = true;

    PinnedApp() {}

    PinnedApp(String id, String name, String url, String iconKey) {
        this.id = id;
        this.name = name;
        this.url = url;
        this.iconKey = iconKey;
    }

    JSONObject toJson() {
        JSONObject o = new JSONObject();
        try {
            o.put("id", id);
            o.put("name", name);
            o.put("url", url);
            o.put("icon", iconKey == null ? "" : iconKey);
            o.put("enabled", enabled);
        } catch (Exception ignored) {}
        return o;
    }

    static PinnedApp fromJson(JSONObject o) {
        PinnedApp a = new PinnedApp();
        a.id = o.optString("id", "");
        a.name = o.optString("name", "");
        a.url = o.optString("url", "");
        String icon = o.optString("icon", "");
        a.iconKey = icon.equals("brand:") ? "" : icon.replace("brand:", "");
        a.enabled = o.optBoolean("enabled", true);
        return a;
    }
}
