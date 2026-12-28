package sa.gov.traffic.alaridah.khafar;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.DownloadManager;
import android.content.ActivityNotFoundException;
import android.content.BroadcastReceiver;
import android.content.ClipData;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.hardware.usb.UsbDevice;
import android.hardware.usb.UsbManager;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.Uri;
import android.net.http.SslError;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.widget.ImageView;
import android.os.CancellationSignal;
import android.os.Environment;
import android.os.ParcelFileDescriptor;
import android.print.PageRange;
import android.print.PrintAttributes;
import android.print.PrintDocumentAdapter;
import android.print.PrintDocumentInfo;
import android.print.PrintManager;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.util.Base64;
import android.animation.ValueAnimator;
import android.graphics.Typeface;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.TextView;
import android.webkit.CookieManager;
import android.webkit.DownloadListener;
import android.webkit.GeolocationPermissions;
import android.webkit.JavascriptInterface;
import android.webkit.MimeTypeMap;
import android.webkit.PermissionRequest;
import android.webkit.SslErrorHandler;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;

public class MainActivity extends Activity {
    private static final String APP_URL = "https://khafar-app.streamlit.app/";
    private static final String APP_LOAD_URL = "https://khafar-app.streamlit.app/?apk=1";
    private static final String OFFLINE_MAYDAN_URL = "file:///android_asset/offline_maydan.html";
    private static final String APP_VERSION_NAME = "2.0.0";
    private static final String OFFLINE_QUEUE_NAME = "khafar_offline_queue.json";
    private static final long WEB_CACHE_LIMIT_BYTES = 15L * 1024L * 1024L;
    private static final long WHITE_SCREEN_GUARD_MS = 18000L;
    private static final long MAIN_FRAME_LOAD_TIMEOUT_MS = 14000L;
    private static final String APK_USER_AGENT_MARK = "KhafarAndroidAPK";
    private static final long SPLASH_POLL_MS = 120L;
    private static final long SPLASH_MAX_MS = 8000L;
    private static final int SECUGEN_VENDOR_ID = 4450;
    private static final int ALCOR_VENDOR_ID = 1423;
    private static final int ALCORLINK_VENDOR_ID = 11391;
    private static final String SECUGEN_READER_NAME = "SecuGen Hamster Pro 20 (Type-C OTG)";
    private static final int REQ_FILE_CHOOSER = 1001;
    private static final int REQ_CAMERA_CAPTURE = 1002;
    private static final int REQ_INTERNAL_CAMERA = 1003;
    private static final int REQ_LOCATION = 1004;
    private static final long TEMP_MAX_AGE_MS = 24L * 60L * 60L * 1000L;

    private WebView webView;
    private LinearLayout offlinePanel;
    private View splashPanel;
    private View splashFill;
    private boolean splashPageFinished;
    private int splashProgress;
    private boolean splashHidden;
    private ValueAnimator splashFillAnimator;
    private long splashShownAt;
    private boolean splashHidePosted;
    private boolean splashProbeRunning;
    private boolean whiteScreenRecovered;
    private boolean splashClosedAfterUiReady;
    private boolean purgeServiceWorkerCaches;
    private boolean firstBootUrlPending = true;
    private boolean mountainFieldMode;
    private boolean mainFrameLoadSettled;
    private final Object offlineQueueLock = new Object();
    private final Object gpsLock = new Object();
    private volatile String lastGpsJson = "{\"ok\":false,\"provider\":\"gps\",\"error\":\"لم يُلتقط موقع الأقمار بعد\"}";
    private LocationListener gpsListener;
    private final Runnable whiteScreenGuard = this::recoverBlankPageIfNeeded;
    private final Runnable mainFrameLoadTimeout = this::onMainFrameLoadTimeout;
    private final Runnable splashHideTick = this::maybeHideSplash;
    private final Runnable splashProbeTick = this::probeSplashReady;
    private GeolocationPermissions.Callback pendingGeoCallback;
    private String pendingGeoOrigin;
    private ValueCallback<Uri[]> mUploadCallback;
    private File pendingCameraFile;
    private boolean pendingCaptureAfterPerm;
    private boolean pendingJsCamera;
    private boolean cameraSessionOpen;
    private long lastDirectCameraAt;
    private boolean keepWebViewAlive;
    private SecuGenUsbCapture secuGenUsbCapture;
    private Handler mainHandler;
    private volatile boolean isCapturing;
    private volatile boolean isDeviceReady;
    private volatile boolean isReaderReady;
    private volatile String readerInitStatusJson = SecuGenUsbCapture.statusJson(
            SecuGenUsbCapture.STATUS_IDLE, "", ""
    );
    private volatile String captureResultJson = SecuGenUsbCapture.idleJson();
    private boolean usbWatchRegistered;
    private Boolean lastUsbConnected;
    private final BroadcastReceiver usbWatchReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            if (intent == null) return;
            String action = intent.getAction();
            if (UsbManager.ACTION_USB_DEVICE_ATTACHED.equals(action)) {
                // لا تفتح العدسة عند شبك السلك. التشغيل يتم فقط من زر تشغيل البصمة.
                publishSecuGenUsbState(false);
                if (webView != null) {
                    webView.postDelayed(() -> publishSecuGenUsbState(false), 280);
                }
            } else if (UsbManager.ACTION_USB_DEVICE_DETACHED.equals(action)) {
                closeSecuGenSession("usb-detached");
                publishSecuGenUsbState(true);
            }
        }
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
            getWindow().setStatusBarColor(Color.parseColor("#042415"));
        }

        maybeShowVersionToast();
        cleanupOldSharedFiles();
        maybeRequestLocationPermissionOnFirstOpen();

        webView = findViewById(R.id.webView);
        maybeCleanWebCacheOnLaunch();
        offlinePanel = findViewById(R.id.offlinePanel);
        splashPanel = findViewById(R.id.splashPanel);
        splashFill = findViewById(R.id.splashFill);
        applySplashTypefaces();
        Button btnRetry = findViewById(R.id.btnRetry);
        btnRetry.setOnClickListener(v -> loadApp(true));

        setupWebView();
        mainHandler = new Handler(Looper.getMainLooper());
        try {
            // لا تُفتح جلسة USB ولا يُهيَّأ القارئ عند فتح التطبيق أو تركيب الكابل.
            secuGenUsbCapture = new SecuGenUsbCapture(this);
            secuGenUsbCapture.attachMainHandler(mainHandler);
            secuGenUsbCapture.register();
        } catch (Throwable ignored) {
            secuGenUsbCapture = null;
        }
        registerUsbWatch();
        loadApp();
    }

    @Override
    public Intent registerReceiver(BroadcastReceiver receiver, IntentFilter filter) {
        if (Build.VERSION.SDK_INT >= 33) {
            // AlCamera.jar يسجّل مستقبل USB بالنداء ذي المعاملين، وRECEIVER_EXPORTED يسمح بإشاراته الضمنية.
            return super.registerReceiver(receiver, filter, Context.RECEIVER_EXPORTED);
        }
        return super.registerReceiver(receiver, filter);
    }

    @Override
    public Intent registerReceiver(
            BroadcastReceiver receiver,
            IntentFilter filter,
            String broadcastPermission,
            Handler scheduler
    ) {
        if (Build.VERSION.SDK_INT >= 33) {
            return super.registerReceiver(
                    receiver,
                    filter,
                    broadcastPermission,
                    scheduler,
                    Context.RECEIVER_EXPORTED
            );
        }
        return super.registerReceiver(receiver, filter, broadcastPermission, scheduler);
    }

    private void maybeShowVersionToast() {
        try {
            SharedPreferences sp = getSharedPreferences("khafar_app", MODE_PRIVATE);
            String key = "shown_ver_" + APP_VERSION_NAME;
            if (!sp.getBoolean(key, false)) {
                Toast.makeText(this, "ميدان الخفر — الإصدار " + APP_VERSION_NAME, Toast.LENGTH_SHORT).show();
                sp.edit().putBoolean(key, true).apply();
            }
        } catch (Exception ignored) {
        }
    }

    private void cleanupOldSharedFiles() {
        try {
            File dir = new File(getCacheDir(), "shared_pdfs");
            if (!dir.exists() || !dir.isDirectory()) return;
            long now = System.currentTimeMillis();
            File[] files = dir.listFiles();
            if (files == null) return;
            for (File f : files) {
                if (f != null && f.isFile() && (now - f.lastModified()) > TEMP_MAX_AGE_MS) {
                    //noinspection ResultOfMethodCallIgnored
                    f.delete();
                }
            }
        } catch (Exception ignored) {
        }
    }

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    private void setupWebView() {
        WebSettings s = webView.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setGeolocationEnabled(true);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        webView.setLayerType(View.LAYER_TYPE_HARDWARE, null);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setSupportMultipleWindows(false);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(true);
        try {
            s.setAllowFileAccessFromFileURLs(true);
            s.setAllowUniversalAccessFromFileURLs(true);
        } catch (Exception ignored) {
        }
        try {
            String currentUa = s.getUserAgentString();
            if (currentUa == null) currentUa = "";
            if (!currentUa.contains(APK_USER_AGENT_MARK)) {
                s.setUserAgentString((currentUa + " " + APK_USER_AGENT_MARK).trim());
            }
        } catch (Exception ignored) {
        }
        s.setBuiltInZoomControls(false);
        s.setDisplayZoomControls(false);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
            s.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        }

        CookieManager cm = CookieManager.getInstance();
        cm.setAcceptCookie(true);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
            cm.setAcceptThirdPartyCookies(webView, true);
        }

        webView.addJavascriptInterface(new KhafarAndroidBridge(), "KhafarAndroid");
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                if (request == null || request.getUrl() == null) return false;
                String u = request.getUrl().toString();
                if (u.startsWith("file:///android_asset/")) {
                    return false;
                }
                if (isPdfMediaUrl(u)) {
                    String ua = view.getSettings() != null ? view.getSettings().getUserAgentString() : "";
                    downloadHttpPdfInApp(u, ua, null);
                    return true;
                }
                return false;
            }

            @Override
            public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
                String host = "";
                try {
                    if (error != null && error.getUrl() != null) {
                        host = Uri.parse(error.getUrl()).getHost();
                    }
                } catch (Exception ignored) {
                }
                if ("127.0.0.1".equals(host) || "localhost".equals(host)) {
                    handler.proceed();
                } else {
                    handler.cancel();
                }
            }

            @Override
            public void onPageStarted(WebView view, String url, Bitmap favicon) {
                // لا تُغلق جلسة القارئ من خيط الواجهة أثناء عمل libAlCamera.so.
                if (url != null && url.startsWith(APP_URL)) {
                    mainFrameLoadSettled = false;
                    scheduleMainFrameLoadTimeout();
                }
                injectServiceWorkerPurge(view);
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                injectServiceWorkerPurge(view);
                injectPdfBridge();
                injectCameraBridge();
                injectApkChromeCss();
                injectMountainModeSwitch();
                publishSecuGenUsbState(true);
                if (url != null && url.startsWith("file:///android_asset/offline_maydan.html")) {
                    mountainFieldMode = true;
                    mainFrameLoadSettled = true;
                    cancelMainFrameLoadTimeout();
                    hideSplashNow();
                    markUiReadyAndCancelGuard();
                    return;
                }
                if (url != null && url.startsWith(APP_URL)) {
                    mainFrameLoadSettled = true;
                    cancelMainFrameLoadTimeout();
                    mountainFieldMode = false;
                }
                if (url != null && !url.startsWith("about:")) {
                    splashPageFinished = true;
                    startSplashProbe();
                }
            }

            @Override
            public void onReceivedError(WebView view, int errorCode, String description, String failingUrl) {
                if (failingUrl != null && failingUrl.startsWith(APP_URL)) {
                    purgeServiceWorkerCaches = true;
                    injectServiceWorkerPurge(view);
                    openMountainFieldMode();
                }
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request != null && request.isForMainFrame()) {
                    String failingUrl = request.getUrl() != null ? request.getUrl().toString() : "";
                    if (failingUrl.startsWith(APP_URL) || (!failingUrl.startsWith("file:") && !isOnline())) {
                        purgeServiceWorkerCaches = true;
                        injectServiceWorkerPurge(view);
                        openMountainFieldMode();
                    }
                }
            }
        });

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onProgressChanged(WebView view, int newProgress) {
                splashProgress = newProgress;
            }

            @Override
            public boolean onShowFileChooser(WebView webView, ValueCallback<Uri[]> filePathCallback,
                                             FileChooserParams fileChooserParams) {
                if (cameraSessionOpen) {
                    mUploadCallback = filePathCallback;
                    return true;
                }
                if (mUploadCallback != null) {
                    try {
                        mUploadCallback.onReceiveValue(null);
                    } catch (Exception ignored) {
                    }
                    mUploadCallback = null;
                }
                mUploadCallback = filePathCallback;
                handleShowFileChooser(fileChooserParams);
                return true;
            }

            @Override
            public void onPermissionRequest(final PermissionRequest request) {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP && request != null) {
                    request.grant(request.getResources());
                }
            }

            @Override
            public void onGeolocationPermissionsShowPrompt(String origin, GeolocationPermissions.Callback callback) {
                if (callback == null) return;
                if (hasLocationPermission()) {
                    callback.invoke(origin, true, false);
                    return;
                }
                pendingGeoOrigin = origin;
                pendingGeoCallback = callback;
                if (Build.VERSION.SDK_INT >= 23) {
                    requestPermissions(new String[]{
                            Manifest.permission.ACCESS_FINE_LOCATION,
                            Manifest.permission.ACCESS_COARSE_LOCATION
                    }, REQ_LOCATION);
                } else {
                    callback.invoke(origin, true, false);
                    pendingGeoCallback = null;
                    pendingGeoOrigin = null;
                }
            }
        });

        webView.setDownloadListener(new DownloadListener() {
            @Override
            public void onDownloadStart(String url, String userAgent, String contentDisposition,
                                        String mimetype, long contentLength) {
                if (url == null) return;
                if (url.startsWith("blob:")) {
                    String name = guessFileName(contentDisposition, "Maydan-Khafar.pdf");
                    String js =
                            "(function(){"
                                    + "try{"
                                    + "fetch(" + jsonStr(url) + ").then(function(r){return r.blob();})"
                                    + ".then(function(b){var fr=new FileReader();fr.onloadend=function(){"
                                    + "var d=String(fr.result||'');var i=d.indexOf(',');"
                                    + "var b64=i>=0?d.substring(i+1):d;"
                                    + "if(window.KhafarAndroid){window.KhafarAndroid.onPdfBase64(b64," + jsonStr(name) + ",'download');}"
                                    + "};fr.readAsDataURL(b);});"
                                    + "}catch(e){}"
                                    + "})();";
                    webView.evaluateJavascript(js, null);
                    return;
                }
                if (url.startsWith("http://") || url.startsWith("https://")) {
                    // لا تفتح Chrome أبداً — حمّل داخل التطبيق بكوكيز الجلسة
                    downloadHttpPdfInApp(url, userAgent, contentDisposition);
                    return;
                }
                Toast.makeText(MainActivity.this, "تعذر تنزيل الملف داخل التطبيق", Toast.LENGTH_SHORT).show();
            }
        });
    }

    private static boolean isPdfMediaUrl(String u) {
        if (u == null) return false;
        String low = u.toLowerCase(Locale.US);
        return low.contains("/~/+/media/") || low.endsWith(".pdf") || low.contains(".pdf?");
    }

    private static String jsonStr(String s) {
        if (s == null) return "''";
        return "'" + s.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n").replace("\r", "") + "'";
    }

    private void injectPdfBridge() {
        // ربط عميق لإطارات Streamlit المتداخلة (window -> /~/+/ -> srcdoc) بما فيها #khPdfShare و B64/NAME
        String js =
                "(function(){"
                        + "function sendB64(b64,name,mode){"
                        + "try{if(!b64)return;var topw=window.top||window;"
                        + "if(topw.KhafarAndroid){topw.KhafarAndroid.onPdfBase64(String(b64),String(name||'report.pdf'),String(mode||'chooser'));}"
                        + "}catch(e){}}"
                        + "function blobToB64(blob,name,mode){"
                        + "try{var fr=new FileReader();fr.onloadend=function(){"
                        + "var d=String(fr.result||'');var i=d.indexOf(',');sendB64(i>=0?d.substring(i+1):d,name,mode);"
                        + "};fr.readAsDataURL(blob);}catch(e){}}"
                        + "function hookFrameTree(win){"
                        + "try{"
                        + "if(!win||!win.document)return;"
                        + "try{"
                        + "var _ifs=win.document.querySelectorAll('iframe');"
                        + "for(var _i=0;_i<_ifs.length;_i++){"
                        + "try{if(_ifs[_i])_ifs[_i].setAttribute('allow','geolocation *; camera *');}catch(e){}"
                        + "}"
                        + "}catch(e){}"
                        + "if(!win.__khApkHooked){"
                        + "win.__khApkHooked=true;"
                        + "try{"
                        + "var _open=win.open;"
                        + "win.open=function(u,t,f){"
                        + "try{u=String(u||'');"
                        + "if(u.indexOf('blob:')===0){"
                        + "if(win.B64){sendB64(win.B64,win.NAME||'report.pdf','chooser');return null;}"
                        + "fetch(u).then(function(r){return r.blob();}).then(function(b){blobToB64(b,win.NAME||'report.pdf','chooser');});"
                        + "return null;}"
                        + "}catch(e){}"
                        + "return _open?_open.apply(win,arguments):null;"
                        + "};"
                        + "}catch(e){}"
                        + "try{"
                        + "if(win.navigator){"
                        + "try{win.navigator.canShare=function(){return true;};}catch(e){}"
                        + "win.navigator.share=function(data){"
                        + "return new Promise(function(resolve,reject){"
                        + "try{"
                        + "if(win.B64){sendB64(win.B64,win.NAME||'report.pdf','share');resolve();return;}"
                        + "var f=(data&&data.files&&data.files[0])||null;"
                        + "if(f){blobToB64(f,(f.name||win.NAME||'report.pdf'),'chooser');resolve();return;}"
                        + "reject(new Error('no share data'));"
                        + "}catch(e){reject(e);}"
                        + "});};"
                        + "}"
                        + "}catch(e){}"
                        + "try{"
                        + "win.print=function(){"
                        + "if(win.B64){sendB64(win.B64,win.NAME||'report.pdf','print');return;}"
                        + "try{var topw=window.top||window;if(topw.KhafarAndroid){topw.KhafarAndroid.printCurrentPage(win.NAME||'ميدان الخفر');}}catch(e){}"
                        + "};"
                        + "}catch(e){}"
                        + "}"
                        + "function bindBtn(){"
                        + "try{"
                        + "var btn=win.document.getElementById('khPdfShare');"
                        + "if(btn&&!btn.__khApkBound){"
                        + "btn.__khApkBound=true;"
                        + "btn.addEventListener('click',function(ev){"
                        + "try{ev.preventDefault();ev.stopImmediatePropagation();}catch(e){}"
                        + "sendB64(win.B64||'',win.NAME||'report.pdf','share');"
                        + "return false;"
                        + "},true);"
                        + "}"
                        + "var printBtn=win.document.getElementById('khPdfPrintA4');"
                        + "if(printBtn&&!printBtn.__khApkBound){"
                        + "printBtn.__khApkBound=true;"
                        + "printBtn.addEventListener('click',function(ev){"
                        + "try{ev.preventDefault();ev.stopImmediatePropagation();}catch(e){}"
                        + "sendB64(win.B64||'',win.NAME||'report.pdf','print');"
                        + "return false;"
                        + "},true);"
                        + "}"
                        + "var shareBtn=win.document.getElementById('khPdfShareOfficial');"
                        + "if(shareBtn&&!shareBtn.__khApkBound){"
                        + "shareBtn.__khApkBound=true;"
                        + "shareBtn.addEventListener('click',function(ev){"
                        + "try{ev.preventDefault();ev.stopImmediatePropagation();}catch(e){}"
                        + "sendB64(win.B64||'',win.NAME||'report.pdf','share');"
                        + "return false;"
                        + "},true);"
                        + "}"
                        + "var dlBtn=win.document.getElementById('khPdfDownloadOfficial');"
                        + "if(dlBtn&&!dlBtn.__khApkBound){"
                        + "dlBtn.__khApkBound=true;"
                        + "dlBtn.addEventListener('click',function(ev){"
                        + "try{ev.preventDefault();ev.stopImmediatePropagation();}catch(e){}"
                        + "sendB64(win.B64||'',win.NAME||'report.pdf','download');"
                        + "return false;"
                        + "},true);"
                        + "}"
                        + "}catch(e){}"
                        + "}"
                        + "bindBtn();"
                        + "try{"
                        + "if(!win.__khApkMo&&win.document&&win.document.documentElement){"
                        + "win.__khApkMo=new MutationObserver(function(){bindBtn();try{for(var i=0;i<win.frames.length;i++){try{hookFrameTree(win.frames[i]);}catch(e){}}}catch(e){}});"
                        + "win.__khApkMo.observe(win.document.documentElement,{childList:true,subtree:true});"
                        + "}"
                        + "}catch(e){}"
                        + "try{for(var i=0;i<win.frames.length;i++){try{hookFrameTree(win.frames[i]);}catch(e){}}}catch(e){}"
                        + "}catch(e){}"
                        + "}"
                        + "hookFrameTree(window);"
                        + "if(!window.__khApkScanTimer){"
                        + "window.__khApkScanTimer=setInterval(function(){"
                        + "try{if(document.visibilityState!=='visible')return;hookFrameTree(window);}catch(e){}"
                        + "},400);"
                        + "}"
                        + "})();";
        webView.evaluateJavascript(js, null);
    }

    private void injectCameraBridge() {
        if (webView == null) return;
        String js =
                "(function(){"
                        + "function camBridge(){"
                        + "try{var t=window.top||window;if(t.KhafarAndroid&&t.KhafarAndroid.openDirectCamera){t.KhafarAndroid.openDirectCamera();return true;}}catch(e){}"
                        + "try{if(window.KhafarAndroid&&window.KhafarAndroid.openDirectCamera){window.KhafarAndroid.openDirectCamera();return true;}}catch(e){}"
                        + "return false;}"
                        + "function isCamTarget(el){"
                        + "var n=el;for(var i=0;i<8&&n;i++){"
                        + "var id=String(n.id||'');var tag=String(n.tagName||'').toLowerCase();"
                        + "var txt=String(n.innerText||n.textContent||'');"
                        + "if(id==='lblCamera'||id==='inp_cam')return true;"
                        + "if(tag==='input'&&n.getAttribute&&n.getAttribute('capture')!=null)return true;"
                        + "if(txt.indexOf('الكاميرا')>=0&&(id.indexOf('cam')>=0||(n.className&&String(n.className).indexOf('btn')>=0)))return true;"
                        + "n=n.parentElement;}return false;}"
                        + "function onCamEvt(ev){"
                        + "try{if(!isCamTarget(ev.target))return;"
                        + "ev.preventDefault();ev.stopPropagation();if(ev.stopImmediatePropagation)ev.stopImmediatePropagation();"
                        + "camBridge();}catch(e){}}"
                        + "function hookCam(win){"
                        + "try{if(!win||!win.document)return;"
                        + "if(!win.__khCamHooked){win.__khCamHooked=true;"
                        + "win.document.addEventListener('touchstart',onCamEvt,true);"
                        + "win.document.addEventListener('pointerdown',onCamEvt,true);}"
                        + "try{for(var i=0;i<win.frames.length;i++){try{hookCam(win.frames[i]);}catch(e){}}}catch(e){}"
                        + "}catch(e){}}"
                        + "hookCam(window);"
                        + "if(!window.__khCamScanTimer){window.__khCamScanTimer=setInterval(function(){"
                        + "try{if(document.visibilityState!=='visible')return;hookCam(window);}catch(e){}"
                        + "},400);}"
                        + "})();";
        webView.evaluateJavascript(js, null);
    }

    private void injectCapturedPhotoIntoUploader(File photo) {
        if (webView == null || photo == null || !photo.exists() || photo.length() <= 0) return;
        new Thread(() -> {
            try {
                byte[] bytes = compressJpegForInject(photo);
                if (bytes.length < 20) return;
                final String b64 = Base64.encodeToString(bytes, Base64.NO_WRAP);
                final String name = photo.getName();
                runOnUiThread(() -> {
                    String js =
                            "(function(b64,name){"
                                    + "function walk(win){try{"
                                    + "var inp=win.document.getElementById('inp_cam')||win.document.querySelector('input[capture]');"
                                    + "if(inp){"
                                    + "var bin=atob(b64);var arr=new Uint8Array(bin.length);"
                                    + "for(var i=0;i<bin.length;i++)arr[i]=bin.charCodeAt(i);"
                                    + "var file=new File([arr],name||'camera.jpg',{type:'image/jpeg'});"
                                    + "var dt=new DataTransfer();dt.items.add(file);inp.files=dt.files;"
                                    + "inp.dispatchEvent(new Event('change',{bubbles:true}));return true;}"
                                    + "}catch(e){}"
                                    + "try{for(var i=0;i<win.frames.length;i++){if(walk(win.frames[i]))return true;}}catch(e){}"
                                    + "return false;}"
                                    + "walk(window);"
                                    + "})(" + jsonStr(b64) + "," + jsonStr(name) + ");";
                    if (webView != null) webView.evaluateJavascript(js, null);
                });
            } catch (Exception ignored) {
            }
        }, "khafar-cam-inject").start();
    }

    private static byte[] compressJpegForInject(File photo) throws IOException {
        android.graphics.BitmapFactory.Options bounds = new android.graphics.BitmapFactory.Options();
        bounds.inJustDecodeBounds = true;
        android.graphics.BitmapFactory.decodeFile(photo.getAbsolutePath(), bounds);
        int maxEdge = 1400;
        int sample = 1;
        int w = Math.max(1, bounds.outWidth);
        int h = Math.max(1, bounds.outHeight);
        while ((w / sample) > maxEdge || (h / sample) > maxEdge) {
            sample *= 2;
        }
        android.graphics.BitmapFactory.Options opts = new android.graphics.BitmapFactory.Options();
        opts.inSampleSize = sample;
        Bitmap bmp = android.graphics.BitmapFactory.decodeFile(photo.getAbsolutePath(), opts);
        if (bmp == null) {
            try (FileInputStream in = new FileInputStream(photo);
                 ByteArrayOutputStream bos = new ByteArrayOutputStream()) {
                byte[] buf = new byte[8192];
                int n;
                while ((n = in.read(buf)) >= 0) bos.write(buf, 0, n);
                return bos.toByteArray();
            }
        }
        ByteArrayOutputStream bos = new ByteArrayOutputStream();
        bmp.compress(Bitmap.CompressFormat.JPEG, 82, bos);
        bmp.recycle();
        return bos.toByteArray();
    }

    private void downloadHttpPdfInApp(String url, String userAgent, String contentDisposition) {
        final String ua = (userAgent == null || userAgent.trim().isEmpty())
                ? (webView != null ? webView.getSettings().getUserAgentString() : "MaydanKhafar")
                : userAgent;
        final String fallbackName = guessFileName(contentDisposition, guessNameFromUrl(url));
        new Thread(() -> {
            HttpURLConnection conn = null;
            try {
                URL u = new URL(url);
                conn = (HttpURLConnection) u.openConnection();
                conn.setInstanceFollowRedirects(true);
                conn.setConnectTimeout(20000);
                conn.setReadTimeout(45000);
                conn.setRequestMethod("GET");
                conn.setRequestProperty("User-Agent", ua);
                String cookie = CookieManager.getInstance().getCookie(url);
                if (cookie != null && !cookie.isEmpty()) {
                    conn.setRequestProperty("Cookie", cookie);
                }
                conn.setRequestProperty("Accept", "application/pdf,*/*");
                int code = conn.getResponseCode();
                if (code >= 400) {
                    throw new IOException("HTTP " + code);
                }
                String cd = conn.getHeaderField("Content-Disposition");
                String name = guessFileName(cd, fallbackName);
                ByteArrayOutputStream bos = new ByteArrayOutputStream();
                try (InputStream in = conn.getInputStream()) {
                    byte[] buf = new byte[8192];
                    int n;
                    while ((n = in.read(buf)) >= 0) {
                        bos.write(buf, 0, n);
                    }
                }
                byte[] bytes = bos.toByteArray();
                if (bytes.length < 20) {
                    throw new IOException("empty pdf");
                }
                File cachePdf = writePdfBytes(bytes, name);
                Uri downloadsUri = saveBytesToPublicDownloads(bytes, cachePdf.getName());
                runOnUiThread(() -> {
                    Toast.makeText(MainActivity.this, "✅ تم حفظ ملف PDF في التنزيلات", Toast.LENGTH_LONG).show();
                    showPdfChooser(cachePdf, cachePdf.getName(), downloadsUri);
                });
            } catch (Exception e) {
                runOnUiThread(() ->
                        Toast.makeText(MainActivity.this, "تعذر تنزيل PDF داخل التطبيق", Toast.LENGTH_SHORT).show()
                );
            } finally {
                if (conn != null) conn.disconnect();
            }
        }, "khafar-pdf-dl").start();
    }

    private static String guessNameFromUrl(String url) {
        try {
            String path = Uri.parse(url).getLastPathSegment();
            if (path != null && path.toLowerCase(Locale.US).contains(".pdf")) {
                return path;
            }
        } catch (Exception ignored) {
        }
        return "Maydan-Khafar.pdf";
    }

    private void loadApp() {
        loadApp(false);
    }

    private void loadApp(boolean forceReload) {
        if (!isOnline()) {
            openMountainFieldMode();
            return;
        }
        mountainFieldMode = false;
        showOffline(false);
        if (webView == null) return;
        // لا يُعاد تحميل الرابط في onResume أو عند أحداث USB. التحميل مرة واحدة عند غياب الرابط.
        if (!forceReload && webView.getUrl() != null) {
            return;
        }
        splashClosedAfterUiReady = false;
        showSplash();
        webView.loadUrl(buildAppLoadUrl(firstBootUrlPending));
        firstBootUrlPending = false;
        scheduleWhiteScreenGuard();
        scheduleMainFrameLoadTimeout();
    }

    private boolean isOfflineAssetUrl(String url) {
        return url != null && url.startsWith("file:///android_asset/offline_maydan.html");
    }

    private void openMountainFieldMode() {
        mountainFieldMode = true;
        mainFrameLoadSettled = true;
        cancelMainFrameLoadTimeout();
        cancelWhiteScreenGuard();
        showOffline(false);
        hideSplashNow();
        if (webView == null) return;
        String current = webView.getUrl();
        if (!isOfflineAssetUrl(current)) {
            webView.loadUrl(OFFLINE_MAYDAN_URL);
        }
    }

    private void openConnectedMode() {
        if (!isOnline()) {
            Toast.makeText(this, "لا يتوفر اتصال إنترنت فعلي حالياً. سيبقى وضع الجبال مفتوحاً.", Toast.LENGTH_LONG).show();
            openMountainFieldMode();
            return;
        }
        mountainFieldMode = false;
        loadApp(true);
    }

    private void scheduleMainFrameLoadTimeout() {
        if (webView == null) return;
        webView.removeCallbacks(mainFrameLoadTimeout);
        webView.postDelayed(mainFrameLoadTimeout, MAIN_FRAME_LOAD_TIMEOUT_MS);
    }

    private void cancelMainFrameLoadTimeout() {
        if (webView != null) {
            webView.removeCallbacks(mainFrameLoadTimeout);
        }
    }

    private void onMainFrameLoadTimeout() {
        if (webView == null || mountainFieldMode || mainFrameLoadSettled) return;
        String url = webView.getUrl();
        if (isOfflineAssetUrl(url)) return;
        openMountainFieldMode();
    }

    private int currentVersionCode() {
        try {
            android.content.pm.PackageInfo info = getPackageManager().getPackageInfo(getPackageName(), 0);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                return (int) info.getLongVersionCode();
            }
            return info.versionCode;
        } catch (Exception ignored) {
            return 0;
        }
    }

    private String buildAppLoadUrl(boolean firstBoot) {
        if (!firstBoot) return APP_LOAD_URL;
        return APP_LOAD_URL + "&_app_boot=" + currentVersionCode();
    }

    private void injectServiceWorkerPurge(WebView view) {
        if (view == null || !purgeServiceWorkerCaches) return;
        try {
            view.evaluateJavascript(
                    "(function(){try{if(navigator.serviceWorker){navigator.serviceWorker.getRegistrations().then(function(rs){rs.forEach(function(r){try{r.unregister();}catch(e){}});});}if(window.caches&&caches.keys){caches.keys().then(function(keys){keys.forEach(function(k){try{caches.delete(k);}catch(e){}});});}}catch(e){}})()",
                    ignored -> {
                    }
            );
        } catch (Exception ignored) {
        }
    }

    private void clearServiceWorkerDirs() {
        try {
            File dataDir = getDataDir();
            deleteRecursively(new File(dataDir, "app_webview/Default/Service Worker"));
            deleteRecursively(new File(dataDir, "app_webview/Default/Cache"));
            deleteRecursively(new File(dataDir, "app_webview/Default/Code Cache"));
            deleteRecursively(new File(dataDir, "app_webview/Service Worker"));
        } catch (Exception ignored) {
        }
    }

    private void maybeCleanWebCacheOnLaunch() {
        if (webView == null) return;
        try {
            SharedPreferences sp = getSharedPreferences("khafar_app", MODE_PRIVATE);
            int currentCode = currentVersionCode();
            int savedCode = sp.getInt("installed_version_code", -1);
            boolean updated = savedCode != currentCode;
            File dataDir = getDataDir();
            long cacheBytes = directorySize(getCacheDir())
                    + directorySize(new File(dataDir, "app_webview/Default/Cache"))
                    + directorySize(new File(dataDir, "app_webview/Default/Service Worker"))
                    + directorySize(new File(dataDir, "app_webview/Cache"))
                    + directorySize(new File(dataDir, "app_webview/Code Cache"));
            boolean oversized = cacheBytes > WEB_CACHE_LIMIT_BYTES;
            if (updated || oversized) {
                // clearCache ومجلدات Service Worker لا تمس Local Storage ولا توقيع المناوب.
                purgeServiceWorkerCaches = true;
                webView.clearCache(true);
                clearDirectoryContents(getCacheDir());
                clearServiceWorkerDirs();
            }
            if (updated) {
                sp.edit().putInt("installed_version_code", currentCode).apply();
            }
        } catch (Exception ignored) {
        }
    }

    private long directorySize(File dir) {
        if (dir == null || !dir.exists()) return 0L;
        if (dir.isFile()) return dir.length();
        long total = 0L;
        File[] children = dir.listFiles();
        if (children == null) return 0L;
        for (File child : children) {
            total += directorySize(child);
        }
        return total;
    }

    private void clearDirectoryContents(File dir) {
        if (dir == null || !dir.isDirectory()) return;
        File[] children = dir.listFiles();
        if (children == null) return;
        for (File child : children) {
            deleteRecursively(child);
        }
    }

    private void deleteRecursively(File file) {
        if (file == null || !file.exists()) return;
        if (file.isDirectory()) {
            File[] children = file.listFiles();
            if (children != null) {
                for (File child : children) deleteRecursively(child);
            }
        }
        //noinspection ResultOfMethodCallIgnored
        file.delete();
    }

    private void cancelWhiteScreenGuard() {
        if (webView != null) {
            webView.removeCallbacks(whiteScreenGuard);
        }
    }

    private void markUiReadyAndCancelGuard() {
        splashClosedAfterUiReady = true;
        cancelWhiteScreenGuard();
    }

    private void scheduleWhiteScreenGuard() {
        if (webView == null || whiteScreenRecovered || splashClosedAfterUiReady) return;
        webView.removeCallbacks(whiteScreenGuard);
        webView.postDelayed(whiteScreenGuard, WHITE_SCREEN_GUARD_MS);
    }

    private void recoverBlankPageIfNeeded() {
        if (webView == null || whiteScreenRecovered || splashClosedAfterUiReady) return;
        try {
            webView.evaluateJavascript(
                    "(function(){try{function healthy(doc){try{if(!doc)return false;if(doc.querySelectorAll('button,[data-testid=\"stAppViewContainer\"]').length>0)return true;var root=doc.querySelector('#root');return !!(root&&root.querySelectorAll('button,[data-testid]').length>0);}catch(e){return false;}}if(healthy(document))return '0';var ifs=document.querySelectorAll('iframe');for(var i=0;i<ifs.length;i++){try{if(healthy(ifs[i].contentDocument))return '0';}catch(e2){}}function blank(doc){try{return !doc||doc.body==null||String(doc.body.innerText||'').trim().length===0;}catch(e){return false;}}if(blank(document))return '1';return '0';}catch(e){return '1';}})()",
                    value -> {
                        if (whiteScreenRecovered || webView == null || splashClosedAfterUiReady) return;
                        if (value == null || !value.contains("1")) {
                            markUiReadyAndCancelGuard();
                            return;
                        }
                        whiteScreenRecovered = true;
                        if (!isOnline()) {
                            openMountainFieldMode();
                            return;
                        }
                        purgeServiceWorkerCaches = true;
                        injectServiceWorkerPurge(webView);
                        clearServiceWorkerDirs();
                        try {
                            webView.clearCache(true);
                        } catch (Exception ignored) {
                        }
                        String bust = buildAppLoadUrl(false) + "&v=" + System.currentTimeMillis();
                        webView.loadUrl(bust);
                        scheduleMainFrameLoadTimeout();
                    }
            );
        } catch (Exception ignored) {
        }
    }

    private void showOffline(boolean show) {
        offlinePanel.setVisibility(show ? View.VISIBLE : View.GONE);
        webView.setVisibility(show ? View.GONE : View.VISIBLE);
    }

    private void applySplashTypefaces() {
        try {
            Typeface cairo = Typeface.createFromAsset(getAssets(), "fonts/cairo.ttf");
            TextView title = findViewById(R.id.splashTitle);
            TextView sub = findViewById(R.id.splashSub);
            if (title != null) {
                title.setTypeface(cairo, Typeface.BOLD);
                if (Build.VERSION.SDK_INT >= 26) {
                    title.setFontVariationSettings("'wght' 800");
                }
            }
            if (sub != null) {
                sub.setTypeface(cairo);
                if (Build.VERSION.SDK_INT >= 26) {
                    sub.setFontVariationSettings("'wght' 500");
                }
            }
        } catch (Exception ignored) {
        }
    }

    private void showSplash() {
        if (splashPanel == null) return;
        splashHidden = false;
        splashPageFinished = false;
        splashProgress = 0;
        splashPanel.animate().cancel();
        splashPanel.removeCallbacks(splashHideTick);
        splashPanel.removeCallbacks(splashProbeTick);
        splashHidePosted = false;
        splashProbeRunning = false;
        splashShownAt = SystemClock.uptimeMillis();
        splashPanel.setAlpha(1f);
        splashPanel.setVisibility(View.VISIBLE);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
            getWindow().setStatusBarColor(Color.parseColor("#042415"));
        }
        playSplashLogoIntro();
        startSplashFill();
    }

    private void playSplashLogoIntro() {
        ImageView logo = findViewById(R.id.splashLogo);
        if (logo == null) return;
        logo.animate().cancel();
        logo.setAlpha(0f);
        logo.setScaleX(0.86f);
        logo.setScaleY(0.86f);
        logo.animate()
                .alpha(1f)
                .scaleX(1f)
                .scaleY(1f)
                .setDuration(600)
                .start();
    }

    private void startSplashFill() {
        if (splashFill == null) return;
        if (splashFillAnimator != null) {
            splashFillAnimator.cancel();
        }
        final int trackW = Math.round(270f * getResources().getDisplayMetrics().density);
        splashFill.getLayoutParams().width = Math.round(trackW * 0.06f);
        splashFill.requestLayout();
        splashFillAnimator = ValueAnimator.ofFloat(0f, 1f);
        splashFillAnimator.setStartDelay(250);
        splashFillAnimator.setDuration(3600);
        splashFillAnimator.addUpdateListener(anim -> {
            float t = (Float) anim.getAnimatedValue();
            FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams) splashFill.getLayoutParams();
            lp.width = Math.round(trackW * splashFillPercent(t));
            splashFill.setLayoutParams(lp);
        });
        splashFillAnimator.start();
        if (splashFill instanceof View) {
            splashFill.setElevation(8f);
        }
    }

    private float splashFillPercent(float t) {
        if (t <= 0.30f) return lerp(0.06f, 0.35f, t / 0.30f);
        if (t <= 0.65f) return lerp(0.35f, 0.72f, (t - 0.30f) / 0.35f);
        if (t <= 0.88f) return lerp(0.72f, 0.92f, (t - 0.65f) / 0.23f);
        return lerp(0.92f, 1f, (t - 0.88f) / 0.12f);
    }

    private float lerp(float from, float to, float t) {
        float clamped = Math.max(0f, Math.min(1f, t));
        return from + (to - from) * clamped;
    }

    private void startSplashProbe() {
        if (splashHidden || splashPanel == null || splashProbeRunning) return;
        splashProbeRunning = true;
        splashPanel.removeCallbacks(splashProbeTick);
        splashPanel.post(splashProbeTick);
    }

    private void probeSplashReady() {
        if (splashHidden || splashPanel == null) {
            splashProbeRunning = false;
            return;
        }
        long elapsed = SystemClock.uptimeMillis() - splashShownAt;
        if (elapsed >= SPLASH_MAX_MS) {
            maybeHideSplash();
            return;
        }
        if (webView == null) {
            splashPanel.postDelayed(splashProbeTick, SPLASH_POLL_MS);
            return;
        }
        webView.evaluateJavascript(
                "(function(){try{"
                        + "function textOf(doc){try{return String((doc.body&& (doc.body.innerText||doc.body.textContent))||'');}catch(e){return '';}}"
                        + "function ready(doc){var t=textOf(doc);return t.indexOf('منظومة ميدان الخفر')>=0||t.indexOf('اختر الوحدة')>=0;}"
                        + "if(ready(document))return '1';"
                        + "if(textOf(document).indexOf('وضع الميدان الجبلي')>=0)return '1';"
                        + "var ifs=document.querySelectorAll('iframe');"
                        + "for(var i=0;i<ifs.length;i++){try{if(ifs[i].contentDocument&&ready(ifs[i].contentDocument))return '1';}catch(e){}}"
                        + "return '0';"
                        + "}catch(e){return '0';}})();",
                value -> {
                    if (splashHidden) {
                        splashProbeRunning = false;
                        return;
                    }
                    if ("\"1\"".equals(value) || "1".equals(value)) {
                        hideSplashNow();
                        markUiReadyAndCancelGuard();
                        return;
                    }
                    if (splashPanel != null && !splashHidden) {
                        splashPanel.postDelayed(splashProbeTick, SPLASH_POLL_MS);
                    } else {
                        splashProbeRunning = false;
                    }
                }
        );
    }

    private void maybeHideSplash() {
        if (splashHidden || splashPanel == null) return;
        splashHidden = true;
        splashHidePosted = false;
        splashProbeRunning = false;
        splashPanel.removeCallbacks(splashHideTick);
        splashPanel.removeCallbacks(splashProbeTick);
        splashPanel.animate()
                .alpha(0f)
                .setDuration(80)
                .withEndAction(() -> {
                    if (splashPanel != null) {
                        splashPanel.setVisibility(View.GONE);
                    }
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
                        getWindow().setStatusBarColor(Color.parseColor("#064E3B"));
                    }
                })
                .start();
    }

    private void hideSplashNow() {
        if (splashPanel == null) return;
        splashHidden = true;
        splashHidePosted = false;
        splashProbeRunning = false;
        splashPanel.removeCallbacks(splashHideTick);
        splashPanel.removeCallbacks(splashProbeTick);
        splashPanel.animate().cancel();
        splashPanel.setVisibility(View.GONE);
        splashPanel.setAlpha(1f);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
            getWindow().setStatusBarColor(Color.parseColor("#064E3B"));
        }
    }

    private boolean isOnline() {
        try {
            ConnectivityManager cm = (ConnectivityManager) getSystemService(CONNECTIVITY_SERVICE);
            if (cm == null) return false;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                Network network = cm.getActiveNetwork();
                if (network == null) return false;
                NetworkCapabilities caps = cm.getNetworkCapabilities(network);
                if (caps == null) return false;
                boolean hasInternet = caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET);
                boolean validated = caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED);
                boolean hasTransport = caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)
                        || caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)
                        || caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET);
                return hasInternet && validated && hasTransport;
            }
            return cm.getActiveNetworkInfo() != null && cm.getActiveNetworkInfo().isConnected();
        } catch (Exception e) {
            return false;
        }
    }

    private void handleShowFileChooser(WebChromeClient.FileChooserParams params) {
        boolean captureEnabled = params != null && params.isCaptureEnabled();
        boolean allowMultiple = params != null
                && params.getMode() == WebChromeClient.FileChooserParams.MODE_OPEN_MULTIPLE;
        String[] acceptTypes = params != null ? params.getAcceptTypes() : null;

        if (captureEnabled || pendingJsCamera) {
            launchCameraCapture(true);
            return;
        }
        showUploadSourceDialog(acceptTypes, allowMultiple);
    }

    private void showUploadSourceDialog(String[] acceptTypes, boolean allowMultiple) {
        boolean wantImages = acceptsImages(acceptTypes);
        boolean wantPdf = acceptsPdf(acceptTypes);
        final List<String> labels = new ArrayList<>();
        final List<Integer> actions = new ArrayList<>();
        if (wantImages) {
            labels.add("📷 الكاميرا");
            actions.add(0);
            labels.add("🖼️ معرض الصور");
            actions.add(1);
        }
        if (wantPdf) {
            labels.add("📄 ملف PDF");
            actions.add(2);
        }
        if (labels.isEmpty()) {
            labels.add("🖼️ معرض الصور");
            actions.add(1);
        }
        new AlertDialog.Builder(this)
                .setTitle("اختر مصدر المرفق")
                .setItems(labels.toArray(new String[0]), (d, which) -> {
                    int act = actions.get(which);
                    if (act == 0) {
                        launchCameraCapture(true);
                    } else if (act == 2) {
                        launchPickedIntent("application/pdf", false);
                    } else {
                        launchPickedIntent(wantImages ? "image/*" : "*/*", allowMultiple);
                    }
                })
                .setOnCancelListener(d -> cancelUploadCallback())
                .setNegativeButton("إلغاء", (d, w) -> cancelUploadCallback())
                .show();
    }

    private void launchPickedIntent(String mime, boolean allowMultiple) {
        Intent pickIntent = new Intent(Intent.ACTION_GET_CONTENT);
        pickIntent.addCategory(Intent.CATEGORY_OPENABLE);
        pickIntent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        pickIntent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, allowMultiple);
        pickIntent.setType(mime == null || mime.isEmpty() ? "*/*" : mime);
        try {
            keepWebViewAlive = true;
            startActivityForResult(pickIntent, REQ_FILE_CHOOSER);
        } catch (ActivityNotFoundException e) {
            keepWebViewAlive = false;
            cancelUploadCallback();
            Toast.makeText(this, "لا يوجد تطبيق لاختيار الملفات", Toast.LENGTH_SHORT).show();
        }
    }

    private boolean hasCameraPermission() {
        if (Build.VERSION.SDK_INT < 23) return true;
        return checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED;
    }

    private boolean hasLocationPermission() {
        if (Build.VERSION.SDK_INT < 23) return true;
        return checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
                || checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED;
    }

    private void maybeRequestLocationPermissionOnFirstOpen() {
        if (Build.VERSION.SDK_INT < 23) return;
        if (hasLocationPermission()) return;
        try {
            SharedPreferences sp = getSharedPreferences("khafar_app", MODE_PRIVATE);
            if (sp.getBoolean("asked_location_perm", false)) return;
            sp.edit().putBoolean("asked_location_perm", true).apply();
        } catch (Exception ignored) {
        }
        requestPermissions(new String[]{
                Manifest.permission.ACCESS_FINE_LOCATION,
                Manifest.permission.ACCESS_COARSE_LOCATION
        }, REQ_LOCATION);
    }

    private void finishPendingGeolocation(boolean granted) {
        GeolocationPermissions.Callback cb = pendingGeoCallback;
        String origin = pendingGeoOrigin;
        pendingGeoCallback = null;
        pendingGeoOrigin = null;
        if (cb == null) return;
        try {
            cb.invoke(origin, granted, false);
        } catch (Exception ignored) {
        }
    }

    private void launchCameraCapture(boolean requestPermIfNeeded) {
        long now = System.currentTimeMillis();
        if (cameraSessionOpen || (now - lastDirectCameraAt) < 700) {
            return;
        }
        if (requestPermIfNeeded && !hasCameraPermission()) {
            pendingCaptureAfterPerm = true;
            if (Build.VERSION.SDK_INT >= 23) {
                requestPermissions(new String[]{Manifest.permission.CAMERA}, REQ_CAMERA_CAPTURE);
            }
            return;
        }
        pendingCaptureAfterPerm = false;
        try {
            lastDirectCameraAt = now;
            cameraSessionOpen = true;
            keepWebViewAlive = true;
            Intent camIntent = new Intent(this, CameraCaptureActivity.class);
            startActivityForResult(camIntent, REQ_INTERNAL_CAMERA);
        } catch (Exception e) {
            cameraSessionOpen = false;
            keepWebViewAlive = false;
            pendingJsCamera = false;
            cancelUploadCallback();
            Toast.makeText(this, "تعذر فتح الكاميرا", Toast.LENGTH_SHORT).show();
        }
    }

    private static boolean acceptsImages(String[] acceptTypes) {
        if (acceptTypes == null || acceptTypes.length == 0) return true;
        boolean any = false;
        for (String t : acceptTypes) {
            if (t == null || t.trim().isEmpty() || "*/*".equals(t.trim())) {
                return true;
            }
            any = true;
            String low = t.toLowerCase(Locale.US);
            if (low.startsWith("image/") || "image/*".equals(low)) {
                return true;
            }
        }
        return !any;
    }

    private static boolean acceptsPdf(String[] acceptTypes) {
        if (acceptTypes == null || acceptTypes.length == 0) return true;
        for (String t : acceptTypes) {
            if (t == null || t.trim().isEmpty() || "*/*".equals(t.trim())) {
                return true;
            }
            String low = t.toLowerCase(Locale.US);
            if ("application/pdf".equals(low) || low.contains("pdf")) {
                return true;
            }
        }
        return false;
    }

    private void cancelUploadCallback() {
        if (mUploadCallback != null) {
            try {
                mUploadCallback.onReceiveValue(null);
            } catch (Exception ignored) {
            }
            mUploadCallback = null;
        }
        pendingCameraFile = null;
        pendingCaptureAfterPerm = false;
        pendingJsCamera = false;
        cameraSessionOpen = false;
        keepWebViewAlive = false;
    }

    private String guessExtensionFromUri(Uri srcUri) {
        String mime = null;
        try {
            mime = getContentResolver().getType(srcUri);
        } catch (Exception ignored) {
        }
        String display = queryDisplayName(srcUri);
        if (display != null) {
            int dot = display.lastIndexOf('.');
            if (dot >= 0 && dot < display.length() - 1) {
                return display.substring(dot).toLowerCase(Locale.US);
            }
        }
        if (mime != null) {
            String ext = MimeTypeMap.getSingleton().getExtensionFromMimeType(mime);
            if (ext != null && !ext.isEmpty()) {
                return "." + ext.toLowerCase(Locale.US);
            }
            String low = mime.toLowerCase(Locale.US);
            if (low.contains("jpeg") || low.contains("jpg")) return ".jpg";
            if (low.contains("png")) return ".png";
            if (low.contains("webp")) return ".webp";
            if (low.contains("gif")) return ".gif";
            if (low.contains("bmp")) return ".bmp";
            if (low.contains("heic") || low.contains("heif")) return ".heic";
            if (low.contains("pdf")) return ".pdf";
        }
        return ".bin";
    }

    private String queryDisplayName(Uri uri) {
        Cursor cursor = null;
        try {
            cursor = getContentResolver().query(uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null);
            if (cursor != null && cursor.moveToFirst()) {
                int idx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                if (idx >= 0) {
                    String name = cursor.getString(idx);
                    if (name != null && !name.trim().isEmpty()) {
                        return name.trim();
                    }
                }
            }
        } catch (Exception ignored) {
        } finally {
            if (cursor != null) {
                try {
                    cursor.close();
                } catch (Exception ignored) {
                }
            }
        }
        return null;
    }

    private Uri copyContentUriToShared(Uri srcUri) {
        if (srcUri == null) return null;
        try {
            String ext = guessExtensionFromUri(srcUri);
            String safeName = "pick_" + System.currentTimeMillis() + "_" + Math.abs(srcUri.hashCode()) + ext;
            safeName = safeName.replace("..", "_").replace("/", "_").replace("\\", "_");
            File dest = PdfFileProvider.fileFor(this, safeName);
            try (InputStream in = getContentResolver().openInputStream(srcUri);
                 FileOutputStream out = new FileOutputStream(dest, false)) {
                if (in == null) return null;
                byte[] buf = new byte[8192];
                int n;
                long total = 0;
                while ((n = in.read(buf)) >= 0) {
                    out.write(buf, 0, n);
                    total += n;
                }
                out.flush();
                if (total <= 0) {
                    //noinspection ResultOfMethodCallIgnored
                    dest.delete();
                    return null;
                }
            }
            return PdfFileProvider.uriFor(this, dest.getName());
        } catch (Exception e) {
            return null;
        }
    }

    private Uri[] copySelectedUris(Intent data) {
        List<Uri> out = new ArrayList<>();
        if (data == null) return null;
        try {
            if (data.getClipData() != null) {
                int n = data.getClipData().getItemCount();
                for (int i = 0; i < n; i++) {
                    Uri src = data.getClipData().getItemAt(i).getUri();
                    Uri local = copyContentUriToShared(src);
                    if (local != null) out.add(local);
                }
            } else if (data.getData() != null) {
                Uri local = copyContentUriToShared(data.getData());
                if (local != null) out.add(local);
            }
        } catch (Exception ignored) {
        }
        if (out.isEmpty()) return null;
        return out.toArray(new Uri[0]);
    }

    private Uri[] resolveInternalCameraResult(Intent data) {
        try {
            if (data == null) return null;
            String path = data.getStringExtra(CameraCaptureActivity.EXTRA_PHOTO_PATH);
            if (path == null || path.trim().isEmpty()) return null;
            File src = new File(path);
            if (!src.exists() || src.length() <= 0) return null;
            File dest = PdfFileProvider.fileFor(this, src.getName());
            if (!src.getAbsolutePath().equals(dest.getAbsolutePath())) {
                try (FileInputStream in = new FileInputStream(src);
                     FileOutputStream out = new FileOutputStream(dest, false)) {
                    byte[] buf = new byte[8192];
                    int n;
                    while ((n = in.read(buf)) >= 0) out.write(buf, 0, n);
                    out.flush();
                }
            }
            pendingCameraFile = dest;
            return new Uri[]{PdfFileProvider.uriFor(this, dest.getName())};
        } catch (Exception ignored) {
        }
        return null;
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_LOCATION) {
            finishPendingGeolocation(hasLocationPermission());
            return;
        }
        if (requestCode != REQ_CAMERA_CAPTURE) {
            return;
        }
        boolean granted = grantResults != null
                && grantResults.length > 0
                && grantResults[0] == PackageManager.PERMISSION_GRANTED;
        if (granted && pendingCaptureAfterPerm && (mUploadCallback != null || pendingJsCamera)) {
            launchCameraCapture(false);
            return;
        }
        if (pendingCaptureAfterPerm) {
            cancelUploadCallback();
            Toast.makeText(this, "يلزم إذن الكاميرا لالتقاط الصورة", Toast.LENGTH_SHORT).show();
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (webView != null) {
            webView.onResume();
            webView.resumeTimers();
        }
        keepWebViewAlive = false;
        if (requestCode != REQ_FILE_CHOOSER && requestCode != REQ_INTERNAL_CAMERA) {
            return;
        }
        cameraSessionOpen = false;
        Uri[] result = null;
        File captured = pendingCameraFile;
        boolean wasCamera = requestCode == REQ_INTERNAL_CAMERA || pendingJsCamera;
        boolean hadWebCallback = mUploadCallback != null;
        if (resultCode == RESULT_OK) {
            if (requestCode == REQ_INTERNAL_CAMERA) {
                result = resolveInternalCameraResult(data);
                captured = pendingCameraFile;
            } else {
                result = copySelectedUris(data);
            }
        }
        if (mUploadCallback != null) {
            try {
                mUploadCallback.onReceiveValue(result);
            } catch (Exception ignored) {
            }
            mUploadCallback = null;
        }
        if (resultCode == RESULT_OK && wasCamera && !hadWebCallback
                && captured != null && captured.exists() && captured.length() > 0) {
            injectCapturedPhotoIntoUploader(captured);
            injectCapturedPhotoIntoOfflinePage(captured);
        }
        pendingCameraFile = null;
        pendingCaptureAfterPerm = false;
        pendingJsCamera = false;
    }

    @Override
    protected void onPause() {
        if (webView != null && !keepWebViewAlive) {
            webView.onPause();
            webView.pauseTimers();
        }
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (webView != null) {
            webView.onResume();
            webView.resumeTimers();
            injectPdfBridge();
            injectCameraBridge();
            injectApkChromeCss();
            injectMountainModeSwitch();
            publishSecuGenUsbState(true);
        }
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        // إبقاء النشاط الحالي دون إعادة تحميل الرابط أو إظهار شاشة التهيئة الخضراء.
        publishSecuGenUsbState(true);
        if (webView != null) {
            webView.postDelayed(() -> publishSecuGenUsbState(true), 280);
        }
    }

    @Override
    protected void onStop() {
        super.onStop();
    }

    @Override
    protected void onDestroy() {
        unregisterUsbWatch();
        stopGpsCapture();
        cancelMainFrameLoadTimeout();
        requestSecuGenAbort();
        closeSecuGenSession("destroy");
        if (secuGenUsbCapture != null) {
            try {
                secuGenUsbCapture.unregister();
            } catch (Throwable ignored) {
            }
            secuGenUsbCapture = null;
        }
        super.onDestroy();
    }

    private void requestSecuGenAbort() {
        if (secuGenUsbCapture == null) return;
        try {
            secuGenUsbCapture.requestAbort();
        } catch (Throwable ignored) {
        }
    }

    private void closeSecuGenSession(String reason) {
        isDeviceReady = false;
        isReaderReady = false;
        readerInitStatusJson = SecuGenUsbCapture.statusJson(SecuGenUsbCapture.STATUS_IDLE, "", "");
        final SecuGenUsbCapture capture = secuGenUsbCapture;
        Runnable closer = () -> {
            try {
                if (capture != null) capture.releaseSdk();
            } catch (Throwable ignored) {
            }
        };
        if (mainHandler != null && Looper.myLooper() != Looper.getMainLooper()) {
            mainHandler.post(closer);
        } else {
            closer.run();
        }
    }

    private void prepareSecuGenUsb() {
        // التحكم حصري عبر زر تشغيل البصمة. لا فتح تلقائي ولا طلب إذن عند الإقلاع.
    }

    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
        } else {
            super.onBackPressed();
        }
    }

    private static String guessFileName(String contentDisposition, String fallback) {
        if (contentDisposition != null) {
            String lower = contentDisposition.toLowerCase(Locale.US);
            int i = lower.indexOf("filename*=");
            if (i >= 0) {
                String part = contentDisposition.substring(i + 10).trim();
                int q = part.indexOf("''");
                if (q >= 0) part = part.substring(q + 2);
                part = part.replace("\"", "").trim();
                if (!part.isEmpty()) return part.split(";")[0].trim();
            }
            i = lower.indexOf("filename=");
            if (i >= 0) {
                String name = contentDisposition.substring(i + 9).replace("\"", "").trim();
                if (!name.isEmpty()) return name.split(";")[0].trim();
            }
        }
        return fallback != null ? fallback : "Maydan-Khafar.pdf";
    }

    private File writePdfBytes(byte[] bytes, String fileName) throws IOException {
        String safe = (fileName == null || fileName.trim().isEmpty()) ? "Maydan-Khafar.pdf" : fileName.trim();
        if (!safe.toLowerCase(Locale.US).endsWith(".pdf")) {
            safe = safe + ".pdf";
        }
        safe = safe.replace("..", "_").replace("/", "_").replace("\\", "_");
        File out = PdfFileProvider.fileFor(this, safe);
        try (FileOutputStream fos = new FileOutputStream(out, false)) {
            fos.write(bytes);
            fos.flush();
        }
        return out;
    }

    private Uri saveBytesToPublicDownloads(byte[] bytes, String displayName) throws IOException {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ContentValues values = new ContentValues();
            values.put(MediaStore.Downloads.DISPLAY_NAME, displayName);
            values.put(MediaStore.Downloads.MIME_TYPE, "application/pdf");
            values.put(MediaStore.Downloads.IS_PENDING, 1);
            ContentResolver resolver = getContentResolver();
            Uri uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
            if (uri == null) throw new IOException("insert failed");
            try (OutputStream os = resolver.openOutputStream(uri)) {
                if (os == null) throw new IOException("no stream");
                os.write(bytes);
            }
            values.clear();
            values.put(MediaStore.Downloads.IS_PENDING, 0);
            resolver.update(uri, values, null, null);
            return uri;
        }
        File destDir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS);
        if (!destDir.exists()) {
            //noinspection ResultOfMethodCallIgnored
            destDir.mkdirs();
        }
        File dest = new File(destDir, displayName);
        try (FileOutputStream out = new FileOutputStream(dest)) {
            out.write(bytes);
        }
        DownloadManager dm = (DownloadManager) getSystemService(DOWNLOAD_SERVICE);
        if (dm != null) {
            dm.addCompletedDownload(displayName, "ميدان الخفر", true, "application/pdf",
                    dest.getAbsolutePath(), dest.length(), true);
        }
        return Uri.fromFile(dest);
    }

    private void saveToDownloads(File pdfFile, String displayName) {
        try {
            byte[] bytes;
            try (FileInputStream in = new FileInputStream(pdfFile);
                 ByteArrayOutputStream bos = new ByteArrayOutputStream()) {
                byte[] buf = new byte[8192];
                int n;
                while ((n = in.read(buf)) >= 0) bos.write(buf, 0, n);
                bytes = bos.toByteArray();
            }
            Uri uri = saveBytesToPublicDownloads(bytes, displayName);
            Toast.makeText(this, "✅ تم حفظ ملف PDF في التنزيلات", Toast.LENGTH_LONG).show();
            openPdfUri(uri != null ? uri : PdfFileProvider.uriFor(this, pdfFile.getName()));
        } catch (Exception e) {
            Toast.makeText(this, "تعذر الحفظ في التنزيلات", Toast.LENGTH_SHORT).show();
        }
    }

    private void sharePdf(File pdfFile) {
        try {
            Uri uri = PdfFileProvider.uriFor(this, pdfFile.getName());
            Intent share = new Intent(Intent.ACTION_SEND);
            share.setType("application/pdf");
            share.putExtra(Intent.EXTRA_STREAM, uri);
            share.setClipData(ClipData.newRawUri("", uri));
            share.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            Intent chooser = Intent.createChooser(share, "مشاركة PDF عبر واتساب والتطبيقات");
            chooser.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            chooser.setClipData(ClipData.newRawUri("", uri));
            startActivity(chooser);
        } catch (Exception e) {
            Toast.makeText(this, "تعذرت المشاركة", Toast.LENGTH_SHORT).show();
        }
    }

    private void openPdfUri(Uri uri) {
        try {
            Intent open = new Intent(Intent.ACTION_VIEW);
            open.setDataAndType(uri, "application/pdf");
            open.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            Intent chooser = Intent.createChooser(open, "فتح وعرض الملف");
            chooser.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivity(chooser);
        } catch (Exception e) {
            Toast.makeText(this, "تعذر فتح ملف PDF", Toast.LENGTH_SHORT).show();
        }
    }

    private void printPdfFile(File pdfFile, String title) {
        try {
            PrintManager pm = (PrintManager) getSystemService(PRINT_SERVICE);
            if (pm == null) {
                Toast.makeText(this, "خدمة الطباعة غير متاحة", Toast.LENGTH_SHORT).show();
                return;
            }
            final File file = pdfFile;
            PrintDocumentAdapter adapter = new PrintDocumentAdapter() {
                @Override
                public void onLayout(PrintAttributes oldAttributes, PrintAttributes newAttributes,
                                     CancellationSignal cancellationSignal,
                                     LayoutResultCallback callback, Bundle extras) {
                    if (cancellationSignal.isCanceled()) {
                        callback.onLayoutCancelled();
                        return;
                    }
                    PrintDocumentInfo info = new PrintDocumentInfo.Builder(
                            title == null ? file.getName() : title)
                            .setContentType(PrintDocumentInfo.CONTENT_TYPE_DOCUMENT)
                            .setPageCount(PrintDocumentInfo.PAGE_COUNT_UNKNOWN)
                            .build();
                    callback.onLayoutFinished(info, true);
                }

                @Override
                public void onWrite(PageRange[] pages, ParcelFileDescriptor destination,
                                    CancellationSignal cancellationSignal,
                                    WriteResultCallback callback) {
                    try (FileInputStream in = new FileInputStream(file);
                         FileOutputStream out = new FileOutputStream(destination.getFileDescriptor())) {
                        byte[] buf = new byte[8192];
                        int n;
                        while ((n = in.read(buf)) >= 0) {
                            if (cancellationSignal.isCanceled()) {
                                callback.onWriteCancelled();
                                return;
                            }
                            out.write(buf, 0, n);
                        }
                        callback.onWriteFinished(new PageRange[]{PageRange.ALL_PAGES});
                    } catch (Exception e) {
                        callback.onWriteFailed(e.getMessage());
                    }
                }
            };
            PrintAttributes attrs = new PrintAttributes.Builder()
                    .setMediaSize(PrintAttributes.MediaSize.ISO_A4)
                    .setColorMode(PrintAttributes.COLOR_MODE_COLOR)
                    .setMinMargins(PrintAttributes.Margins.NO_MARGINS)
                    .build();
            pm.print(title == null ? "ميدان الخفر" : title, adapter, attrs);
        } catch (Exception e) {
            Toast.makeText(this, "تعذرت الطباعة", Toast.LENGTH_SHORT).show();
        }
    }

    private void showPdfChooser(File pdfFile, String displayName) {
        showPdfChooser(pdfFile, displayName, null);
    }

    private void showPdfChooser(File pdfFile, String displayName, Uri downloadsUri) {
        String[] items = new String[]{
                "🖨️ طباعة فورية (A4)",
                "📤 مشاركة عبر واتساب والتطبيقات",
                "📄 فتح وعرض الملف"
        };
        new AlertDialog.Builder(this)
                .setTitle("ملف PDF جاهز")
                .setItems(items, (d, which) -> {
                    if (which == 0) {
                        printPdfFile(pdfFile, displayName);
                    } else if (which == 1) {
                        sharePdf(pdfFile);
                    } else {
                        Uri uri = downloadsUri != null ? downloadsUri : PdfFileProvider.uriFor(this, pdfFile.getName());
                        openPdfUri(uri);
                    }
                })
                .setNegativeButton("إغلاق", null)
                .show();
    }

    private void registerUsbWatch() {
        if (usbWatchRegistered) return;
        try {
            IntentFilter filter = new IntentFilter();
            filter.addAction(UsbManager.ACTION_USB_DEVICE_ATTACHED);
            filter.addAction(UsbManager.ACTION_USB_DEVICE_DETACHED);
            if (Build.VERSION.SDK_INT >= 33) {
                registerReceiver(usbWatchReceiver, filter, Context.RECEIVER_EXPORTED);
            } else {
                registerReceiver(usbWatchReceiver, filter);
            }
            usbWatchRegistered = true;
        } catch (Exception ignored) {
            usbWatchRegistered = false;
        }
    }

    private void unregisterUsbWatch() {
        if (!usbWatchRegistered) return;
        try {
            unregisterReceiver(usbWatchReceiver);
        } catch (Exception ignored) {
        }
        usbWatchRegistered = false;
    }

    private boolean isSecuGenPresent() {
        if (isCapturing) return true;
        try {
            UsbManager usbManager = (UsbManager) getSystemService(Context.USB_SERVICE);
            if (usbManager == null) return false;
            HashMap<String, UsbDevice> devices = usbManager.getDeviceList();
            if (devices == null || devices.isEmpty()) return false;
            for (UsbDevice device : devices.values()) {
                if (device == null) continue;
                int vendor = device.getVendorId();
                if (vendor == SECUGEN_VENDOR_ID || vendor == ALCOR_VENDOR_ID || vendor == ALCORLINK_VENDOR_ID) {
                    return true;
                }
            }
        } catch (Exception ignored) {
        }
        return false;
    }

    private void injectMountainModeSwitch() {
        if (webView == null) return;
        String url = webView.getUrl();
        if (isOfflineAssetUrl(url)) return;
        String js =
                "(function(){"
                        + "try{"
                        + "if(document.getElementById('khafar-mountain-switch'))return;"
                        + "var b=document.createElement('button');"
                        + "b.id='khafar-mountain-switch';"
                        + "b.type='button';"
                        + "b.textContent='⛰️ وضع الجبال بدون نت';"
                        + "b.setAttribute('style','position:fixed;bottom:14px;left:12px;z-index:2147483000;background:#0B5D3B;color:#fff;border:1.5px solid #C5A059;border-radius:999px;padding:8px 12px;font-weight:800;font-size:13px;direction:rtl;box-shadow:0 6px 16px rgba(11,93,59,.25);');"
                        + "b.onclick=function(){try{if(window.KhafarAndroid&&KhafarAndroid.openMountainFieldMode)KhafarAndroid.openMountainFieldMode();}catch(e){}};"
                        + "(document.body||document.documentElement).appendChild(b);"
                        + "}catch(e){}"
                        + "})();";
        try {
            webView.evaluateJavascript(js, null);
        } catch (Exception ignored) {
        }
    }

    private void injectCapturedPhotoIntoOfflinePage(File photo) {
        if (webView == null || photo == null || !photo.exists() || photo.length() <= 0) return;
        if (!mountainFieldMode && !isOfflineAssetUrl(webView.getUrl())) return;
        new Thread(() -> {
            try {
                byte[] bytes = compressJpegForInject(photo);
                if (bytes.length < 20) return;
                final String b64 = Base64.encodeToString(bytes, Base64.NO_WRAP);
                final String name = photo.getName();
                runOnUiThread(() -> {
                    String js =
                            "(function(b64,name){"
                                    + "try{if(window.khafarOnNativePhoto){window.khafarOnNativePhoto(b64,name);return;}}"
                                    + "catch(e){}"
                                    + "})(" + jsonStr(b64) + "," + jsonStr(name) + ");";
                    if (webView != null) webView.evaluateJavascript(js, null);
                });
            } catch (Exception ignored) {
            }
        }, "khafar-offline-cam").start();
    }

    private File offlineQueueFile() {
        return new File(getFilesDir(), OFFLINE_QUEUE_NAME);
    }

    private JSONObject readOfflineQueueObject() {
        File file = offlineQueueFile();
        if (!file.exists() || file.length() <= 0) {
            JSONObject empty = new JSONObject();
            try {
                empty.put("version", 1);
                empty.put("records", new JSONArray());
            } catch (Exception ignored) {
            }
            return empty;
        }
        try (FileInputStream in = new FileInputStream(file);
             ByteArrayOutputStream bos = new ByteArrayOutputStream()) {
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) >= 0) bos.write(buf, 0, n);
            String raw = bos.toString(StandardCharsets.UTF_8.name());
            JSONObject obj = new JSONObject(raw);
            if (!obj.has("records")) obj.put("records", new JSONArray());
            return obj;
        } catch (Exception e) {
            JSONObject empty = new JSONObject();
            try {
                empty.put("version", 1);
                empty.put("records", new JSONArray());
            } catch (Exception ignored) {
            }
            return empty;
        }
    }

    private void writeOfflineQueueObject(JSONObject obj) throws IOException {
        File file = offlineQueueFile();
        File tmp = new File(getFilesDir(), OFFLINE_QUEUE_NAME + ".tmp");
        byte[] bytes = obj.toString().getBytes(StandardCharsets.UTF_8);
        try (FileOutputStream out = new FileOutputStream(tmp, false)) {
            out.write(bytes);
            out.flush();
        }
        if (file.exists()) {
            //noinspection ResultOfMethodCallIgnored
            file.delete();
        }
        if (!tmp.renameTo(file)) {
            try (FileOutputStream out = new FileOutputStream(file, false)) {
                out.write(bytes);
                out.flush();
            }
            //noinspection ResultOfMethodCallIgnored
            tmp.delete();
        }
    }

    private String saveOfflineRecordInternal(String recordJson) {
        synchronized (offlineQueueLock) {
            try {
                JSONObject incoming = new JSONObject(recordJson == null ? "{}" : recordJson);
                String id = incoming.optString("id", "").trim();
                if (id.isEmpty()) {
                    id = "off-" + System.currentTimeMillis();
                    incoming.put("id", id);
                }
                if (!incoming.has("synced")) incoming.put("synced", false);
                JSONObject root = readOfflineQueueObject();
                JSONArray records = root.optJSONArray("records");
                if (records == null) records = new JSONArray();
                JSONArray next = new JSONArray();
                boolean replaced = false;
                for (int i = 0; i < records.length(); i++) {
                    JSONObject row = records.optJSONObject(i);
                    if (row == null) continue;
                    if (id.equals(row.optString("id", ""))) {
                        next.put(incoming);
                        replaced = true;
                    } else {
                        next.put(row);
                    }
                }
                if (!replaced) next.put(incoming);
                root.put("version", 1);
                root.put("records", next);
                writeOfflineQueueObject(root);
                return "{\"ok\":true,\"id\":" + jsonQuote(id) + "}";
            } catch (Exception e) {
                return "{\"ok\":false,\"error\":" + jsonQuote(e.getMessage()) + "}";
            }
        }
    }

    private String getOfflineRecordsInternal(boolean pendingOnly) {
        synchronized (offlineQueueLock) {
            try {
                JSONObject root = readOfflineQueueObject();
                JSONArray records = root.optJSONArray("records");
                if (records == null) records = new JSONArray();
                if (!pendingOnly) return records.toString();
                JSONArray pending = new JSONArray();
                for (int i = 0; i < records.length(); i++) {
                    JSONObject row = records.optJSONObject(i);
                    if (row == null) continue;
                    if (!row.optBoolean("synced", false)) pending.put(row);
                }
                return pending.toString();
            } catch (Exception e) {
                return "[]";
            }
        }
    }

    private String deleteOfflineRecordInternal(String recordId) {
        synchronized (offlineQueueLock) {
            try {
                String id = recordId == null ? "" : recordId.trim();
                JSONObject root = readOfflineQueueObject();
                JSONArray records = root.optJSONArray("records");
                if (records == null) records = new JSONArray();
                JSONArray next = new JSONArray();
                for (int i = 0; i < records.length(); i++) {
                    JSONObject row = records.optJSONObject(i);
                    if (row == null) continue;
                    if (!id.equals(row.optString("id", ""))) next.put(row);
                }
                root.put("records", next);
                writeOfflineQueueObject(root);
                return "{\"ok\":true}";
            } catch (Exception e) {
                return "{\"ok\":false,\"error\":" + jsonQuote(e.getMessage()) + "}";
            }
        }
    }

    private String markOfflineRecordsSyncedInternal(String idsJson) {
        synchronized (offlineQueueLock) {
            try {
                JSONArray ids = new JSONArray(idsJson == null || idsJson.trim().isEmpty() ? "[]" : idsJson);
                JSONObject root = readOfflineQueueObject();
                JSONArray records = root.optJSONArray("records");
                if (records == null) records = new JSONArray();
                for (int i = 0; i < records.length(); i++) {
                    JSONObject row = records.optJSONObject(i);
                    if (row == null) continue;
                    String id = row.optString("id", "");
                    for (int j = 0; j < ids.length(); j++) {
                        if (id.equals(String.valueOf(ids.opt(j)))) {
                            row.put("synced", true);
                            break;
                        }
                    }
                }
                root.put("records", records);
                writeOfflineQueueObject(root);
                return "{\"ok\":true}";
            } catch (Exception e) {
                return "{\"ok\":false,\"error\":" + jsonQuote(e.getMessage()) + "}";
            }
        }
    }

    private void updateGpsJson(Location loc) {
        if (loc == null) return;
        try {
            JSONObject obj = new JSONObject();
            obj.put("ok", true);
            obj.put("provider", loc.getProvider() == null ? LocationManager.GPS_PROVIDER : loc.getProvider());
            obj.put("lat", loc.getLatitude());
            obj.put("lng", loc.getLongitude());
            obj.put("accuracy", loc.hasAccuracy() ? loc.getAccuracy() : 0);
            obj.put("coords", String.format(Locale.US, "%.6f, %.6f", loc.getLatitude(), loc.getLongitude()));
            synchronized (gpsLock) {
                lastGpsJson = obj.toString();
            }
        } catch (Exception ignored) {
        }
    }

    private void startGpsCapture() {
        if (!hasLocationPermission()) {
            if (Build.VERSION.SDK_INT >= 23) {
                requestPermissions(new String[]{
                        Manifest.permission.ACCESS_FINE_LOCATION,
                        Manifest.permission.ACCESS_COARSE_LOCATION
                }, REQ_LOCATION);
            }
            synchronized (gpsLock) {
                lastGpsJson = "{\"ok\":false,\"provider\":\"gps\",\"error\":\"يلزم إذن الموقع لالتقاط إحداثيات الأقمار الصناعية\"}";
            }
            return;
        }
        try {
            LocationManager lm = (LocationManager) getSystemService(LOCATION_SERVICE);
            if (lm == null) {
                synchronized (gpsLock) {
                    lastGpsJson = "{\"ok\":false,\"provider\":\"gps\",\"error\":\"خدمة الموقع غير متاحة\"}";
                }
                return;
            }
            try {
                Location last = lm.getLastKnownLocation(LocationManager.GPS_PROVIDER);
                if (last != null) updateGpsJson(last);
            } catch (SecurityException ignored) {
            }
            if (gpsListener == null) {
                gpsListener = new LocationListener() {
                    @Override
                    public void onLocationChanged(Location location) {
                        updateGpsJson(location);
                    }

                    @Override
                    public void onStatusChanged(String provider, int status, android.os.Bundle extras) {
                    }

                    @Override
                    public void onProviderEnabled(String provider) {
                    }

                    @Override
                    public void onProviderDisabled(String provider) {
                    }
                };
            }
            lm.requestLocationUpdates(LocationManager.GPS_PROVIDER, 800L, 0f, gpsListener, Looper.getMainLooper());
        } catch (Exception e) {
            synchronized (gpsLock) {
                lastGpsJson = "{\"ok\":false,\"provider\":\"gps\",\"error\":" + jsonQuote(e.getMessage()) + "}";
            }
        }
    }

    private void stopGpsCapture() {
        try {
            LocationManager lm = (LocationManager) getSystemService(LOCATION_SERVICE);
            if (lm != null && gpsListener != null) {
                lm.removeUpdates(gpsListener);
            }
        } catch (Exception ignored) {
        }
    }

    private void injectApkChromeCss() {
        if (webView == null) return;
        String js =
                "(function(){"
                        + "try{"
                        + "var id='khafar-apk-chrome';"
                        + "if(!document.getElementById(id)){"
                        + "var s=document.createElement('style');s.id=id;"
                        + "s.textContent='header,[data-testid=\"stHeader\"],[data-testid=\"stToolbar\"],footer,[data-testid=\"stDecoration\"],.stApp > header{display:none!important;visibility:hidden!important;height:0!important;min-height:0!important;}';"
                        + "(document.head||document.documentElement).appendChild(s);"
                        + "}"
                        + "var nodes=document.querySelectorAll('a,span,div,footer');"
                        + "for(var i=0;i<nodes.length;i++){"
                        + "var t=String(nodes[i].textContent||'');"
                        + "if(t.indexOf('Hosted with Streamlit')>=0){nodes[i].style.setProperty('display','none','important');}"
                        + "}"
                        + "}catch(e){}"
                        + "})();";
        try {
            webView.evaluateJavascript(js, null);
        } catch (Exception ignored) {
        }
    }

    private String ensureSecuGenCapture() {
        if (secuGenUsbCapture == null) {
            if (mainHandler == null) mainHandler = new Handler(Looper.getMainLooper());
            secuGenUsbCapture = new SecuGenUsbCapture(MainActivity.this);
            secuGenUsbCapture.attachMainHandler(mainHandler);
            secuGenUsbCapture.register();
        }
        return null;
    }

    private String initFingerprintReaderInternal() {
        try {
            ensureSecuGenCapture();
            String started = secuGenUsbCapture.startReaderInit();
            readerInitStatusJson = started;
            try {
                org.json.JSONObject obj = new org.json.JSONObject(started);
                if (!SecuGenUsbCapture.STATUS_READY.equals(obj.optString("status", ""))) {
                    isReaderReady = false;
                    isDeviceReady = false;
                }
            } catch (Throwable ignored) {
                isReaderReady = false;
                isDeviceReady = false;
            }
            return started;
        } catch (Throwable t) {
            isReaderReady = false;
            isDeviceReady = false;
            String detail = t.getMessage() == null ? t.getClass().getSimpleName() : t.getMessage();
            readerInitStatusJson = SecuGenUsbCapture.statusJson(
                    SecuGenUsbCapture.STATUS_ERROR, "", "تعذر تشغيل البصمة: " + detail
            );
            return readerInitStatusJson;
        }
    }

    private String startCaptureAsyncInternal() {
        try {
            ensureSecuGenCapture();
            if (!isReaderReady && !secuGenUsbCapture.isReaderReady()
                    && !secuGenUsbCapture.hasConnectedReader()) {
                captureResultJson = SecuGenUsbCapture.notReadyJson();
                return "NOT_READY";
            }
            if (isCapturing) {
                return "STARTED";
            }
            isCapturing = true;
            captureResultJson = SecuGenUsbCapture.capturingJson();
            secuGenUsbCapture.clearAbort();
            final SecuGenUsbCapture capture = secuGenUsbCapture;
            new Thread(() -> runCaptureKeepingSession(capture), "khafar-secugen-read").start();
            return "STARTED";
        } catch (Throwable t) {
            isCapturing = false;
            String detail = t.getMessage() == null ? t.getClass().getSimpleName() : t.getMessage();
            captureResultJson = SecuGenUsbCapture.failureJson(
                    "تعذر بدء التقاط البصمة: " + detail
            );
            return "STARTED";
        }
    }

    private void runCaptureKeepingSession(SecuGenUsbCapture capture) {
        try {
            String result = capture.readFingerprint();
            captureResultJson = result == null
                    ? SecuGenUsbCapture.failureJson("لم تُرجع نتيجة الالتقاط.")
                    : result;
        } catch (Throwable t) {
            String detail = t.getMessage() == null ? t.getClass().getSimpleName() : t.getMessage();
            captureResultJson = SecuGenUsbCapture.failureJson(
                    "تعذر قراءة البصمة (" + capture.lastOpenDiagnostic() + "): " + detail
            );
        } finally {
            if (mainHandler != null) {
                mainHandler.post(() -> {
                    try {
                        capture.standbyAfterCapture();
                    } catch (Throwable ignored) {
                    }
                    isReaderReady = capture.isReaderReady();
                    isDeviceReady = isReaderReady;
                    isCapturing = false;
                    publishSecuGenUsbState(true);
                });
            } else {
                isCapturing = false;
            }
        }
    }

    private static String jsonQuote(String s) {
        if (s == null) return "\"\"";
        return "\"" + s.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n").replace("\r", "") + "\"";
    }

    private void publishSecuGenUsbState(boolean force) {
        final boolean connected = isSecuGenPresent();
        if (!force && lastUsbConnected != null && lastUsbConnected.booleanValue() == connected) {
            return;
        }
        lastUsbConnected = connected;
        if (webView == null) return;
        final String name = connected ? SECUGEN_READER_NAME : "";
        final String js =
                "(function(){"
                        + "var msg={type:'KHAFAR_USB_STATUS',connected:" + (connected ? "true" : "false") + "};"
                        + "var d={connected:msg.connected,name:" + jsonStr(name) + "};"
                        + "function walk(w){"
                        + "try{if(!w)return;w.__khafarSecuGenUsb=d;w.postMessage(msg,'*');"
                        + "w.dispatchEvent(new CustomEvent('khafar-secugen-usb',{detail:d}));}catch(e){}"
                        + "try{var n=w.frames?w.frames.length:0;for(var i=0;i<n;i++){walk(w.frames[i]);}}catch(e){}"
                        + "}"
                        + "walk(window);"
                        + "try{if(window.top&&window.top!==window)walk(window.top);}catch(e){}"
                        + "})();";
        runOnUiThread(() -> {
            try {
                if (webView != null) webView.evaluateJavascript(js, null);
            } catch (Exception ignored) {
            }
        });
    }

    public class KhafarAndroidBridge {
        @JavascriptInterface
        public void onPdfBase64(String b64Data, String fileName, String actionMode) {
            runOnUiThread(() -> {
                try {
                    String raw = b64Data == null ? "" : b64Data.trim();
                    int comma = raw.indexOf(',');
                    if (raw.startsWith("data:") && comma >= 0) {
                        raw = raw.substring(comma + 1);
                    }
                    byte[] bytes = Base64.decode(raw, Base64.DEFAULT);
                    if (bytes == null || bytes.length < 20) {
                        Toast.makeText(MainActivity.this, "بيانات PDF غير صالحة", Toast.LENGTH_SHORT).show();
                        return;
                    }
                    String name = (fileName == null || fileName.trim().isEmpty()) ? "Maydan-Khafar.pdf" : fileName.trim();
                    File pdf = writePdfBytes(bytes, name);
                    String mode = actionMode == null ? "chooser" : actionMode.trim();
                    if ("print".equalsIgnoreCase(mode)) {
                        printPdfFile(pdf, pdf.getName());
                    } else if ("share".equalsIgnoreCase(mode)) {
                        sharePdf(pdf);
                    } else if ("download".equalsIgnoreCase(mode)) {
                        Uri dl = null;
                        try {
                            dl = saveBytesToPublicDownloads(bytes, pdf.getName());
                        } catch (Exception ignored) {
                        }
                        Toast.makeText(MainActivity.this, "✅ تم حفظ ملف PDF في التنزيلات", Toast.LENGTH_LONG).show();
                    } else {
                        showPdfChooser(pdf, pdf.getName());
                    }
                } catch (Exception e) {
                    Toast.makeText(MainActivity.this, "تعذر معالجة ملف PDF", Toast.LENGTH_SHORT).show();
                }
            });
        }

        @JavascriptInterface
        public void openDirectCamera() {
            runOnUiThread(() -> {
                pendingJsCamera = true;
                launchCameraCapture(true);
            });
        }

        @JavascriptInterface
        public boolean isSecuGenConnected() {
            // أثناء الالتقاط تبقى الحالة متصلة حتى لا يُفسَّر فتح الحساس على أنه فصل للسلك.
            if (isCapturing) return true;
            return isSecuGenPresent();
        }

        @JavascriptInterface
        public String getSecuGenUsbState() {
            boolean connected = isCapturing || isSecuGenPresent();
            String name = connected ? SECUGEN_READER_NAME : "";
            return "{\"connected\":" + (connected ? "true" : "false")
                    + ",\"name\":" + jsonQuote(name) + "}";
        }

        @JavascriptInterface
        public String initSecuGenReader() {
            // فحص القطعة والإذن فوري، وتهيئة JSGFPLib تُرحَّل إلى الخيط الرئيسي دون حاجز.
            return initFingerprintReaderInternal();
        }

        @JavascriptInterface
        public String getReaderInitStatusJson() {
            if (secuGenUsbCapture != null) {
                String json = secuGenUsbCapture.getInitStatusJson();
                if (json != null && !json.trim().isEmpty()) {
                    readerInitStatusJson = json;
                    try {
                        org.json.JSONObject obj = new org.json.JSONObject(json);
                        if (SecuGenUsbCapture.STATUS_READY.equals(obj.optString("status", ""))) {
                            isReaderReady = secuGenUsbCapture.isReaderReady();
                            isDeviceReady = isReaderReady;
                        }
                    } catch (Throwable ignored) {
                    }
                }
            }
            return readerInitStatusJson == null
                    ? SecuGenUsbCapture.statusJson(SecuGenUsbCapture.STATUS_IDLE, "", "")
                    : readerInitStatusJson;
        }

        @JavascriptInterface
        public String startCaptureAsync() {
            return startCaptureAsyncInternal();
        }

        @JavascriptInterface
        public String getCaptureResultJson() {
            String json = captureResultJson;
            return json == null ? SecuGenUsbCapture.idleJson() : json;
        }

        @JavascriptInterface
        public String resetUsbPort() {
            publishSecuGenUsbState(true);
            return getSecuGenUsbState();
        }

        @JavascriptInterface
        public void cancelSecuGen() {
            requestSecuGenAbort();
        }

        @JavascriptInterface
        public void printCurrentPage(String title) {
            runOnUiThread(() -> {
                try {
                    PrintManager pm = (PrintManager) getSystemService(PRINT_SERVICE);
                    if (pm == null || webView == null) return;
                    String job = (title == null || title.trim().isEmpty()) ? "ميدان الخفر" : title.trim();
                    PrintDocumentAdapter adapter;
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
                        adapter = webView.createPrintDocumentAdapter(job);
                    } else {
                        //noinspection deprecation
                        adapter = webView.createPrintDocumentAdapter();
                    }
                    PrintAttributes attrs = new PrintAttributes.Builder()
                            .setMediaSize(PrintAttributes.MediaSize.ISO_A4)
                            .setColorMode(PrintAttributes.COLOR_MODE_COLOR)
                            .setMinMargins(PrintAttributes.Margins.NO_MARGINS)
                            .build();
                    pm.print(job, adapter, attrs);
                } catch (Exception e) {
                    Toast.makeText(MainActivity.this, "تعذرت طباعة الصفحة", Toast.LENGTH_SHORT).show();
                }
            });
        }

        @JavascriptInterface
        public boolean hasActualInternet() {
            return isOnline();
        }

        @JavascriptInterface
        public boolean isMountainFieldMode() {
            return mountainFieldMode || isOfflineAssetUrl(webView != null ? webView.getUrl() : null);
        }

        @JavascriptInterface
        public void openMountainFieldMode() {
            runOnUiThread(MainActivity.this::openMountainFieldMode);
        }

        @JavascriptInterface
        public void openConnectedMode() {
            runOnUiThread(MainActivity.this::openConnectedMode);
        }

        @JavascriptInterface
        public String saveOfflineRecord(String recordJson) {
            return saveOfflineRecordInternal(recordJson);
        }

        @JavascriptInterface
        public String getOfflineRecords() {
            return getOfflineRecordsInternal(false);
        }

        @JavascriptInterface
        public String getPendingOfflineRecords() {
            return getOfflineRecordsInternal(true);
        }

        @JavascriptInterface
        public String deleteOfflineRecord(String recordId) {
            return deleteOfflineRecordInternal(recordId);
        }

        @JavascriptInterface
        public String markOfflineRecordsSynced(String idsJson) {
            return markOfflineRecordsSyncedInternal(idsJson);
        }

        @JavascriptInterface
        public String captureGpsFromSatellites() {
            runOnUiThread(MainActivity.this::startGpsCapture);
            synchronized (gpsLock) {
                return lastGpsJson;
            }
        }

        @JavascriptInterface
        public String getLastGpsJson() {
            synchronized (gpsLock) {
                return lastGpsJson;
            }
        }
    }
}
