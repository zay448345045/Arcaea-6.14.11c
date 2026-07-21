package low.moe;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.text.SpannableStringBuilder;
import android.text.SpannableString;
import android.text.style.ForegroundColorSpan;
import android.text.method.LinkMovementMethod;
import android.text.util.Linkify;
import android.util.DisplayMetrics;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.regex.Pattern;

public class MoliLogOverlay {
    private static final String PREFS_NAME = "moli_mod";
    private static final String[] VERSION_LIST = {
        "3.12.6", "3.12.6c",
        "4.0.0", "4.0.256", "4.0.256c", "4.1.0", "4.1.0c",
        "5.0.0", "5.10.6", "5.10.6c",
        "6.0.0", "6.7.1", "6.7.1c",
        "6.14.11c", "6.15.0c"
    };
    private static WindowManager windowManager;
    private static LinearLayout expandedView;
    private static View collapsedView;
    private static FrameLayout rootFrame;
    private static ScrollView logScrollView;
    private static TextView logTextView;
    private static boolean isExpanded = false;
    private static int logCount = 0;
    private static Handler handler;
    private static WindowManager.LayoutParams layoutParams;
    private static float lastTouchX, lastTouchY;
    private static boolean isDragging = false;
    private static int initialX, initialY;
    private static float initialTouchX, initialTouchY;
    private static final int MAX_LINES = 500;
    private static java.util.ArrayList<String> pendingLogs = new java.util.ArrayList<String>();
    private static int currentPage = 1;
    private static ScrollView modScrollView;
    private static LinearLayout modPage;
    private static LinearLayout logPage;
    private static Button tabMod;
    private static Button tabLog;
    private static boolean billingBypass = false;
    private static boolean highFPSEnabled = false;
    private static boolean keepAwakeEnabled = false;
    private static boolean wallhackEnabled = false;
    private static Object purchaseHandlerInstance;
    private static boolean autoScroll = true;
    private static String spoofedDeviceId = null;
    private static String spoofedAppVersion = null;
    private static int versionIndex = 0;
    private static SharedPreferences prefs;
    private static String lastOAuthToken = null;
    private static Button btnBilling;
    private static Button btnHighFPS;
    private static Button btnKeepAwake;
    private static Button btnDeviceSpoof;
    private static Button btnVersionSpoof;
    private static Button btnTokenCopy;
    private static Button btnWallhack;
    private static Button btnAutoPlay;
    private static boolean autoPlayEnabled = false;
    private static int screenWidth = 0;
    private static int screenHeight = 0;

    // Log colors (configurable via patch config.yaml)
    private static int COLOR_NET = 0xFF00FFFF;      // [NET]/[DNS] - cyan
    private static int COLOR_SSL = 0xFFFFFF00;      // [SSL] - yellow
    private static int COLOR_JNI = 0xFFFF00FF;      // [JNI]/[LIB] - magenta
    private static int COLOR_MOD = 0xFF00FF00;      // [MOD] - green
    private static int COLOR_ACT = 0xFF3399FF;      // [ACT] - blue
    private static int COLOR_SYSTEM = 0xFFFFFFFF;   // [MoliLog] - white
    private static int COLOR_ERROR = 0xFFFF4444;    // errors - red

    // Target server IP for native redirect (set from patch config)
    private static String targetServerIp = "192.168.10.3";

    public static String getTargetServerIp() { return targetServerIp; }
    public static void setTargetServerIp(String ip) {
        if (ip != null && !ip.isEmpty()) targetServerIp = ip;
    }

    private static int dp(float dp) {
        float density = AppActivity.sActivity.getResources().getDisplayMetrics().density;
        return (int) (dp * density + 0.5f);
    }

    private static void clampLayoutParams() {
        if (layoutParams == null || screenWidth <= 0 || screenHeight <= 0) return;
        int w = dp(64);
        int h = dp(64);
        if (rootFrame != null && rootFrame.getWidth() > 0) w = rootFrame.getWidth();
        if (rootFrame != null && rootFrame.getHeight() > 0) h = rootFrame.getHeight();
        if (layoutParams.x < 0) layoutParams.x = 0;
        if (layoutParams.y < 0) layoutParams.y = 0;
        if (layoutParams.x > screenWidth - w) layoutParams.x = Math.max(0, screenWidth - w);
        if (layoutParams.y > screenHeight - h) layoutParams.y = Math.max(0, screenHeight - h);
    }

    private static View.OnTouchListener buildDragListener(final boolean clickToggles) {
        return new View.OnTouchListener() {
            public boolean onTouch(View v, MotionEvent event) {
                int action = event.getAction();
                switch (action) {
                    case MotionEvent.ACTION_DOWN:
                        initialX = layoutParams.x;
                        initialY = layoutParams.y;
                        initialTouchX = event.getRawX();
                        initialTouchY = event.getRawY();
                        isDragging = false;
                        return true;
                    case MotionEvent.ACTION_MOVE: {
                        float dx = event.getRawX() - initialTouchX;
                        float dy = event.getRawY() - initialTouchY;
                        if (Math.abs(dx) > 8 || Math.abs(dy) > 8) {
                            isDragging = true;
                            if (rootFrame != null) rootFrame.setAlpha(0.6f);
                            layoutParams.x = initialX + (int) dx;
                            layoutParams.y = initialY + (int) dy;
                            clampLayoutParams();
                            try {
                                windowManager.updateViewLayout(rootFrame, layoutParams);
                            } catch (Throwable ignored) {}
                        }
                        return true;
                    }
                    case MotionEvent.ACTION_UP:
                        if (rootFrame != null) rootFrame.setAlpha(1f);
                        if (!isDragging && clickToggles) toggle();
                        return true;
                    case MotionEvent.ACTION_CANCEL:
                        if (rootFrame != null) rootFrame.setAlpha(1f);
                        return true;
                }
                return false;
            }
        };
    }

    public static native void nativeInstallHooks();
    public static native void nativeSetWallhack(boolean enabled);
    public static native void nativeSetPureJudge(boolean enabled);
    public static native void nativeSetScreenSize(int width, int height);
    public static native void nativeSetTargetServerIp(String ip);

    public static String getSpoofedDeviceId() { return spoofedDeviceId; }
    public static String getSpoofedAppVersion() { return spoofedAppVersion; }

    public static void setPurchaseHandler(Object handler) {
        purchaseHandlerInstance = handler;
        appendLog("[MOD] PurchaseHandler captured");
        if (billingBypass) {
            applyBillingBypass();
        }
    }

    public static void setOAuthToken(String token) {
        lastOAuthToken = token;
        if (btnTokenCopy != null) {
            String shortToken = token != null && token.length() > 8 ? token.substring(0, 8) + "..." : token;
            handler.post(new Runnable() {
                public void run() {
                    btnTokenCopy.setText("Token: " + shortToken);
                }
            });
        }
    }

    private static void loadConfig() {
        prefs = AppActivity.sActivity.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
        billingBypass = prefs.getBoolean("billing_bypass", false);
        highFPSEnabled = prefs.getBoolean("high_fps", false);
        keepAwakeEnabled = prefs.getBoolean("keep_awake", false);
        wallhackEnabled = prefs.getBoolean("wallhack", false);
        autoPlayEnabled = prefs.getBoolean("auto_play", false);
        spoofedDeviceId = prefs.getString("device_id", null);
        spoofedAppVersion = prefs.getString("app_version", null);
        versionIndex = prefs.getInt("version_index", 0);
    }

    private static void saveBool(String key, boolean value) {
        if (prefs != null) prefs.edit().putBoolean(key, value).apply();
    }

    private static void saveString(String key, String value) {
        if (prefs != null) prefs.edit().putString(key, value).apply();
    }

    private static void saveInt(String key, int value) {
        if (prefs != null) prefs.edit().putInt(key, value).apply();
    }

    public static void showOpenSourceDialogIfNeeded() {
        final Activity activity = AppActivity.sActivity;
        if (activity == null) return;
        if (prefs == null) {
            prefs = activity.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
        }
        if (prefs.getBoolean("oss_dialog_shown", false)) return;

        String msgZh = "\u6b64 MOD \u662f\u5f00\u6e90\u7684\uff0c\u4f5c\u8005 Moli13337\u3002\n\u672c\u9879\u76ee\u6c38\u8fdc\u4e0d\u4f1a\u6536\u8d39\uff01\n\u5982\u679c\u4f60\u662f\u4ed8\u8d39\u5f97\u5230\u7684\uff0c\u4f60\u5c31\u88ab\u9a97\u4e86\uff01\u8bf7\u9000\u6b3e\u52a0\u4e3e\u62a5\uff01";
        String msgEn = "\n\nThis MOD is open source, by Moli13337.\nThis project will NEVER charge you!\nIf you paid for it, you were scammed! Please request a refund and report!";

        SpannableString ss = new SpannableString(msgZh + msgEn);
        Linkify.addLinks(ss, Pattern.compile("Moli13337"), "https://github.com/Moli13337");

        AlertDialog dlg = new AlertDialog.Builder(activity)
            .setTitle("Open Source Notice / \u5f00\u6e90\u58f0\u660e")
            .setMessage(ss)
            .setCancelable(false)
            .setPositiveButton("OK", new DialogInterface.OnClickListener() {
                public void onClick(DialogInterface d, int w) {
                    prefs.edit().putBoolean("oss_dialog_shown", true).apply();
                }
            })
            .create();
        dlg.show();
        try {
            ((TextView) dlg.findViewById(android.R.id.message)).setMovementMethod(LinkMovementMethod.getInstance());
        } catch (Throwable ignored) {}
    }

    public static void init() {
        final Activity activity = AppActivity.sActivity;
        if (activity == null) return;

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M && !Settings.canDrawOverlays(activity)) {
            appendLog("[MoliLog] Overlay permission missing, requesting...");
            try {
                Intent intent = new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                    Uri.parse("package:" + activity.getPackageName()));
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                activity.startActivity(intent);
            } catch (Throwable t) {
                appendLog("[MoliLog] Cannot launch overlay settings: " + t.getMessage());
            }
            return;
        }

        loadConfig();

        handler = new Handler(Looper.getMainLooper());
        windowManager = activity.getWindowManager();

        DisplayMetrics dm = activity.getResources().getDisplayMetrics();
        screenWidth = dm.widthPixels;
        screenHeight = dm.heightPixels;

        layoutParams = new WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS,
            -3
        );
        layoutParams.gravity = Gravity.TOP | Gravity.LEFT;
        layoutParams.x = Math.max(0, screenWidth - dp(72));
        layoutParams.y = Math.max(0, screenHeight - dp(72));

        ImageView collapsedImg = new ImageView(activity);
        int resId = activity.getResources().getIdentifier("moli_log_icon", "drawable", activity.getPackageName());
        if (resId != 0) {
            collapsedImg.setImageResource(resId);
        } else {
            GradientDrawable ballBg = new GradientDrawable();
            ballBg.setShape(GradientDrawable.OVAL);
            ballBg.setColor(0xFF00FF00);
            collapsedImg.setBackground(ballBg);
        }
        collapsedImg.setScaleType(ImageView.ScaleType.FIT_CENTER);
        collapsedImg.setPadding(dp(2), dp(2), dp(2), dp(2));
        collapsedView = collapsedImg;
        collapsedView.setOnTouchListener(buildDragListener(true));

        expandedView = new LinearLayout(activity);
        expandedView.setOrientation(LinearLayout.VERTICAL);
        expandedView.setBackgroundColor(0xCC000000);

        LinearLayout tabBar = new LinearLayout(activity);
        tabBar.setOrientation(LinearLayout.HORIZONTAL);
        tabBar.setBackgroundColor(0xAA222222);
        tabBar.setPadding(0, dp(2), 0, dp(2));

        TextView dragHandle = new TextView(activity);
        dragHandle.setText("\u2261");
        dragHandle.setTextColor(0xFFAAAAAA);
        dragHandle.setTextSize(18);
        dragHandle.setGravity(Gravity.CENTER);
        dragHandle.setPadding(dp(10), dp(4), dp(10), dp(4));
        dragHandle.setOnTouchListener(buildDragListener(false));

        tabMod = new Button(activity);
        tabMod.setText("MOD");
        tabMod.setTextColor(0xFF00FF00);
        tabMod.setTextSize(12);
        tabMod.setBackgroundColor(0x44444444);
        tabMod.setPadding(dp(12), dp(4), dp(12), dp(4));
        tabMod.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { switchPage(0); }
        });

        tabLog = new Button(activity);
        tabLog.setText("LOG");
        tabLog.setTextColor(0xFF888888);
        tabLog.setTextSize(12);
        tabLog.setBackgroundColor(0x22222222);
        tabLog.setPadding(dp(12), dp(4), dp(12), dp(4));
        tabLog.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { switchPage(1); }
        });

        Button btnClose = new Button(activity);
        btnClose.setText("X");
        btnClose.setTextColor(0xFFFF4444);
        btnClose.setTextSize(12);
        btnClose.setBackgroundColor(0x00000000);
        btnClose.setPadding(dp(8), dp(4), dp(8), dp(4));
        btnClose.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { toggle(); }
        });

        tabBar.addView(dragHandle, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        LinearLayout.LayoutParams tabParams = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        tabBar.addView(tabMod, tabParams);
        tabBar.addView(tabLog, tabParams);
        tabBar.addView(btnClose, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT));

        expandedView.addView(tabBar, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));

        modPage = new LinearLayout(activity);
        modPage.setOrientation(LinearLayout.VERTICAL);
        modPage.setPadding(dp(8), dp(8), dp(8), dp(8));

        btnBilling = new Button(activity);
        btnBilling.setTextColor(0xFF00FF00);
        btnBilling.setTextSize(12);
        btnBilling.setBackgroundColor(billingBypass ? 0x4400AA00 : 0x33333333);
        btnBilling.setPadding(dp(8), dp(8), dp(8), dp(8));
        btnBilling.setText("Billing Bypass: " + (billingBypass ? "ON" : "OFF"));
        btnBilling.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { toggleBilling(); }
        });

        btnHighFPS = new Button(activity);
        btnHighFPS.setTextColor(0xFF00FF00);
        btnHighFPS.setTextSize(12);
        btnHighFPS.setBackgroundColor(highFPSEnabled ? 0x4400AA00 : 0x33333333);
        btnHighFPS.setPadding(dp(8), dp(8), dp(8), dp(8));
        btnHighFPS.setText("High FPS: " + (highFPSEnabled ? "ON" : "OFF"));
        btnHighFPS.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { toggleHighFPS(); }
        });

        btnKeepAwake = new Button(activity);
        btnKeepAwake.setTextColor(0xFF00FF00);
        btnKeepAwake.setTextSize(12);
        btnKeepAwake.setBackgroundColor(keepAwakeEnabled ? 0x4400AA00 : 0x33333333);
        btnKeepAwake.setPadding(dp(8), dp(8), dp(8), dp(8));
        btnKeepAwake.setText("Keep Awake: " + (keepAwakeEnabled ? "ON" : "OFF"));
        btnKeepAwake.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { toggleKeepAwake(); }
        });

        btnDeviceSpoof = new Button(activity);
        btnDeviceSpoof.setTextColor(0xFF00FF00);
        btnDeviceSpoof.setTextSize(12);
        btnDeviceSpoof.setBackgroundColor(spoofedDeviceId != null ? 0x4400AA00 : 0x33333333);
        btnDeviceSpoof.setPadding(dp(8), dp(8), dp(8), dp(8));
        btnDeviceSpoof.setText("Device Spoof: " + (spoofedDeviceId != null ? "ON" : "OFF"));
        btnDeviceSpoof.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { toggleDeviceSpoof(); }
        });

        btnVersionSpoof = new Button(activity);
        btnVersionSpoof.setTextColor(0xFF00FF00);
        btnVersionSpoof.setTextSize(12);
        btnVersionSpoof.setBackgroundColor(spoofedAppVersion != null ? 0x4400AA00 : 0x33333333);
        btnVersionSpoof.setPadding(dp(8), dp(8), dp(8), dp(8));
        btnVersionSpoof.setText("Version Spoof: " + (spoofedAppVersion != null ? spoofedAppVersion : "OFF"));
        btnVersionSpoof.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { toggleVersionSpoof(); }
        });

        btnTokenCopy = new Button(activity);
        btnTokenCopy.setTextColor(0xFF3399FF);
        btnTokenCopy.setTextSize(12);
        btnTokenCopy.setBackgroundColor(0x33333333);
        btnTokenCopy.setPadding(dp(8), dp(8), dp(8), dp(8));
        btnTokenCopy.setText("Token: none");
        btnTokenCopy.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) {
                if (lastOAuthToken != null) {
                    try {
                        ClipboardManager clipboard = (ClipboardManager)
                            AppActivity.sActivity.getSystemService(Context.CLIPBOARD_SERVICE);
                        ClipData clip = ClipData.newPlainText("OAuthToken", lastOAuthToken);
                        clipboard.setPrimaryClip(clip);
                        appendLog("[MOD] OAuth token copied (" + lastOAuthToken.length() + " chars)");
                    } catch (Exception e) {
                        appendLog("[MOD] Token copy failed: " + e.getMessage());
                    }
                } else {
                    appendLog("[MOD] No OAuth token captured yet");
                }
            }
        });

        btnWallhack = new Button(activity);
        btnWallhack.setTextColor(0xFF00FF00);
        btnWallhack.setTextSize(12);
        btnWallhack.setBackgroundColor(wallhackEnabled ? 0x4400AA00 : 0x33333333);
        btnWallhack.setPadding(dp(8), dp(8), dp(8), dp(8));
        btnWallhack.setText("Wallhack: " + (wallhackEnabled ? "ON" : "OFF"));
        btnWallhack.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { toggleWallhack(); }
        });

        btnAutoPlay = new Button(activity);
        btnAutoPlay.setTextColor(0xFF00FF00);
        btnAutoPlay.setTextSize(12);
        btnAutoPlay.setBackgroundColor(autoPlayEnabled ? 0x4400AA00 : 0x33333333);
        btnAutoPlay.setPadding(dp(8), dp(8), dp(8), dp(8));
        btnAutoPlay.setText("Auto Play: " + (autoPlayEnabled ? "ON" : "OFF"));
        btnAutoPlay.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { toggleAutoPlay(); }
        });

        LinearLayout.LayoutParams modBtnParams = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        modBtnParams.setMargins(0, 0, 0, dp(4));
        modPage.addView(btnBilling, modBtnParams);
        modPage.addView(btnHighFPS, modBtnParams);
        modPage.addView(btnKeepAwake, modBtnParams);
        modPage.addView(btnDeviceSpoof, modBtnParams);
        modPage.addView(btnVersionSpoof, modBtnParams);
        modPage.addView(btnTokenCopy, modBtnParams);
        modPage.addView(btnWallhack, modBtnParams);
        modPage.addView(btnAutoPlay, modBtnParams);

        modScrollView = new ScrollView(activity);
        modScrollView.addView(modPage);

        logPage = new LinearLayout(activity);
        logPage.setOrientation(LinearLayout.VERTICAL);

        logScrollView = new ScrollView(activity);
        logTextView = new TextView(activity);
        logTextView.setTextColor(0xFF00FF00);
        logTextView.setTextSize(10);
        logTextView.setTypeface(Typeface.create("monospace", 0));
        logTextView.setPadding(dp(4), dp(4), dp(4), dp(4));
        logScrollView.addView(logTextView, new ScrollView.LayoutParams(ScrollView.LayoutParams.MATCH_PARENT, ScrollView.LayoutParams.WRAP_CONTENT));
        logScrollView.setOnScrollChangeListener(new ScrollView.OnScrollChangeListener() {
            public void onScrollChange(View v, int scrollX, int scrollY, int oldScrollX, int oldScrollY) {
                if (!logScrollView.canScrollVertically(1)) {
                    autoScroll = true;
                } else if (Math.abs(scrollY - oldScrollY) > dp(5)) {
                    autoScroll = false;
                }
            }
        });

        LinearLayout.LayoutParams svParams = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f);
        logPage.addView(logScrollView, svParams);

        Button btnCopy = new Button(activity);
        btnCopy.setText("CPY");
        btnCopy.setTextColor(0xFF3399FF);
        btnCopy.setTextSize(12);
        btnCopy.setBackgroundColor(0x33333333);
        btnCopy.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { copyToClipboard(); }
        });
        logPage.addView(btnCopy, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));

        expandedView.addView(modScrollView, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f));
        expandedView.addView(logPage, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f));

        switchPage(1);

        int targetW = Math.min(dp(360), screenWidth - dp(16));
        int targetH = Math.min(dp(280), screenHeight - dp(16));
        expandedView.setLayoutParams(new LinearLayout.LayoutParams(targetW, targetH));

        rootFrame = new FrameLayout(activity);
        FrameLayout.LayoutParams collapsedLp = new FrameLayout.LayoutParams(dp(64), dp(64), Gravity.TOP | Gravity.LEFT);
        rootFrame.addView(collapsedView, collapsedLp);
        FrameLayout.LayoutParams expandedLp = new FrameLayout.LayoutParams(targetW, targetH, Gravity.TOP | Gravity.LEFT);
        expandedView.setVisibility(View.GONE);
        rootFrame.addView(expandedView, expandedLp);

        try {
            windowManager.addView(rootFrame, layoutParams);
        } catch (WindowManager.BadTokenException e) {
            appendLog("[MoliLog] Overlay rejected by system (Android 16+). Trying legacy type...");
            try {
                layoutParams.type = WindowManager.LayoutParams.TYPE_PHONE;
                windowManager.addView(rootFrame, layoutParams);
            } catch (Throwable t2) {
                appendLog("[MoliLog] Overlay unavailable: " + t2.getMessage());
                return;
            }
        } catch (Throwable t) {
            appendLog("[MoliLog] addView failed: " + t.getMessage());
            return;
        }

        for (String pending : pendingLogs) {
            appendLogInternal(pending);
        }
        pendingLogs.clear();

        appendLog("MoliLog overlay initialized (" + screenWidth + "x" + screenHeight + ")");

        nativeSetScreenSize(screenWidth, screenHeight);
        nativeSetTargetServerIp(targetServerIp);

        if (highFPSEnabled) {
            AppActivity.setHighFrameRateEnabled(true);
            float refresh = AppActivity.getDisplayRefreshRate();
            appendLog("[MOD] High FPS restored (refresh=" + refresh + ")");
        }
        if (keepAwakeEnabled) {
            AppActivity.setScreenKeepAwake(true);
            appendLog("[MOD] Keep awake restored");
        }
        if (wallhackEnabled) {
            nativeSetWallhack(true);
            appendLog("[MOD] Wallhack restored");
        }
        if (autoPlayEnabled) {
            nativeSetPureJudge(true);
            appendLog("[MOD] Auto Play restored");
        }
    }

    private static void switchPage(int page) {
        currentPage = page;
        modScrollView.setVisibility(page == 0 ? View.VISIBLE : View.GONE);
        logPage.setVisibility(page == 1 ? View.VISIBLE : View.GONE);
        tabMod.setTextColor(page == 0 ? 0xFF00FF00 : 0xFF888888);
        tabLog.setTextColor(page == 1 ? 0xFF00FF00 : 0xFF888888);
        tabMod.setBackgroundColor(page == 0 ? 0x44444444 : 0x22222222);
        tabLog.setBackgroundColor(page == 1 ? 0x44444444 : 0x22222222);
        if (page == 1) {
            autoScroll = true;
            scrollToBottom();
        }
    }

    private static void scrollToBottom() {
        if (logScrollView != null) {
            logScrollView.post(new Runnable() {
                public void run() {
                    logScrollView.smoothScrollTo(0, logScrollView.getBottom());
                }
            });
        }
    }

    public static void installHooks() {
        try {
            nativeInstallHooks();
            appendLog("[MoliLog] Native hooks installed");
        } catch (Throwable t) {
            appendLog("[MoliLog] Hook install failed: " + t.getMessage());
        }
    }

    public static void appendLog(final String msg) {
        if (handler == null || windowManager == null) {
            pendingLogs.add(msg);
            return;
        }
        handler.post(new Runnable() {
            public void run() { appendLogInternal(msg); }
        });
    }

    private static int colorFor(String msg) {
        if (msg == null || msg.length() < 2) return 0;
        int closeIdx = msg.indexOf(']');
        String tag = msg.startsWith("[") && closeIdx > 0 ? msg.substring(1, closeIdx) : "";
        if ("NET".equals(tag) || "DNS".equals(tag)) return COLOR_NET;
        if ("SSL".equals(tag)) return COLOR_SSL;
        if ("JNI".equals(tag) || "LIB".equals(tag)) return COLOR_JNI;
        if ("MOD".equals(tag)) return COLOR_MOD;
        if ("ACT".equals(tag)) return COLOR_ACT;
        if ("MoliLog".equals(tag)) return COLOR_SYSTEM;
        if (msg.contains("error") || msg.contains("Error") || msg.contains("FAIL")) return COLOR_ERROR;
        return 0;
    }

    private static void appendLogInternal(String msg) {
        if (logTextView == null) return;
        SpannableStringBuilder sb = new SpannableStringBuilder();
        sb.append(logTextView.getText());
        if (sb.length() > 0) sb.append('\n');
        int start = sb.length();
        sb.append(msg);
        int end = sb.length();
        int color = colorFor(msg);
        if (color != 0) {
            sb.setSpan(new ForegroundColorSpan(color), start, end, 0);
        }
        logCount++;
        if (logCount > MAX_LINES) {
            logCount = 250;
            if (sb.length() > 10000) sb = (SpannableStringBuilder) sb.subSequence(sb.length() - 10000, sb.length());
        }
        logTextView.setText(sb);
        if (autoScroll) {
            scrollToBottom();
        }
    }

    public static void toggle() {
        if (windowManager == null || layoutParams == null || rootFrame == null) return;
        isDragging = false;
        try {
            if (isExpanded) {
                isExpanded = false;
                expandedView.setVisibility(View.GONE);
                collapsedView.setVisibility(View.VISIBLE);
            } else {
                isExpanded = true;
                autoScroll = true;
                collapsedView.setVisibility(View.GONE);
                expandedView.setVisibility(View.VISIBLE);
                scrollToBottom();
            }
        } catch (Throwable t) {
            appendLog("[MoliLog] toggle failed: " + t.getMessage());
        }
    }

    public static void copyToClipboard() {
        if (logTextView == null) return;
        String text = logTextView.getText().toString();
        if (text.isEmpty()) return;
        try {
            ClipboardManager clipboard = (ClipboardManager)
                AppActivity.sActivity.getSystemService(Context.CLIPBOARD_SERVICE);
            ClipData clip = ClipData.newPlainText("MoliLog", text);
            clipboard.setPrimaryClip(clip);
            appendLog("[MoliLog] Copied to clipboard (" + text.length() + " chars)");
        } catch (Exception e) {
            appendLog("[MoliLog] Copy failed: " + e.getMessage());
        }
    }

    private static void applyBillingBypass() {
        try {
            if (purchaseHandlerInstance instanceof PurchaseHandler) {
                ((PurchaseHandler) purchaseHandlerInstance).setBillingStatus(1);
                appendLog("[MOD] Billing bypass activated");
            } else {
                appendLog("[MOD] PurchaseHandler not ready, will retry");
            }
        } catch (Throwable t) {
            appendLog("[MOD] Billing bypass error: " + t.getMessage());
        }
    }

    private static void toggleBilling() {
        try {
            billingBypass = !billingBypass;
            saveBool("billing_bypass", billingBypass);
            btnBilling.setText("Billing Bypass: " + (billingBypass ? "ON" : "OFF"));
            btnBilling.setBackgroundColor(billingBypass ? 0x4400AA00 : 0x33333333);
            if (billingBypass) {
                applyBillingBypass();
            } else {
                if (purchaseHandlerInstance instanceof PurchaseHandler) {
                    ((PurchaseHandler) purchaseHandlerInstance).setBillingStatus(0);
                    appendLog("[MOD] Billing bypass deactivated");
                }
            }
        } catch (Throwable t) {
            appendLog("[MOD] Billing toggle error: " + t.getMessage());
        }
    }

    private static void toggleHighFPS() {
        try {
            highFPSEnabled = !highFPSEnabled;
            saveBool("high_fps", highFPSEnabled);
            AppActivity.setHighFrameRateEnabled(highFPSEnabled);
            btnHighFPS.setText("High FPS: " + (highFPSEnabled ? "ON" : "OFF"));
            btnHighFPS.setBackgroundColor(highFPSEnabled ? 0x4400AA00 : 0x33333333);
            float refresh = AppActivity.getDisplayRefreshRate();
            appendLog("[MOD] High FPS " + (highFPSEnabled ? "enabled" : "disabled") + " (refresh=" + refresh + ")");
        } catch (Throwable t) {
            appendLog("[MOD] High FPS error: " + t.getMessage());
        }
    }

    private static void toggleKeepAwake() {
        try {
            keepAwakeEnabled = !keepAwakeEnabled;
            saveBool("keep_awake", keepAwakeEnabled);
            AppActivity.setScreenKeepAwake(keepAwakeEnabled);
            btnKeepAwake.setText("Keep Awake: " + (keepAwakeEnabled ? "ON" : "OFF"));
            btnKeepAwake.setBackgroundColor(keepAwakeEnabled ? 0x4400AA00 : 0x33333333);
            appendLog("[MOD] Keep awake " + (keepAwakeEnabled ? "enabled" : "disabled"));
        } catch (Throwable t) {
            appendLog("[MOD] Keep awake error: " + t.getMessage());
        }
    }

    private static void toggleDeviceSpoof() {
        try {
            if (spoofedDeviceId != null) {
                String prev = spoofedDeviceId.substring(0, Math.min(8, spoofedDeviceId.length()));
                spoofedDeviceId = null;
                saveString("device_id", null);
                btnDeviceSpoof.setText("Device Spoof: OFF");
                btnDeviceSpoof.setBackgroundColor(0x33333333);
                appendLog("[MOD] Device spoof cleared (was " + prev + "...)");
            } else {
                spoofedDeviceId = java.util.UUID.randomUUID().toString();
                saveString("device_id", spoofedDeviceId);
                String shortId = spoofedDeviceId.length() > 8 ? spoofedDeviceId.substring(0, 8) + "..." : spoofedDeviceId;
                btnDeviceSpoof.setText("Device Spoof: " + shortId);
                btnDeviceSpoof.setBackgroundColor(0x4400AA00);
                appendLog("[MOD] Device spoof set: " + spoofedDeviceId + " (takes effect on next login)");
            }
        } catch (Throwable t) {
            appendLog("[MOD] Device spoof error: " + t.getMessage());
        }
    }

    private static void toggleVersionSpoof() {
        try {
            if (spoofedAppVersion != null) {
                String prev = spoofedAppVersion;
                spoofedAppVersion = null;
                saveString("app_version", null);
                btnVersionSpoof.setText("Version Spoof: OFF");
                btnVersionSpoof.setBackgroundColor(0x33333333);
                appendLog("[MOD] Version spoof cleared (was " + prev + ")");
            } else {
                spoofedAppVersion = VERSION_LIST[versionIndex % VERSION_LIST.length];
                versionIndex++;
                saveString("app_version", spoofedAppVersion);
                saveInt("version_index", versionIndex);
                btnVersionSpoof.setText("Version Spoof: " + spoofedAppVersion);
                btnVersionSpoof.setBackgroundColor(0x4400AA00);
                appendLog("[MOD] Version spoof set: " + spoofedAppVersion + " (takes effect on next login)");
            }
        } catch (Throwable t) {
            appendLog("[MOD] Version spoof error: " + t.getMessage());
        }
    }

    private static void toggleWallhack() {
        appendLog("[MOD] Wallhack: unavailable in this build (offsets not verified)");
    }

    private static void toggleAutoPlay() {
        appendLog("[MOD] Auto Play: unavailable in this build (offsets not verified)");
    }

    public static void appendLogWithArg(String prefix, String arg) {
        if (arg == null) arg = "null";
        if (arg.length() > 100) arg = arg.substring(0, 100) + "...";
        appendLog(prefix + arg + ")");
        if (prefix.contains("OauthToken") || prefix.contains("oauthToken")) {
            setOAuthToken(arg);
        }
    }

    public static void appendLogWithInt(String prefix, int arg) {
        appendLog(prefix + arg + ")");
    }

    public static void appendLogWithBool(String prefix, boolean arg) {
        appendLog(prefix + arg + ")");
    }
}
