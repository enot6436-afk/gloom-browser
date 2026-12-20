package com.gloom.browser;

import java.io.UnsupportedEncodingException;
import java.net.URLEncoder;
import java.util.Locale;

/** Address-bar normalization and search-engine templates (same engines as desktop). */
final class UrlHelper {
    static final String[] ENGINE_IDS = {"duckduckgo", "google", "bing", "yandex", "startpage", "custom"};

    private UrlHelper() {}

    static String templateFor(String engine, String customTemplate) {
        switch (engine == null ? "" : engine) {
            case "google": return "https://www.google.com/search?q={query}";
            case "bing": return "https://www.bing.com/search?q={query}";
            case "yandex": return "https://yandex.ru/search/?text={query}";
            case "startpage": return "https://www.startpage.com/sp/search?query={query}";
            case "custom":
                String custom = normalizeTemplate(customTemplate);
                if (!custom.isEmpty()) return custom;
                return "https://duckduckgo.com/?q={query}";
            case "duckduckgo":
            default:
                return "https://duckduckgo.com/?q={query}";
        }
    }

    static String normalizeTemplate(String value) {
        if (value == null) return "";
        String v = value.trim();
        if (v.isEmpty() || v.length() > 2048) return "";
        String lower = v.toLowerCase(Locale.ROOT);
        if (!(lower.startsWith("http://") || lower.startsWith("https://"))) return "";
        if (!v.contains("{query}")) return "";
        return v;
    }

    static boolean isHttpUrl(String value) {
        if (value == null) return false;
        String v = value.trim().toLowerCase(Locale.ROOT);
        return v.startsWith("http://") || v.startsWith("https://");
    }

    static boolean looksLikeHost(String raw) {
        String host = raw.trim().toLowerCase(Locale.ROOT);
        if (host.isEmpty() || host.contains(" ")) return false;
        if (host.equals("localhost") || host.startsWith("localhost:")) return true;
        int slash = host.indexOf('/');
        if (slash >= 0) host = host.substring(0, slash);
        int q = host.indexOf('?');
        if (q >= 0) host = host.substring(0, q);
        if (host.contains(":")) host = host.substring(0, host.lastIndexOf(':'));
        if (!host.contains(".")) return false;
        if (host.startsWith(".") || host.endsWith(".")) return false;
        for (String part : host.split("\\.")) if (part.isEmpty()) return false;
        return true;
    }

    static String normalize(String input, String engine, String customTemplate) {
        String raw = input == null ? "" : input.trim();
        if (raw.isEmpty()) return "https://duckduckgo.com/";
        String lower = raw.toLowerCase(Locale.ROOT);
        if (lower.startsWith("http://") || lower.startsWith("https://") || lower.startsWith("file://") || lower.startsWith("about:")) {
            return raw;
        }
        if (looksLikeHost(raw)) return "https://" + raw;
        String encoded;
        try {
            encoded = URLEncoder.encode(raw, "UTF-8").replace("+", "%20");
        } catch (UnsupportedEncodingException e) {
            encoded = raw.replace(" ", "%20");
        }
        return templateFor(engine, customTemplate).replace("{query}", encoded);
    }

    static String hostOf(String url) {
        try {
            android.net.Uri u = android.net.Uri.parse(url);
            String h = u.getHost();
            return h == null ? "" : h.toLowerCase(Locale.ROOT);
        } catch (Exception e) {
            return "";
        }
    }
}
