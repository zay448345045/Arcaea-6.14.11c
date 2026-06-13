package low.moe;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.Looper;
import android.util.DisplayMetrics;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

public class MoliLogOverlay {
    private static final String PREFS_NAME = "moli_mod";
    private static final String[] VERSION_LIST = {"4.0.0", "3.12.6", "5.0.0", "6.0.0"};
    private static WindowManager windowManager;
    private static LinearLayout expandedView;
    private static View collapsedView;
    private static ScrollView logScrollView;
    private static TextView logTextView;
    private static boolean isExpanded = false;
    private static int logCount = 0;
    private static Handler handler;
    private static WindowManager.LayoutParams layoutParams;
    private static float lastTouchX, lastTouchY;
    private static boolean isDragging = false;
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

    private static int dp(float dp) {
        float density = AppActivity.sActivity.getResources().getDisplayMetrics().density;
        return (int) (dp * density + 0.5f);
    }

    public static native void nativeInstallHooks();
    public static native void nativeSetWallhack(boolean enabled);
    public static native void nativeSetPureJudge(boolean enabled);
    public static native void nativeSetScreenSize(int width, int height);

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
    }

    private static void saveBool(String key, boolean value) {
        if (prefs != null) prefs.edit().putBoolean(key, value).apply();
    }

    private static void saveString(String key, String value) {
        if (prefs != null) prefs.edit().putString(key, value).apply();
    }

    public static void init() {
        final Activity activity = AppActivity.sActivity;
        if (activity == null) return;

        loadConfig();

        handler = new Handler(Looper.getMainLooper());
        windowManager = activity.getWindowManager();

        layoutParams = new WindowManager.LayoutParams(
            dp(64), dp(64),
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS,
            -3
        );
        layoutParams.gravity = Gravity.BOTTOM | Gravity.RIGHT;
        layoutParams.x = dp(8);
        layoutParams.y = dp(8);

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
        collapsedView.setOnTouchListener(new View.OnTouchListener() {
            public boolean onTouch(View v, MotionEvent event) {
                int action = event.getAction();
                float x = event.getRawX();
                float y = event.getRawY();

                if (action == MotionEvent.ACTION_DOWN) {
                    lastTouchX = x;
                    lastTouchY = y;
                    isDragging = false;
                    return true;
                } else if (action == MotionEvent.ACTION_MOVE) {
                    float dx = x - lastTouchX;
                    float dy = y - lastTouchY;
                    if (Math.abs(dx) > dp(10) || Math.abs(dy) > dp(10)) {
                        isDragging = true;
                        layoutParams.x -= (int) dx;
                        layoutParams.y -= (int) dy;
                        windowManager.updateViewLayout(collapsedView, layoutParams);
                    }
                    lastTouchX = x;
                    lastTouchY = y;
                    return true;
                } else if (action == MotionEvent.ACTION_UP) {
                    if (!isDragging) toggle();
                    return true;
                }
                return false;
            }
        });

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
        dragHandle.setOnTouchListener(new View.OnTouchListener() {
            public boolean onTouch(View v, MotionEvent event) {
                int action = event.getAction();
                float x = event.getRawX();
                float y = event.getRawY();

                if (action == MotionEvent.ACTION_DOWN) {
                    lastTouchX = x;
                    lastTouchY = y;
                    isDragging = false;
                    return true;
                } else if (action == MotionEvent.ACTION_MOVE) {
                    float dx = x - lastTouchX;
                    float dy = y - lastTouchY;
                    if (Math.abs(dx) > dp(5) || Math.abs(dy) > dp(5)) {
                        isDragging = true;
                    }
                    if (isDragging) {
                        layoutParams.x -= (int) dx;
                        layoutParams.y -= (int) dy;
                        windowManager.updateViewLayout(expandedView, layoutParams);
                    }
                    lastTouchX = x;
                    lastTouchY = y;
                    return true;
                } else if (action == MotionEvent.ACTION_UP) {
                    isDragging = false;
                    return true;
                } else if (action == MotionEvent.ACTION_CANCEL) {
                    isDragging = false;
                    return true;
                }
                return false;
            }
        });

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

        windowManager.addView(collapsedView, layoutParams);

        for (String pending : pendingLogs) {
            appendLogInternal(pending);
        }
        pendingLogs.clear();

        appendLog("MoliLog overlay initialized");

        DisplayMetrics dm = activity.getResources().getDisplayMetrics();
        nativeSetScreenSize(dm.widthPixels, dm.heightPixels);

        if (highFPSEnabled) {
            AppActivity.setHighFrameRateEnabled(true);
            appendLog("[MOD] High FPS restored");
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
        if (handler == null) {
            pendingLogs.add(msg);
            return;
        }
        handler.post(new Runnable() {
            public void run() { appendLogInternal(msg); }
        });
    }

    private static void appendLogInternal(String msg) {
        if (logTextView == null) return;
        String text = logTextView.getText().toString();
        text = text + "\n" + msg;
        logCount++;
        if (logCount > MAX_LINES) {
            logCount = 250;
            if (text.length() > 10000) text = text.substring(text.length() - 10000);
        }
        logTextView.setText(text);
        if (autoScroll) {
            scrollToBottom();
        }
    }

    public static void toggle() {
        isDragging = false;
        if (isExpanded) {
            isExpanded = false;
            windowManager.removeView(expandedView);
            layoutParams.width = dp(64);
            layoutParams.height = dp(64);
            windowManager.addView(collapsedView, layoutParams);
        } else {
            isExpanded = true;
            autoScroll = true;
            windowManager.removeView(collapsedView);
            layoutParams.width = dp(360);
            layoutParams.height = dp(280);
            windowManager.addView(expandedView, layoutParams);
            scrollToBottom();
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
        if (purchaseHandlerInstance instanceof PurchaseHandler) {
            ((PurchaseHandler) purchaseHandlerInstance).setBillingStatus(1);
            appendLog("[MOD] Billing bypass activated");
        }
    }

    private static void toggleBilling() {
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
    }

    private static void toggleHighFPS() {
        highFPSEnabled = !highFPSEnabled;
        saveBool("high_fps", highFPSEnabled);
        AppActivity.setHighFrameRateEnabled(highFPSEnabled);
        btnHighFPS.setText("High FPS: " + (highFPSEnabled ? "ON" : "OFF"));
        btnHighFPS.setBackgroundColor(highFPSEnabled ? 0x4400AA00 : 0x33333333);
        appendLog("[MOD] High FPS " + (highFPSEnabled ? "enabled" : "disabled"));
    }

    private static void toggleKeepAwake() {
        keepAwakeEnabled = !keepAwakeEnabled;
        saveBool("keep_awake", keepAwakeEnabled);
        AppActivity.setScreenKeepAwake(keepAwakeEnabled);
        btnKeepAwake.setText("Keep Awake: " + (keepAwakeEnabled ? "ON" : "OFF"));
        btnKeepAwake.setBackgroundColor(keepAwakeEnabled ? 0x4400AA00 : 0x33333333);
        appendLog("[MOD] Keep awake " + (keepAwakeEnabled ? "enabled" : "disabled"));
    }

    private static void toggleDeviceSpoof() {
        if (spoofedDeviceId != null) {
            spoofedDeviceId = null;
            saveString("device_id", null);
            btnDeviceSpoof.setText("Device Spoof: OFF");
            btnDeviceSpoof.setBackgroundColor(0x33333333);
            appendLog("[MOD] Device spoof cleared");
        } else {
            spoofedDeviceId = java.util.UUID.randomUUID().toString();
            saveString("device_id", spoofedDeviceId);
            String shortId = spoofedDeviceId.length() > 8 ? spoofedDeviceId.substring(0, 8) + "..." : spoofedDeviceId;
            btnDeviceSpoof.setText("Device Spoof: " + shortId);
            btnDeviceSpoof.setBackgroundColor(0x4400AA00);
            appendLog("[MOD] Device spoof set: " + shortId);
        }
    }

    private static void toggleVersionSpoof() {
        if (spoofedAppVersion != null) {
            spoofedAppVersion = null;
            saveString("app_version", null);
            btnVersionSpoof.setText("Version Spoof: OFF");
            btnVersionSpoof.setBackgroundColor(0x33333333);
            appendLog("[MOD] Version spoof cleared");
        } else {
            spoofedAppVersion = VERSION_LIST[versionIndex % VERSION_LIST.length];
            versionIndex++;
            saveString("app_version", spoofedAppVersion);
            btnVersionSpoof.setText("Version Spoof: " + spoofedAppVersion);
            btnVersionSpoof.setBackgroundColor(0x4400AA00);
            appendLog("[MOD] Version spoof set: " + spoofedAppVersion);
        }
    }

    private static void toggleWallhack() {
        wallhackEnabled = !wallhackEnabled;
        saveBool("wallhack", wallhackEnabled);
        nativeSetWallhack(wallhackEnabled);
        btnWallhack.setText("Wallhack: " + (wallhackEnabled ? "ON" : "OFF"));
        btnWallhack.setBackgroundColor(wallhackEnabled ? 0x4400AA00 : 0x33333333);
        appendLog("[MOD] Wallhack " + (wallhackEnabled ? "enabled" : "disabled"));
    }

    private static void toggleAutoPlay() {
        autoPlayEnabled = !autoPlayEnabled;
        saveBool("auto_play", autoPlayEnabled);
        nativeSetPureJudge(autoPlayEnabled);
        btnAutoPlay.setText("Auto Play: " + (autoPlayEnabled ? "ON" : "OFF"));
        btnAutoPlay.setBackgroundColor(autoPlayEnabled ? 0x4400AA00 : 0x33333333);
        appendLog("[MOD] Auto Play " + (autoPlayEnabled ? "enabled" : "disabled"));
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
