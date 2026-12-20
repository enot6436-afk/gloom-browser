package com.gloom.browser;

import android.content.Context;
import android.util.Base64;

import org.json.JSONObject;

import java.io.InputStream;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/** Builds the self-contained local Gloom Start / Incognito start page (no external assets/network). */
final class StartPage {
    private static final Map<String, String> URI_CACHE = new HashMap<>();

    private StartPage() {}

    private static String assetUri(Context ctx, String assetPath) {
        synchronized (URI_CACHE) {
            String cached = URI_CACHE.get(assetPath);
            if (cached != null) return cached;
        }
        try (InputStream in = ctx.getAssets().open(assetPath)) {
            byte[] buf = new byte[Math.max(1024, in.available())];
            int total = 0, n;
            while ((n = in.read(buf, total, buf.length - total)) > 0) {
                total += n;
                if (total == buf.length) {
                    byte[] bigger = new byte[buf.length * 2];
                    System.arraycopy(buf, 0, bigger, 0, total);
                    buf = bigger;
                }
            }
            String uri = "data:image/png;base64," + Base64.encodeToString(
                    total == buf.length ? buf : java.util.Arrays.copyOf(buf, total), Base64.NO_WRAP);
            synchronized (URI_CACHE) { URI_CACHE.put(assetPath, uri); }
            return uri;
        } catch (Exception e) {
            return assetPath;
        }
    }

    private static String esc(String value) {
        if (value == null) return "";
        return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                .replace("\"", "&quot;").replace("'", "&#39;");
    }

    private static String hex(int color) {
        return String.format(Locale.ROOT, "#%06x", color & 0xffffff);
    }

    private static String tile(Context ctx, String url, String name, String iconKey) {
        String image;
        if (iconKey != null && !iconKey.isEmpty()) {
            image = "<img src=\"" + assetUri(ctx, "brand/" + iconKey + ".png") + "\" alt=\"\">";
        } else {
            String letter = name == null || name.isEmpty() ? "?" : name.substring(0, 1).toUpperCase(Locale.ROOT);
            image = "<div class=\"mono\">" + esc(letter) + "</div>";
        }
        return "<button class=\"tile\" type=\"button\" data-open=\"" + esc(url) + "\">" +
                "<div class=\"tile-icon\">" + image + "</div>" +
                "<span class=\"tile-name\">" + esc(name) + "</span></button>";
    }

    static String build(Context ctx, Settings settings, ThemeManager themes,
                        List<PinnedApp> pinnedApps, List<LinkItem> bookmarks, boolean incognito) {
        String themeId = settings.theme();
        String bg = hex(themes.bg(themeId));
        String surface = hex(themes.surface(themeId));
        String card = hex(themes.card(themeId));
        String hover = hex(themes.hover(themeId));
        String border = hex(themes.border(themeId));
        String text = hex(themes.text(themeId));
        String muted = hex(themes.muted(themeId));
        String accent = incognito ? "#8b5cf6" : hex(themes.accent(themeId));
        String accent2 = incognito ? "#6366f1" : hex(themes.accent2(themeId));
        String onAccent = incognito ? "#ffffff" : hex(themes.onAccent(themeId));

        Locale locale = ctx.getResources().getConfiguration().getLocales().isEmpty()
                ? Locale.US : ctx.getResources().getConfiguration().getLocales().get(0);
        String langTag = locale.toLanguageTag();
        if (langTag == null || langTag.isEmpty()) langTag = "en-US";

        if (incognito) {
            return buildIncognito(ctx, bg, surface, card, hover, border, text, muted, accent, accent2, onAccent, locale);
        }

        String sHint = ctx.getString(R.string.start_search_hint);
        String sBtn = ctx.getString(R.string.start_search_button);
        String sHome = ctx.getString(R.string.start_home);
        String sPinned = ctx.getString(R.string.start_pinned);
        String sBookmarks = ctx.getString(R.string.start_bookmarks);
        String sFooter = ctx.getString(R.string.start_footer);
        String sGreeting = ctx.getString(R.string.start_greeting);

        StringBuilder tiles = new StringBuilder();
        if (settings.newtabTiles()) {
            for (PinnedApp app : pinnedApps) {
                if (!app.enabled) continue;
                tiles.append(tile(ctx, app.url, app.name, app.iconKey));
            }
        }
        if (tiles.length() == 0) tiles.append("<div class=\"empty\">").append(esc(sPinned)).append("</div>");

        StringBuilder bookmarksHtml = new StringBuilder();
        if (settings.newtabBookmarks()) {
            int count = 0;
            for (LinkItem b : bookmarks) {
                if (count++ >= 12) break;
                bookmarksHtml.append(tile(ctx, b.url, b.title, ""));
            }
        }
        if (bookmarksHtml.length() == 0) bookmarksHtml.append("<div class=\"empty\">").append(esc(sBookmarks)).append("</div>");

        StringBuilder html = new StringBuilder();
        html.append("<!DOCTYPE html><html lang=\"").append(esc(locale.getLanguage())).append("\"><head>")
                .append("<meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1, maximum-scale=1\">")
                .append("<title>Gloom Start</title><style>")
                .append(":root{--bg:").append(bg).append(";--surface:").append(surface).append(";--card:").append(card)
                .append(";--hover:").append(hover).append(";--border:").append(border).append(";--text:").append(text)
                .append(";--muted:").append(muted).append(";--accent:").append(accent).append(";--accent2:").append(accent2)
                .append(";--on-accent:").append(onAccent).append(";}")
                .append("*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}")
                .append("html,body{margin:0;min-height:100%;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;}")
                .append("body{background:radial-gradient(900px 420px at 15% -10%,color-mix(in srgb,var(--accent) 22%,transparent),transparent 70%),")
                .append("radial-gradient(700px 380px at 95% 10%,color-mix(in srgb,var(--accent2) 16%,transparent),transparent 70%),var(--bg);}")
                .append("main{max-width:760px;margin:0 auto;padding:34px 18px 26px;display:flex;flex-direction:column;align-items:center;}")
                .append(".brand{position:relative;width:132px;height:132px;margin:6px 0 12px;display:flex;align-items:center;justify-content:center;}")
                .append(".brand img{width:112px;height:112px;border-radius:26px;position:relative;z-index:2;filter:drop-shadow(0 12px 28px rgba(0,0,0,.45));animation:float 5.5s ease-in-out infinite;transition:transform .25s ease;}")
                .append(".brand img:active{transform:scale(.93)}")
                .append(".ring{position:absolute;inset:2px;border-radius:50%;border:1px dashed color-mix(in srgb,var(--accent) 55%,transparent);animation:spin 16s linear infinite;}")
                .append(".ring.r2{inset:-10px;border-style:solid;border-color:transparent;border-top-color:var(--accent2);opacity:.7;animation-duration:9s;animation-direction:reverse;}")
                .append(".glow{position:absolute;inset:8px;border-radius:50%;background:radial-gradient(circle,color-mix(in srgb,var(--accent) 45%,transparent),transparent 70%);filter:blur(12px);}")
                .append("@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-7px)}}")
                .append("@keyframes spin{to{transform:rotate(360deg)}}")
                .append("@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
                .append("h1{font-size:19px;margin:0 0 2px;font-weight:700;letter-spacing:.2px}")
                .append("#clock{color:var(--muted);font-size:13px;margin-bottom:16px;min-height:17px}")
                .append("form{width:100%;max-width:620px;display:flex;gap:8px;background:var(--surface);border:1px solid var(--border);border-radius:18px;padding:6px;box-shadow:0 10px 34px rgba(0,0,0,.25);}")
                .append("#q{flex:1;min-width:0;border:0;outline:0;background:transparent;color:var(--text);font-size:16px;padding:11px 12px;}")
                .append("#q::placeholder{color:var(--muted)}")
                .append("form button{border:0;border-radius:13px;padding:0 18px;font-size:14px;font-weight:700;color:var(--on-accent);background:linear-gradient(135deg,var(--accent),var(--accent2));}")
                .append(".chip{margin-top:12px;border:1px solid var(--border);background:var(--card);color:var(--text);border-radius:999px;padding:8px 16px;font-size:13px;}")
                .append(".section{width:100%;max-width:620px;margin-top:26px}")
                .append(".section h2{font-size:12px;letter-spacing:1.2px;text-transform:uppercase;color:var(--muted);margin:0 0 12px 4px;font-weight:700}")
                .append(".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(78px,1fr));gap:12px}")
                .append(".tile{display:flex;flex-direction:column;align-items:center;gap:7px;border:0;background:transparent;color:var(--text);padding:4px 2px;cursor:pointer;font:inherit;}")
                .append(".tile:active{transform:scale(.96)}")
                .append(".tile-icon{width:56px;height:56px;border-radius:17px;background:var(--card);border:1px solid var(--border);display:flex;align-items:center;justify-content:center;overflow:hidden;transition:background .15s,border-color .15s;}")
                .append(".tile:hover .tile-icon{background:var(--hover);border-color:var(--accent)}")
                .append(".tile-icon img{width:34px;height:34px;object-fit:contain}")
                .append(".mono{width:100%;height:100%;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:20px;color:var(--accent);}")
                .append(".tile-name{font-size:11px;max-width:76px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text)}")
                .append(".empty{color:var(--muted);font-size:13px;padding:8px 4px}")
                .append("footer{margin-top:36px;color:var(--muted);font-size:12px;opacity:.8;text-align:center}")
                .append("</style></head><body><main>")
                .append("<div class=\"brand\" id=\"brand\"><div class=\"glow\"></div><div class=\"ring\"></div><div class=\"ring r2\"></div>")
                .append("<img src=\"").append(assetUri(ctx, "gloom_icon.png")).append("\" alt=\"Gloom\"></div>")
                .append("<h1>").append(esc(sGreeting)).append("</h1>")
                .append("<div id=\"clock\"></div>");

        if (settings.newtabSearch()) {
            html.append("<form id=\"searchForm\" autocomplete=\"off\"><input id=\"q\" type=\"search\" inputmode=\"search\" placeholder=\"")
                    .append(esc(sHint)).append("\"><button type=\"submit\">").append(esc(sBtn)).append("</button></form>");
        }
        if (settings.newtabHomeLink()) {
            html.append("<button class=\"chip\" type=\"button\" data-action=\"home\">").append(esc(sHome)).append("</button>");
        }

        html.append("<section class=\"section\"><h2>").append(esc(sPinned)).append("</h2><div class=\"grid\">")
                .append(tiles).append("</div></section>");
        if (settings.newtabBookmarks()) {
            html.append("<section class=\"section\"><h2>").append(esc(sBookmarks)).append("</h2><div class=\"grid\">")
                    .append(bookmarksHtml).append("</div></section>");
        }
        html.append("<footer>").append(esc(sFooter)).append("</footer></main>")
                .append("<script>")
                .append("(function(){")
                .append("var locale=").append(JSONObject.quote(langTag)).append(";")
                .append("var clock=document.getElementById('clock');")
                .append("var brand=document.getElementById('brand');")
                .append("if(brand&&!(").append(settings.newtabMascot()).append("))brand.style.display='none';")
                .append("function tick(){if(!clock)return;var d=new Date();try{clock.textContent=d.toLocaleTimeString(locale,{hour:'2-digit',minute:'2-digit'})+'  ·  '+d.toLocaleDateString(locale,{weekday:'long',day:'numeric',month:'long'});}catch(e){clock.textContent=d.toLocaleString();}}")
                .append("if(").append(settings.newtabClock()).append("&&clock){tick();setInterval(tick,15000);}else if(clock){clock.style.display='none';}")
                .append("var form=document.getElementById('searchForm');")
                .append("if(form){form.addEventListener('submit',function(e){e.preventDefault();var q=document.getElementById('q');var v=(q&&q.value||'').trim();if(!v)return;location.href='gloom-action://search?q='+encodeURIComponent(v);});}")
                .append("document.querySelectorAll('[data-open]').forEach(function(el){el.addEventListener('click',function(e){e.preventDefault();var u=el.getAttribute('data-open');if(u)location.href='gloom-action://open?url='+encodeURIComponent(u);});});")
                .append("document.querySelectorAll('[data-action]').forEach(function(el){el.addEventListener('click',function(e){e.preventDefault();location.href='gloom-action://'+el.getAttribute('data-action');});});")
                .append("var img=document.querySelector('.brand img');")
                .append("if(img){img.addEventListener('click',function(){img.style.transform='scale(1.12)';setTimeout(function(){img.style.transform='';},260);});}")
                .append("})();")
                .append("</script></body></html>");
        return html.toString();
    }

    private static String buildIncognito(Context ctx, String bg, String surface, String card, String hover,
                                         String border, String text, String muted, String accent, String accent2,
                                         String onAccent, Locale locale) {
        String sHint = ctx.getString(R.string.address_hint_incognito);
        String sBtn = ctx.getString(R.string.start_search_button);
        String sTitle = ctx.getString(R.string.start_incognito_title);
        String sNote = ctx.getString(R.string.start_incognito_note);
        String sFooter = ctx.getString(R.string.start_footer);
        return "<!DOCTYPE html><html lang=\"" + esc(locale.getLanguage()) + "\"><head>" +
                "<meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1, maximum-scale=1\">" +
                "<title>Gloom Incognito</title><style>" +
                ":root{--bg:" + bg + ";--surface:" + surface + ";--card:" + card + ";--hover:" + hover +
                ";--border:" + border + ";--text:" + text + ";--muted:" + muted + ";--accent:" + accent +
                ";--accent2:" + accent2 + ";--on-accent:" + onAccent + ";}" +
                "*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}" +
                "html,body{margin:0;min-height:100%;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;}" +
                "body{background:radial-gradient(760px 420px at 50% -10%,color-mix(in srgb,var(--accent) 24%,transparent),transparent 70%)," +
                "radial-gradient(620px 380px at 85% 35%,color-mix(in srgb,var(--accent2) 14%,transparent),transparent 70%),var(--bg);}" +
                "main{max-width:620px;margin:0 auto;padding:52px 18px 26px;display:flex;flex-direction:column;align-items:center;}" +
                ".brand{position:relative;width:120px;height:120px;margin:6px 0 18px;display:flex;align-items:center;justify-content:center;}" +
                ".brand svg{width:88px;height:88px;position:relative;z-index:2;filter:drop-shadow(0 14px 30px rgba(99,102,241,.38));animation:float 5.5s ease-in-out infinite;transition:transform .25s ease;}" +
                ".brand svg:active{transform:scale(.93)}" +
                ".ring{position:absolute;inset:2px;border-radius:50%;border:1px dashed color-mix(in srgb,var(--accent) 55%,transparent);animation:spin 16s linear infinite;}" +
                ".glow{position:absolute;inset:10px;border-radius:50%;background:radial-gradient(circle,color-mix(in srgb,var(--accent) 48%,transparent),transparent 70%);filter:blur(14px);}" +
                "@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}" +
                "@keyframes spin{to{transform:rotate(360deg)}}" +
                "@media (prefers-reduced-motion:reduce){*{animation:none!important}}" +
                "h1{font-size:22px;margin:0 0 10px;font-weight:700;letter-spacing:.2px}" +
                ".private-note{max-width:440px;text-align:center;color:var(--muted);font-size:13.5px;line-height:1.55;margin:0 0 22px;padding:14px 16px;border:1px solid var(--border);background:var(--surface);border-radius:18px;}" +
                "form{width:100%;max-width:520px;display:flex;gap:8px;background:var(--surface);border:1px solid var(--border);border-radius:18px;padding:6px;box-shadow:0 10px 34px rgba(0,0,0,.25);}" +
                "#q{flex:1;min-width:0;border:0;outline:0;background:transparent;color:var(--text);font-size:16px;padding:11px 12px;}" +
                "#q::placeholder{color:var(--muted)}" +
                "form button{border:0;border-radius:13px;padding:0 18px;font-size:14px;font-weight:700;color:var(--on-accent);background:linear-gradient(135deg,var(--accent),var(--accent2));}" +
                "footer{margin-top:34px;color:var(--muted);font-size:12px;opacity:.8;text-align:center}" +
                "</style></head><body><main>" +
                "<div class=\"brand\" id=\"brand\"><div class=\"glow\"></div><div class=\"ring\"></div>" +
                "<svg viewBox=\"0 0 24 24\" xmlns=\"http://www.w3.org/2000/svg\" aria-hidden=\"true\">" +
                "<path fill=\"var(--accent)\" d=\"M7,4h10c1.2,0 2.1,1 2,2.2L18.4,12H5.6L5,6.2C4.9,5 5.8,4 7,4z\"/>" +
                "<path fill=\"var(--accent)\" d=\"M3,12h18v2H3z\"/>" +
                "<path fill=\"none\" stroke=\"var(--accent)\" stroke-width=\"1.9\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M4,16h6v2a2,2 0 0 1 -2,2H6a2,2 0 0 1 -2,-2z M20,16h-6v2a2,2 0 0 0 2,2h2a2,2 0 0 0 2,-2z M10,18h4\"/>" +
                "</svg></div>" +
                "<h1>" + esc(sTitle) + "</h1>" +
                "<div class=\"private-note\">" + esc(sNote) + "</div>" +
                "<form id=\"searchForm\" autocomplete=\"off\"><input id=\"q\" type=\"search\" inputmode=\"search\" placeholder=\"" +
                esc(sHint) + "\"><button type=\"submit\">" + esc(sBtn) + "</button></form>" +
                "<footer>" + esc(sFooter) + "</footer></main>" +
                "<script>(function(){" +
                "var form=document.getElementById('searchForm');" +
                "if(form){form.addEventListener('submit',function(e){e.preventDefault();var q=document.getElementById('q');var v=(q&&q.value||'').trim();if(!v)return;location.href='gloom-action://search?q='+encodeURIComponent(v);});}" +
                "var img=document.querySelector('.brand svg');" +
                "if(img){img.addEventListener('click',function(){img.style.transform='scale(1.12)';setTimeout(function(){img.style.transform='';},260);});}" +
                "})();</script></body></html>";
    }
}
