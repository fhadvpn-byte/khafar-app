package sa.gov.traffic.alaridah.khafar;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.DownloadManager;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.ConnectivityManager;
import android.net.NetworkCapabilities;
import android.net.Uri;
import android.net.http.SslError;
import android.os.Build;
import android.os.Bundle;
import android.os.CancellationSignal;
import android.os.Environment;
import android.os.ParcelFileDescriptor;
import android.print.PageRange;
import android.print.PrintAttributes;
import android.print.PrintDocumentAdapter;
import android.print.PrintDocumentInfo;
import android.print.PrintManager;
import android.provider.MediaStore;
import android.util.Base64;
import android.view.View;
import android.webkit.CookieManager;
import android.webkit.DownloadListener;
import android.webkit.JavascriptInterface;
import android.webkit.PermissionRequest;
import android.webkit.SslErrorHandler;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.Toast;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

public class MainActivity extends Activity {
    private static final String APP_URL = "https://khafar-app.streamlit.app/";
    private static final int REQ_FILE = 1001;
    private static final int REQ_CAMERA_PERM = 1002;

    private WebView webView;
    private LinearLayout offlinePanel;
    private ValueCallback<Uri[]> filePathCallback;
    private Uri cameraOutputUri;
    private String cameraOutputName;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
            getWindow().setStatusBarColor(Color.parseColor("#064E3B"));
        }

        webView = findViewById(R.id.webView);
        offlinePanel = findViewById(R.id.offlinePanel);
        Button btnRetry = findViewById(R.id.btnRetry);
        btnRetry.setOnClickListener(v -> loadApp());

        setupWebView();
        loadApp();
    }

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    private void setupWebView() {
        WebSettings s = webView.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setSupportMultipleWindows(false);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(true);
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
            public void onPageFinished(WebView view, String url) {
                injectPdfBridge();
            }

            @Override
            public void onReceivedError(WebView view, int errorCode, String description, String failingUrl) {
                if (failingUrl != null && failingUrl.startsWith(APP_URL)) {
                    showOffline(true);
                }
            }
        });

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView webView, ValueCallback<Uri[]> filePathCallback,
                                             FileChooserParams fileChooserParams) {
                MainActivity.this.filePathCallback = filePathCallback;
                openFileChooser(fileChooserParams != null && fileChooserParams.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE);
                return true;
            }

            @Override
            public void onPermissionRequest(final PermissionRequest request) {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP && request != null) {
                    request.grant(request.getResources());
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
                        + "if(win.B64){sendB64(win.B64,win.NAME||'report.pdf','chooser');resolve();return;}"
                        + "var f=(data&&data.files&&data.files[0])||null;"
                        + "if(f){blobToB64(f,(f.name||win.NAME||'report.pdf'),'chooser');resolve();return;}"
                        + "reject(new Error('no share data'));"
                        + "}catch(e){reject(e);}"
                        + "});};"
                        + "}"
                        + "}catch(e){}"
                        + "try{"
                        + "win.print=function(){"
                        + "if(win.B64){sendB64(win.B64,win.NAME||'report.pdf','chooser');return;}"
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
                        + "sendB64(win.B64||'',win.NAME||'report.pdf','chooser');"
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
        if (!isOnline()) {
            showOffline(true);
            return;
        }
        showOffline(false);
        webView.loadUrl(APP_URL);
    }

    private void showOffline(boolean show) {
        offlinePanel.setVisibility(show ? View.VISIBLE : View.GONE);
        webView.setVisibility(show ? View.GONE : View.VISIBLE);
    }

    private boolean isOnline() {
        try {
            ConnectivityManager cm = (ConnectivityManager) getSystemService(CONNECTIVITY_SERVICE);
            if (cm == null) return false;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                NetworkCapabilities caps = cm.getNetworkCapabilities(cm.getActiveNetwork());
                return caps != null && (
                        caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)
                                || caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)
                                || caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET)
                );
            }
            return cm.getActiveNetworkInfo() != null && cm.getActiveNetworkInfo().isConnected();
        } catch (Exception e) {
            return true;
        }
    }

    private void openFileChooser(boolean multiple) {
        Intent gallery = new Intent(Intent.ACTION_GET_CONTENT);
        gallery.addCategory(Intent.CATEGORY_OPENABLE);
        gallery.setType("*/*");
        gallery.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, multiple);
        gallery.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"image/*", "application/pdf", "*/*"});

        Intent chooser = Intent.createChooser(gallery, "اختر ملفاً أو التقط صورة");

        Intent camera = new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
        try {
            cameraOutputName = "camera_" + new SimpleDateFormat("yyyyMMdd_HHmmss", Locale.US).format(new Date()) + ".jpg";
            File out = PdfFileProvider.fileFor(this, cameraOutputName);
            if (out.exists()) {
                //noinspection ResultOfMethodCallIgnored
                out.delete();
            }
            //noinspection ResultOfMethodCallIgnored
            out.createNewFile();
            cameraOutputUri = PdfFileProvider.uriFor(this, cameraOutputName);
            camera.putExtra(MediaStore.EXTRA_OUTPUT, cameraOutputUri);
            camera.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
            chooser.putExtra(Intent.EXTRA_INITIAL_INTENTS, new Intent[]{camera});
        } catch (Exception ignored) {
            cameraOutputUri = null;
            cameraOutputName = null;
        }

        if (Build.VERSION.SDK_INT >= 23
                && checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.CAMERA}, REQ_CAMERA_PERM);
        }

        try {
            startActivityForResult(chooser, REQ_FILE);
        } catch (ActivityNotFoundException e) {
            if (filePathCallback != null) {
                filePathCallback.onReceiveValue(null);
                filePathCallback = null;
            }
            Toast.makeText(this, "لا يوجد تطبيق لاختيار الملفات", Toast.LENGTH_SHORT).show();
        }
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != REQ_FILE || filePathCallback == null) {
            return;
        }
        Uri[] result = null;
        if (resultCode == RESULT_OK) {
            if (data != null) {
                if (data.getClipData() != null) {
                    int n = data.getClipData().getItemCount();
                    result = new Uri[n];
                    for (int i = 0; i < n; i++) {
                        result[i] = data.getClipData().getItemAt(i).getUri();
                    }
                } else if (data.getData() != null) {
                    result = new Uri[]{data.getData()};
                }
            }
            if (result == null && cameraOutputUri != null) {
                File cam = cameraOutputName != null ? PdfFileProvider.fileFor(this, cameraOutputName) : null;
                if (cam != null && cam.exists() && cam.length() > 0) {
                    result = new Uri[]{cameraOutputUri};
                }
            }
        }
        filePathCallback.onReceiveValue(result);
        filePathCallback = null;
        cameraOutputUri = null;
        cameraOutputName = null;
    }

    @Override
    protected void onPause() {
        if (webView != null) {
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
        }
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
                    if ("download".equalsIgnoreCase(mode)) {
                        Uri dl = null;
                        try {
                            dl = saveBytesToPublicDownloads(bytes, pdf.getName());
                        } catch (Exception ignored) {
                        }
                        Toast.makeText(MainActivity.this, "✅ تم حفظ ملف PDF في التنزيلات", Toast.LENGTH_LONG).show();
                        showPdfChooser(pdf, pdf.getName(), dl);
                    } else {
                        showPdfChooser(pdf, pdf.getName());
                    }
                } catch (Exception e) {
                    Toast.makeText(MainActivity.this, "تعذر معالجة ملف PDF", Toast.LENGTH_SHORT).show();
                }
            });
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
    }
}
