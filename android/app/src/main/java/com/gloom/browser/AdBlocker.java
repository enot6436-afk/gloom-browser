package com.gloom.browser;

import java.util.Arrays;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;

/** Offline network + cosmetic ad/tracker filter list (no downloads, no telemetry). */
final class AdBlocker {
    private static final Set<String> BLOCKED_HOSTS = new HashSet<>(Arrays.asList(
            "doubleclick.net", "googlesyndication.com", "googleadservices.com",
            "adservice.google.com", "adnxs.com", "criteo.com", "criteo.net",
            "taboola.com", "outbrain.com", "scorecardresearch.com", "quantserve.com",
            "adsafeprotected.com", "moatads.com", "amazon-adsystem.com", "pubmatic.com",
            "rubiconproject.com", "openx.net", "casalemedia.com", "adroll.com",
            "an.yandex.ru", "adfox.ru", "ads.youtube.com", "pagead2.googlesyndication.com",
            "google-analytics.com", "mc.yandex.ru", "ads-twitter.com", "ads.linkedin.com"
    ));

    private static final String[] BLOCKED_PATH_PARTS = {
            "/pagead/", "/adserver", "/ad_break", "/doubleclick/"
    };

    private static final String COSMETIC_SELECTORS =
            "ins.adsbygoogle,.adsbygoogle,#player-ads,.ytp-ad-overlay-container," +
            ".ytd-display-ad-renderer,.ytp-ad-image-overlay,.video-ads,.ad-container," +
            "[id^=\"google_ads_iframe\"],[id*=\"div-gpt-ad\"]";

    private AdBlocker() {}

    static boolean shouldBlock(String url) {
        if (url == null) return false;
        String lower = url.toLowerCase(Locale.ROOT);
        if (!(lower.startsWith("http://") || lower.startsWith("https://"))) return false;
        String host = UrlHelper.hostOf(lower);
        if (host.isEmpty()) return false;
        for (String blocked : BLOCKED_HOSTS) {
            if (host.equals(blocked) || host.endsWith("." + blocked)) return true;
        }
        for (String part : BLOCKED_PATH_PARTS) {
            if (lower.contains(part)) return true;
        }
        return false;
    }

    static String cosmeticJs() {
        return "(function(){try{var s=document.getElementById('gloom-cosmetic');" +
                "if(!s){s=document.createElement('style');s.id='gloom-cosmetic';" +
                "(document.head||document.documentElement).appendChild(s);}" +
                "s.textContent='" + COSMETIC_SELECTORS + "{display:none!important;visibility:hidden!important;}';" +
                "}catch(e){}})();";
    }
}
