package com.gloom.browser;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.view.View;
import android.view.Window;
import android.view.WindowInsetsController;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Loads the same 11 built-in themes bundled with desktop Gloom. */
final class ThemeManager {
    static final class Theme {
        final String id;
        final Map<String, String> palette = new HashMap<>();
        final Map<String, String> tokens = new HashMap<>();

        Theme(String id) { this.id = id; }
    }

    private final Map<String, Theme> themes = new LinkedHashMap<>();
    private final List<Theme> ordered = new ArrayList<>();

    ThemeManager(Activity activity) {
        try (InputStream in = activity.getAssets().open("themes.json")) {
            BufferedReader reader = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder();
            String line;
            while ((line = reader.readLine()) != null) sb.append(line);
            JSONArray arr = new JSONArray(sb.toString());
            for (int i = 0; i < arr.length(); i++) {
                JSONObject obj = arr.getJSONObject(i);
                Theme t = new Theme(obj.getString("id"));
                JSONObject pal = obj.optJSONObject("palette");
                if (pal != null) {
                    for (java.util.Iterator<String> it = pal.keys(); it.hasNext(); ) {
                        String k = it.next();
                        t.palette.put(k, pal.optString(k));
                    }
                }
                JSONObject tok = obj.optJSONObject("tokens");
                if (tok != null) {
                    for (java.util.Iterator<String> it = tok.keys(); it.hasNext(); ) {
                        String k = it.next();
                        t.tokens.put(k, tok.optString(k));
                    }
                }
                themes.put(t.id, t);
                ordered.add(t);
            }
        } catch (Exception ignored) {
            // Fall through to the hard-coded dark fallback below.
        }
        if (themes.isEmpty()) {
            Theme t = new Theme("dark");
            t.palette.put("window", "#0a0a0f");
            t.palette.put("window_text", "#f2f2f7");
            t.palette.put("base", "#0e0e15");
            t.palette.put("text", "#f2f2f7");
            t.palette.put("button", "#15151f");
            t.palette.put("highlight", "#ff2d55");
            t.palette.put("link", "#ff5c7c");
            t.tokens.putAll(t.palette);
            t.tokens.put("surface", "#101017");
            t.tokens.put("card", "#15151f");
            t.tokens.put("hover", "#1d1d2b");
            t.tokens.put("border", "#252534");
            t.tokens.put("border2", "#35354a");
            t.tokens.put("muted", "#8c8ca3");
            t.tokens.put("accent", "#ff2d55");
            t.tokens.put("accent2", "#ff7a3d");
            t.tokens.put("dim", "#3a1220");
            t.tokens.put("soft", "#22101a");
            t.tokens.put("on_accent", "#ffffff");
            t.tokens.put("link", "#ff5c7c");
            themes.put("dark", t);
            ordered.add(t);
        }
    }

    List<Theme> themes() { return ordered; }

    Theme get(String id) {
        Theme t = themes.get(id);
        if (t == null) t = themes.get("dark");
        if (t == null) t = ordered.get(0);
        return t;
    }

    int color(String themeId, String token, int fallback) {
        Theme t = get(themeId);
        String value = t.tokens.get(token);
        if (value == null) value = t.palette.get(token);
        if (value == null) return fallback;
        try {
            return Color.parseColor(value);
        } catch (Exception e) {
            return fallback;
        }
    }

    int bg(String themeId) { return color(themeId, "bg", 0xff0a0a0f); }
    int surface(String themeId) { return color(themeId, "surface", 0xff101017); }
    int card(String themeId) { return color(themeId, "card", 0xff15151f); }
    int hover(String themeId) { return color(themeId, "hover", 0xff1d1d2b); }
    int border(String themeId) { return color(themeId, "border", 0xff252534); }
    int text(String themeId) { return color(themeId, "text", 0xfff2f2f7); }
    int muted(String themeId) { return color(themeId, "muted", 0xff8c8ca3); }
    int accent(String themeId) { return color(themeId, "accent", 0xffff2d55); }
    int accent2(String themeId) { return color(themeId, "accent2", 0xffff7a3d); }
    int onAccent(String themeId) { return color(themeId, "on_accent", 0xffffffff); }

    static int withAlpha(int color, int alpha) {
        return Color.argb(alpha, Color.red(color), Color.green(color), Color.blue(color));
    }

    static GradientDrawable rounded(int fill, float radius, int strokeWidth, int strokeColor) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(fill);
        d.setCornerRadius(radius);
        if (strokeWidth > 0) d.setStroke(strokeWidth, strokeColor);
        return d;
    }

    static GradientDrawable roundedCorners(int fill, float tl, float tr, float br, float bl,
                                            int strokeWidth, int strokeColor) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(fill);
        d.setCornerRadii(new float[]{tl, tl, tr, tr, br, br, bl, bl});
        if (strokeWidth > 0) d.setStroke(strokeWidth, strokeColor);
        return d;
    }

    static boolean isLight(int color) {
        double lum = (0.299 * Color.red(color) + 0.587 * Color.green(color) + 0.114 * Color.blue(color)) / 255.0;
        return lum > 0.56;
    }

    @SuppressWarnings("deprecation")
    void applyWindow(Activity activity, String themeId) {
        Window window = activity.getWindow();
        int bg = bg(themeId);
        boolean light = isLight(bg);
        window.setBackgroundDrawable(new ColorDrawable(bg));
        if (Build.VERSION.SDK_INT >= 30) {
            // Edge-to-edge (enforced for targetSdk 35+): system bars are transparent and
            // reveal the root view's theme background; only icon contrast needs updating.
            window.setStatusBarColor(Color.TRANSPARENT);
            window.setNavigationBarColor(Color.TRANSPARENT);
            WindowInsetsController controller = window.getInsetsController();
            if (controller != null) {
                int mask = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                        | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
                controller.setSystemBarsAppearance(light ? mask : 0, mask);
            }
        } else {
            window.setStatusBarColor(bg);
            window.setNavigationBarColor(bg);
            View decor = window.getDecorView();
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
}
