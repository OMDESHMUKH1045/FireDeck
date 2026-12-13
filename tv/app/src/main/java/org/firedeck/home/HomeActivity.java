package org.firedeck.home;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.BaseAdapter;
import android.widget.EditText;
import android.widget.GridView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Date;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

/** Portable TV HOME component. No privileged or proprietary platform APIs. */
public final class HomeActivity extends Activity {
    private static final int BG = Color.rgb(18, 20, 24);
    private static final int CARD = Color.rgb(34, 37, 43);
    private static final int ACCENT = Color.rgb(255, 137, 53);
    private final ArrayList<AppEntry> allApps = new ArrayList<>();
    private final ArrayList<AppEntry> visibleApps = new ArrayList<>();
    private GridView grid;
    private AppAdapter adapter;
    private EditText search;
    private TextView clock;
    private SharedPreferences prefs;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        prefs = getSharedPreferences("home", MODE_PRIVATE);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(28), dp(20), dp(28), dp(20));
        root.setBackgroundColor(BG);
        setContentView(root);

        LinearLayout header = new LinearLayout(this);
        header.setGravity(Gravity.CENTER_VERTICAL);
        root.addView(header, new LinearLayout.LayoutParams(-1, dp(68)));
        TextView title = label("◆  FireDeck", 30, ACCENT);
        title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        header.addView(title, new LinearLayout.LayoutParams(0, -2, 1));
        clock = label("", 20, Color.WHITE);
        header.addView(clock);
        TextView settings = label("  Settings  ", 19, Color.WHITE);
        settings.setGravity(Gravity.CENTER);
        settings.setFocusable(true);
        settings.setBackground(tile());
        settings.setOnClickListener(v -> startActivity(new Intent(this, SettingsActivity.class)));
        header.addView(settings, new LinearLayout.LayoutParams(dp(140), dp(48)));

        search = new EditText(this);
        search.setSingleLine(true);
        search.setTextColor(Color.WHITE);
        search.setHintTextColor(0xffaaaaaa);
        search.setHint("Search apps");
        search.setTextSize(18);
        search.setPadding(dp(18), 0, dp(18), 0);
        search.setBackground(tile());
        search.setOnKeyListener((v, key, event) -> {
            if (event.getAction() == KeyEvent.ACTION_DOWN && key == KeyEvent.KEYCODE_DPAD_UP) {
                settings.requestFocus();
                return true;
            }
            return false;
        });
        settings.setOnKeyListener((v, key, event) -> {
            if (event.getAction() == KeyEvent.ACTION_DOWN && key == KeyEvent.KEYCODE_DPAD_DOWN) {
                search.requestFocus();
                return true;
            }
            return false;
        });
        LinearLayout.LayoutParams searchParams = new LinearLayout.LayoutParams(-1, dp(50));
        searchParams.setMargins(0, dp(12), 0, dp(20));
        root.addView(search, searchParams);
        search.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            public void onTextChanged(CharSequence s, int start, int before, int count) { filter(s.toString()); }
            public void afterTextChanged(Editable e) {}
        });
        TextView heading = label("APPLICATIONS  ·  Press Menu to favourite", 17, 0xffaaaaaa);
        root.addView(heading);
        grid = new GridView(this);
        grid.setNumColumns(4);
        grid.setHorizontalSpacing(dp(12));
        grid.setVerticalSpacing(dp(12));
        grid.setPadding(0, dp(14), 0, 0);
        grid.setClipToPadding(false);
        grid.setSelector(android.R.color.transparent);
        adapter = new AppAdapter();
        grid.setAdapter(adapter);
        grid.setOnItemClickListener((parent, view, position, id) -> launch(visibleApps.get(position)));
        grid.setOnItemLongClickListener((parent, view, position, id) -> { toggleFavourite(visibleApps.get(position)); return true; });
        grid.setOnKeyListener((v, key, event) -> {
            if (event.getAction() == KeyEvent.ACTION_DOWN && key == KeyEvent.KEYCODE_MENU && grid.getSelectedItemPosition() >= 0) {
                toggleFavourite(visibleApps.get(grid.getSelectedItemPosition())); return true;
            }
            return false;
        });
        root.addView(grid, new LinearLayout.LayoutParams(-1, 0, 1));
        clock.setText(new SimpleDateFormat("HH:mm", Locale.getDefault()).format(new Date()));
        clock.postDelayed(new Runnable() { public void run() { clock.setText(new SimpleDateFormat("HH:mm", Locale.getDefault()).format(new Date())); clock.postDelayed(this, 60000); } }, 60000);
    }

    @Override protected void onResume() { super.onResume(); reload(); }

    @Override public boolean dispatchKeyEvent(KeyEvent event) {
        if (event.getAction() == KeyEvent.ACTION_DOWN && event.getKeyCode() == KeyEvent.KEYCODE_MENU) {
            View focused = getCurrentFocus();
            if (focused != null && focused.getTag() instanceof AppEntry) {
                toggleFavourite((AppEntry) focused.getTag());
                return true;
            }
        }
        return super.dispatchKeyEvent(event);
    }

    private void reload() {
        PackageManager pm = getPackageManager();
        Map<String, AppEntry> byPackage = new HashMap<>();
        for (String category : new String[] {Intent.CATEGORY_LEANBACK_LAUNCHER, Intent.CATEGORY_LAUNCHER}) {
            Intent query = new Intent(Intent.ACTION_MAIN).addCategory(category);
            for (ResolveInfo info : pm.queryIntentActivities(query, 0)) {
                if (info.activityInfo == null || info.activityInfo.packageName.equals(getPackageName())) continue;
                String pkg = info.activityInfo.packageName;
                if (!byPackage.containsKey(pkg)) byPackage.put(pkg, new AppEntry(pkg, info.loadLabel(pm).toString(), info.loadIcon(pm), new Intent(Intent.ACTION_MAIN).addCategory(category).setClassName(pkg, info.activityInfo.name)));
            }
        }
        allApps.clear(); allApps.addAll(byPackage.values());
        allApps.sort(Comparator.comparing((AppEntry a) -> !prefs.getBoolean("fav:" + a.pkg, false)).thenComparing(a -> a.name.toLowerCase(Locale.ROOT)));
        filter(search == null ? "" : search.getText().toString());
    }

    private void filter(String term) {
        visibleApps.clear();
        String needle = term.toLowerCase(Locale.ROOT);
        for (AppEntry app : allApps) if (app.name.toLowerCase(Locale.ROOT).contains(needle) || app.pkg.toLowerCase(Locale.ROOT).contains(needle)) visibleApps.add(app);
        if (adapter != null) adapter.notifyDataSetChanged();
    }

    private void toggleFavourite(AppEntry app) {
        boolean fav = !prefs.getBoolean("fav:" + app.pkg, false);
        prefs.edit().putBoolean("fav:" + app.pkg, fav).apply();
        Toast.makeText(this, fav ? "Added to favourites" : "Removed from favourites", Toast.LENGTH_SHORT).show();
        reload();
    }

    private void launch(AppEntry app) {
        try { startActivity(app.intent); }
        catch (Exception e) { Toast.makeText(this, "Unable to open " + app.name, Toast.LENGTH_SHORT).show(); }
    }

    private TextView label(String text, int size, int color) { TextView v = new TextView(this); v.setText(text); v.setTextSize(size); v.setTextColor(color); v.setGravity(Gravity.CENTER_VERTICAL); return v; }
    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private GradientDrawable tile() { GradientDrawable d = new GradientDrawable(); d.setColor(CARD); d.setCornerRadius(dp(12)); d.setStroke(dp(2), 0xff50545c); return d; }
    private static final class AppEntry { final String pkg, name; final Drawable icon; final Intent intent; AppEntry(String p, String n, Drawable i, Intent in) { pkg=p; name=n; icon=i; intent=in; } }
    private final class AppAdapter extends BaseAdapter {
        public int getCount() { return visibleApps.size(); }
        public Object getItem(int i) { return visibleApps.get(i); }
        public long getItemId(int i) { return i; }
        public View getView(int i, View old, ViewGroup parent) {
            AppEntry app = visibleApps.get(i);
            LinearLayout card = new LinearLayout(HomeActivity.this);
            card.setOrientation(LinearLayout.HORIZONTAL); card.setGravity(Gravity.CENTER_VERTICAL);
            card.setPadding(dp(12), 0, dp(12), 0); card.setBackground(tile());
            card.setFocusable(true); card.setContentDescription(app.name); card.setTag(app);
            android.widget.ImageView icon = new android.widget.ImageView(HomeActivity.this); icon.setImageDrawable(app.icon);
            card.addView(icon, new LinearLayout.LayoutParams(dp(42), dp(42)));
            TextView name = label((prefs.getBoolean("fav:" + app.pkg, false) ? "★ " : "") + app.name, 18, Color.WHITE);
            name.setSingleLine(true); name.setEllipsize(android.text.TextUtils.TruncateAt.END);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, -1, 1); lp.setMargins(dp(12), 0, 0, 0); card.addView(name, lp);
            card.setOnFocusChangeListener((v, focused) -> { GradientDrawable bg = tile(); if (focused) bg.setStroke(dp(3), ACCENT); card.setBackground(bg); });
            card.setOnClickListener(v -> launch(app)); card.setOnLongClickListener(v -> { toggleFavourite(app); return true; });
            card.setLayoutParams(new android.widget.AbsListView.LayoutParams(-1, dp(94)));
            return card;
        }
    }
}
