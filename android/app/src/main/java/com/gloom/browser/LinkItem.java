package com.gloom.browser;

import org.json.JSONObject;

final class LinkItem {
    String title;
    String url;
    long time;

    LinkItem() {}

    LinkItem(String title, String url) {
        this.title = title;
        this.url = url;
        this.time = System.currentTimeMillis();
    }

    JSONObject toJson() {
        JSONObject o = new JSONObject();
        try {
            o.put("title", title == null ? "" : title);
            o.put("url", url == null ? "" : url);
            o.put("time", time);
        } catch (Exception ignored) {}
        return o;
    }

    static LinkItem fromJson(JSONObject o) {
        LinkItem l = new LinkItem();
        l.title = o.optString("title", "");
        l.url = o.optString("url", "");
        l.time = o.optLong("time", 0);
        return l;
    }
}
