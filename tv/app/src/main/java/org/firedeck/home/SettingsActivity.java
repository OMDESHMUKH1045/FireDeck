package org.firedeck.home;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.StatFs;
import android.provider.Settings;
import android.view.Gravity;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import java.util.Locale;

/** Read-only facts and supported platform settings entry points. */
public final class SettingsActivity extends Activity {
    private LinearLayout body;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        ScrollView scroll = new ScrollView(this); scroll.setBackgroundColor(0xff121418); setContentView(scroll);
        body = new LinearLayout(this); body.setOrientation(LinearLayout.VERTICAL); body.setPadding(dp(30), dp(24), dp(30), dp(24)); scroll.addView(body);
        TextView title = text("FireDeck  ·  Settings", 30, 0xffff8935); body.addView(title); title.setOnClickListener(v -> finish());
        section("Network", "Open the system network panel", Settings.ACTION_WIFI_SETTINGS);
        section("Bluetooth", "Open the system Bluetooth panel", Settings.ACTION_BLUETOOTH_SETTINGS);
        section("Display", "Open system display settings", Settings.ACTION_DISPLAY_SETTINGS);
        section("Audio", "Open system sound settings", Settings.ACTION_SOUND_SETTINGS);
        section("Applications", "Open installed application settings", Settings.ACTION_APPLICATION_SETTINGS);
        StatFs fs = new StatFs(Environment.getDataDirectory().getPath());
        long total = fs.getTotalBytes() / (1024 * 1024); long free = fs.getAvailableBytes() / (1024 * 1024);
        fact("Storage", String.format(Locale.ROOT, "%d MiB available of %d MiB data storage", free, total));
        fact("System", "Android " + Build.VERSION.RELEASE + " · API " + Build.VERSION.SDK_INT + " · " + Build.MODEL + " · " + Build.SUPPORTED_ABIS[0]);
        section("Developer", "Open system developer settings where available", Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS);
        fact("FireDeck", "Home prototype 0.1 · Portable Android component");
    }
    private void fact(String heading, String detail) { TextView v = text(heading + "\n" + detail, 19, 0xffffffff); v.setPadding(dp(18), dp(12), dp(18), dp(12)); body.addView(v); }
    private void section(String heading, String detail, String action) {
        TextView v = text(heading + "   ›\n" + detail, 19, 0xffffffff);
        v.setPadding(dp(18), dp(12), dp(18), dp(12)); v.setFocusable(true); v.setBackgroundColor(0xff22252b);
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, dp(82)); p.setMargins(0, dp(8), 0, 0); body.addView(v, p);
        v.setOnFocusChangeListener((view, focused) -> v.setBackgroundColor(focused ? 0xff9e5426 : 0xff22252b));
        v.setOnClickListener(view -> { try { startActivity(new Intent(action)); } catch (ActivityNotFoundException | SecurityException ex) { Toast.makeText(this, "Unavailable on this system", Toast.LENGTH_SHORT).show(); } });
    }
    private TextView text(String value, int size, int color) { TextView v = new TextView(this); v.setText(value); v.setTextSize(size); v.setTextColor(color); v.setGravity(Gravity.CENTER_VERTICAL); return v; }
    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
}
