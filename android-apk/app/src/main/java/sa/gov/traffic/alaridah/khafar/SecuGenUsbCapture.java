package sa.gov.traffic.alaridah.khafar;

import android.app.Activity;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.graphics.Bitmap;
import android.hardware.usb.UsbDevice;
import android.hardware.usb.UsbDeviceConnection;
import android.hardware.usb.UsbInterface;
import android.hardware.usb.UsbManager;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Base64;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.HashMap;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import SecuGen.FDxSDKPro.JSGFPLib;
import SecuGen.FDxSDKPro.SGDeviceInfoParam;
import SecuGen.FDxSDKPro.SGFDxDeviceName;
import SecuGen.FDxSDKPro.SGFDxErrorCode;

/**
 * التقاط بصمة SecuGen U20-AL عند الطلب فقط عبر USB OTG.
 * لا يشغّل خدمة خلفية دائمة، ويغلق العدسة فوراً بعد الالتقاط.
 * الاستدعاءات مطابقة لـ FDx SDK Pro FD Android v4.22:
 * JSGFPLib(Context, UsbManager)، Init(long)، OpenDevice(long)،
 * GetDeviceInfo، GetImage(byte[])، SetLedOn، CloseDevice، Close.
 */
final class SecuGenUsbCapture {
    static final int VENDOR_ID = 0x1162;
    static final int PRODUCT_U20_AL = 0x2370;
    static final int ALCOR_VENDOR_ID = 1423;
    static final int ALCORLINK_VENDOR_ID = 11391;
    static final String ACTION_USB_PERMISSION = "sa.gov.traffic.alaridah.khafar.USB_PERMISSION";

    static final String STATUS_IDLE = "IDLE";
    static final String STATUS_INITIALIZING = "INITIALIZING";
    static final String STATUS_READY = "READY";
    static final String STATUS_NO_DEVICE = "NO_DEVICE";
    static final String STATUS_DEVICE_FOUND_NEED_INIT = "DEVICE_FOUND_NEED_INIT";
    static final String STATUS_WAITING_PERMISSION = "WAITING_PERMISSION";
    static final String STATUS_WAIT_PERMISSION = "WAIT_PERMISSION";
    static final String STATUS_NOT_READY = "NOT_READY";
    static final String STATUS_CAPTURING = "CAPTURING";
    static final String STATUS_SUCCESS = "SUCCESS";
    static final String STATUS_NEED_PERMISSION = "NEED_PERMISSION";
    static final String STATUS_NO_FINGER = "NO_FINGER";
    static final String STATUS_ERROR = "ERROR";

    private static final int ERR_NO_DEVICE = 1002;
    private static final int ERR_PERMISSION = 1003;
    private static final int ERR_SDK_MISSING = 1001;
    private static final int ERR_CAPTURE = 1004;
    private static final int ERR_ALCOR_MISSING = 1005;
    private static final long PERMISSION_WAIT_MS = 20000L;
    private static final long CAPTURE_TIMEOUT_MS = 10000L;
    private static final long FINGER_POLL_MS = 60L;
    private static final long FINGER_SETTLE_MS = 160L;
    private static final long DRY_SKIN_ACCEPT_MS = 1100L;
    private static final long SENSOR_SETTLE_MS = 200L;
    private static final long OTG_RETRY_WAIT_MS = 200L;
    private static final String FIELD_CABLE_MSG =
            "⚠️ افصل سلك البصمة من الجوال وأعد شبكه ثم اضغط الزر";
    private static final String EMPTY_LENS_TIMEOUT_MSG =
            "انتهت المهلة (10 ثوانٍ) دون لمس العدسة — اضغط الزر ثم ضع الإبهام وسط الضوء الأخضر";
    private static final int FINGER_QUALITY_TOUCH = 11;
    private static final int FINGER_QUALITY_FAST = 24;
    private static final int FINGER_QUALITY_DRY = 14;
    private static final double FINGER_STD_FAST = 16.0;
    private static final int FINGER_DARK_CUT = 228;
    private static final double BLOCK_STD_MIN = 9.5;
    private static final double BLOCK_GRAD_MIN = 3.8;
    private static final double BLOCK_DARK_MIN = 0.06;
    private static final int DEVICE_RETRY_COUNT = 3;
    private static final long DEVICE_RETRY_MS = 350L;
    private static final long LAUNCH_PREWARM_DELAY_MS = 1000L;
    private static final int INK_R = 0;
    private static final int INK_G = 56;
    private static final int INK_B = 168;

    private static final int ERR_CANCELLED = 1006;
    private static final long CAMERA_CLOSE_WAIT_MS = 2500L;

    private final Activity activity;
    private final Context sdkContext;
    private final UsbManager usbManager;
    private final AtomicBoolean permissionGranted = new AtomicBoolean(false);
    private static final Object USB_LOCK = new Object();
    private static final ExecutorService USB_EXECUTOR = Executors.newSingleThreadExecutor(r -> {
        Thread thread = new Thread(r, "khafar-usb");
        thread.setDaemon(true);
        return thread;
    });
    private final Object sessionLock = new Object();
    private final Object captureLock = new Object();
    private CountDownLatch permissionLatch;
    private boolean receiverRegistered;
    private boolean usbWatchRegistered;
    private final AtomicBoolean deviceWaitRunning = new AtomicBoolean(false);
    private final AtomicBoolean launchPreWarmScheduled = new AtomicBoolean(false);
    private volatile boolean abortRequested;
    private JSGFPLib activeLib;
    private UsbDevice activeDevice;
    private Object activeAlcorCamera;
    private Handler mainHandler;
    private volatile boolean usbCableDetached;
    private volatile int lastProbeQuality;
    private volatile int lastProbeStdDev;
    private volatile boolean readerReady;
    private volatile boolean isReaderOpened;
    private volatile boolean initRequested;
    private volatile boolean lastInitFailed;
    private volatile String initStatusJson = statusJson(STATUS_IDLE, "", "");
    private volatile String lastOpenDiagnostic = "";

    private final BroadcastReceiver permissionReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            if (intent == null || !ACTION_USB_PERMISSION.equals(intent.getAction())) return;
            boolean granted = intent.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED, false);
            permissionGranted.set(granted);
            CountDownLatch latch = permissionLatch;
            if (latch != null) latch.countDown();
            if (!granted) {
                initRequested = false;
                markReaderClosed();
                lastInitFailed = true;
                initStatusJson = statusJson(STATUS_ERROR, "", "رُفض إذن USB لقارئ البصمة.");
                return;
            }
            if (initRequested) {
                postOnMain(SecuGenUsbCapture.this::beginReaderInitOnMain);
            }
        }
    };

    SecuGenUsbCapture(Activity activity) {
        this.activity = activity;
        this.sdkContext = new KhafarSdkContext(activity.getApplicationContext());
        this.usbManager = (UsbManager) activity.getSystemService(Context.USB_SERVICE);
        this.mainHandler = new Handler(Looper.getMainLooper());
    }

    void attachMainHandler(Handler handler) {
        if (handler != null) this.mainHandler = handler;
    }

    private final BroadcastReceiver usbAttachReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            if (intent == null) return;
            String action = intent.getAction();
            if (UsbManager.ACTION_USB_DEVICE_ATTACHED.equals(action)) {
                usbCableDetached = false;
                preWarmIfConnected();
            } else if (UsbManager.ACTION_USB_DEVICE_DETACHED.equals(action)) {
                if (findSecuGenDevice() != null) {
                    return;
                }
                usbCableDetached = true;
                isReaderOpened = false;
                readerReady = false;
                initRequested = false;
                initStatusJson = statusJson(STATUS_NO_DEVICE, "", "وصّل سلك البصمة بمنفذ الشحن أولاً");
                abortPendingSession();
                closeSessionOnDetach();
            }
        }
    };

    void register() {
        if (!receiverRegistered) {
            IntentFilter filter = new IntentFilter(ACTION_USB_PERMISSION);
            if (Build.VERSION.SDK_INT >= 33) {
                activity.registerReceiver(permissionReceiver, filter, Context.RECEIVER_NOT_EXPORTED);
            } else {
                activity.registerReceiver(permissionReceiver, filter);
            }
            receiverRegistered = true;
        }
        registerUsbWatch();
        scheduleLaunchPreWarm();
    }

    private void registerUsbWatch() {
        if (usbWatchRegistered) return;
        IntentFilter filter = new IntentFilter();
        filter.addAction(UsbManager.ACTION_USB_DEVICE_ATTACHED);
        filter.addAction(UsbManager.ACTION_USB_DEVICE_DETACHED);
        try {
            if (Build.VERSION.SDK_INT >= 33) {
                activity.registerReceiver(usbAttachReceiver, filter, Context.RECEIVER_EXPORTED);
            } else {
                activity.registerReceiver(usbAttachReceiver, filter);
            }
            usbWatchRegistered = true;
        } catch (Exception ignored) {
            usbWatchRegistered = false;
        }
    }

    void unregister() {
        if (usbWatchRegistered) {
            try {
                activity.unregisterReceiver(usbAttachReceiver);
            } catch (Exception ignored) {
            }
            usbWatchRegistered = false;
        }
        if (!receiverRegistered) return;
        try {
            activity.unregisterReceiver(permissionReceiver);
        } catch (Exception ignored) {
        }
        receiverRegistered = false;
    }

    boolean isWaitingForUsbPermission() {
        CountDownLatch latch = permissionLatch;
        return latch != null && latch.getCount() > 0 && !abortRequested;
    }

    void abortPendingSession() {
        abortRequested = true;
        CountDownLatch latch = permissionLatch;
        if (latch != null) latch.countDown();
        keepSessionLedOff();
    }

    String captureJson() {
        synchronized (captureLock) {
            abortRequested = false;
            register();
            try {
                UsbDevice device = findSecuGenDevice();
                if (device == null) {
                    return result(ERR_NO_DEVICE, "", "لم يُعثر على قارئ SecuGen عبر UsbManager ومنفذ OTG. صِل القارئ ثم أعد الضغط على زر التقاط البصمة.");
                }
                if (abortRequested) {
                    return result(ERR_CANCELLED, "", "أُلغي التقاط البصمة وأُغلق القارئ.");
                }
                if (!ensurePermission(device)) {
                    if (abortRequested) {
                        return result(ERR_CANCELLED, "", "أُلغي التقاط البصمة وأُغلق القارئ.");
                    }
                    return result(ERR_PERMISSION, "", "عُثر على قارئ SecuGen عبر UsbManager، لكن إذن USB رُفض. وافق على الطلب الظاهر ثم أعد المحاولة.");
                }
                return captureWithSdk(device);
            } catch (Throwable e) {
                return result(ERR_CAPTURE, "", friendlyFailure(e));
            } finally {
                keepSessionLedOff();
                unregister();
            }
        }
    }

    void releaseSdk() {
        abortPendingSession();
        synchronized (sessionLock) {
            closeSessionLocked();
        }
        markReaderClosed();
        initRequested = false;
        initStatusJson = statusJson(STATUS_IDLE, "", "");
    }

    static String failureJson(String message) {
        return statusJson(STATUS_ERROR, "", message == null ? "تعذر التقاط البصمة من قارئ SecuGen." : message);
    }

    static String statusJson(String status, String bmpBase64, String message) {
        try {
            JSONObject obj = new JSONObject();
            int errorCode = STATUS_SUCCESS.equals(status) || STATUS_READY.equals(status) ? 0 : ERR_CAPTURE;
            if (STATUS_NO_DEVICE.equals(status)) errorCode = ERR_NO_DEVICE;
            if (STATUS_WAITING_PERMISSION.equals(status)
                    || STATUS_WAIT_PERMISSION.equals(status)
                    || STATUS_NEED_PERMISSION.equals(status)) {
                errorCode = ERR_PERMISSION;
            }
            if (STATUS_NO_FINGER.equals(status)) errorCode = 54;
            obj.put("status", status == null ? STATUS_IDLE : status);
            obj.put("ErrorCode", errorCode);
            obj.put("BMPBase64", bmpBase64 == null ? "" : bmpBase64);
            obj.put("message", message == null ? "" : message);
            return obj.toString();
        } catch (Exception e) {
            return "{\"status\":\"ERROR\",\"ErrorCode\":1004,\"BMPBase64\":\"\",\"message\":\"تعذر تجهيز نتيجة البصمة\"}";
        }
    }

    static String idleJson() {
        return statusJson(STATUS_IDLE, "", "");
    }

    static String capturingJson() {
        return statusJson(STATUS_CAPTURING, "", "ضع الإبهام على العدسة");
    }

    static String notReadyJson() {
        return statusJson(STATUS_NOT_READY, "", FIELD_CABLE_MSG);
    }

    String getInitStatusJson() {
        return initStatusJson == null ? statusJson(STATUS_IDLE, "", "") : initStatusJson;
    }

    boolean isReaderReady() {
        return isReaderOpened && readerReady && activeLib != null;
    }

    boolean hasConnectedReader() {
        return findSecuGenDevice() != null || (isReaderOpened && activeLib != null);
    }

    private void markReaderClosed() {
        readerReady = false;
        isReaderOpened = false;
    }

    private void destroyBrokenSession() {
        lastInitFailed = true;
        if (usbCableDetached || findSecuGenDevice() == null) {
            closeSessionOnDetach();
            return;
        }
        keepSessionLedOff();
    }

    String lastOpenDiagnostic() {
        return lastOpenDiagnostic == null ? "" : lastOpenDiagnostic;
    }

    void requestAbort() {
        abortPendingSession();
    }

    void clearAbort() {
        abortRequested = false;
    }

    void closeSessionOnMain() {
        releaseSdk();
    }

    /**
     * تهيئة القارئ عند ضغط زر التشغيل فقط.
     * لا تنتظر الإذن بحاجز، وتعيد حالة فورية ثم تكمل الفتح على الخيط الرئيسي.
     */
    String checkReaderStatus() {
        if (isReaderOpened && readerReady && activeLib != null) {
            return STATUS_READY;
        }
        UsbDevice device = findSecuGenDevice();
        if (device == null) return STATUS_NO_DEVICE;
        if (usbManager == null || !usbManager.hasPermission(device)) return STATUS_WAIT_PERMISSION;
        return STATUS_DEVICE_FOUND_NEED_INIT;
    }

    void preWarmIfConnected() {
        new Thread(() -> {
            UsbDevice device = findReaderDeviceWithRetry();
            if (device == null || abortRequested) return;
            postOnMain(SecuGenUsbCapture.this::startReaderInit);
        }, "khafar-secugen-prewarm").start();
    }

    private void scheduleLaunchPreWarm() {
        if (!launchPreWarmScheduled.compareAndSet(false, true)) return;
        Handler handler = mainHandler != null ? mainHandler : new Handler(Looper.getMainLooper());
        handler.postDelayed(this::preWarmIfConnected, LAUNCH_PREWARM_DELAY_MS);
    }

    String checkReaderStatusJson() {
        String status = checkReaderStatus();
        if (STATUS_READY.equals(status)) {
            return statusJson(STATUS_READY, "", "البصمة جاهزة");
        }
        if (STATUS_WAIT_PERMISSION.equals(status)) {
            return statusJson(STATUS_WAIT_PERMISSION, "", "وافق على إذن USB ثم سيشتغل تلقائياً...");
        }
        if (STATUS_DEVICE_FOUND_NEED_INIT.equals(status)) {
            return statusJson(STATUS_DEVICE_FOUND_NEED_INIT, "", "عُثر على قارئ البصمة وجارٍ التهيئة");
        }
        return statusJson(STATUS_NO_DEVICE, "", "وصّل سلك البصمة بمنفذ الشحن أولاً");
    }

    private void startDeviceWaitThenInit() {
        if (!deviceWaitRunning.compareAndSet(false, true)) return;
        initRequested = true;
        initStatusJson = statusJson(STATUS_INITIALIZING, "", "جاري البحث عن قارئ البصمة...");
        new Thread(() -> {
            try {
                UsbDevice device = findReaderDeviceWithRetry();
                if (device != null) {
                    postOnMain(SecuGenUsbCapture.this::startReaderInit);
                    return;
                }
                initRequested = false;
                initStatusJson = statusJson(STATUS_NO_DEVICE, "", "وصّل سلك البصمة بمنفذ الشحن أولاً");
            } finally {
                deviceWaitRunning.set(false);
            }
        }, "khafar-secugen-wait-device").start();
    }

    String startReaderInit() {
        register();
        abortRequested = false;
        if (isReaderOpened && readerReady && activeLib != null) {
            initStatusJson = statusJson(STATUS_READY, "", "البصمة جاهزة");
            return initStatusJson;
        }
        UsbDevice device = findSecuGenDevice();
        if (device == null) {
            startDeviceWaitThenInit();
            return initStatusJson;
        }
        if (usbManager == null || !usbManager.hasPermission(device)) {
            initRequested = true;
            markReaderClosed();
            requestUsbPermissionAsync(device);
            initStatusJson = statusJson(
                    STATUS_WAIT_PERMISSION,
                    "",
                    "وافق على إذن USB ثم سيشتغل تلقائياً..."
            );
            return initStatusJson;
        }
        destroyBrokenSession();
        lastInitFailed = false;
        initRequested = true;
        initStatusJson = statusJson(STATUS_INITIALIZING, "", "جاري تشغيل البصمة...");
        postOnMain(this::beginReaderInitOnMain);
        return initStatusJson;
    }

    boolean turnLedOn() {
        JSGFPLib lib = activeLib;
        if (!isReaderReady() || lib == null) return false;
        try {
            usbSetLedOn(lib, true);
            return true;
        } catch (Throwable ignored) {
            return false;
        }
    }

    void standbyAfterCapture() {
        JSGFPLib lib = activeLib;
        if (lib == null) {
            markReaderClosed();
            return;
        }
        try {
            usbSetLedOn(lib, false);
        } catch (Throwable ignored) {
        }
        if (isReaderOpened && activeLib != null) {
            readerReady = true;
        } else {
            markReaderClosed();
        }
    }

    /** التقاط بعد نجاح التشغيل: إضاءة، قراءة بمنطق 1.9.9، ثم إطفاء فوري مع إبقاء الجلسة. */
    String readFingerprint() {
        synchronized (captureLock) {
            abortRequested = false;
            boolean openedNow = !(isReaderOpened && activeLib != null);
            if (!ensureReaderOpenedForCapture()) {
                markReaderClosed();
                return captureOpenFailureJson();
            }
            if (openedNow) {
                sleepQuiet(SENSOR_SETTLE_MS);
            }
            JSGFPLib lib = activeLib;
            UsbDevice device = activeDevice;
            try {
                if (!isReaderOpened || lib == null) {
                    if (!silentReinitOnce()) {
                        markReaderClosed();
                        return captureOpenFailureJson();
                    }
                    lib = activeLib;
                    device = activeDevice;
                    sleepQuiet(SENSOR_SETTLE_MS);
                }
                enableSmartCapture(lib);
                try {
                    usbSetLedOn(lib, true);
                } catch (Throwable pingFail) {
                    if (!silentReinitOnce() || activeLib == null) {
                        markReaderClosed();
                        return captureOpenFailureJson();
                    }
                    lib = activeLib;
                    device = activeDevice;
                    enableSmartCapture(lib);
                    sleepQuiet(SENSOR_SETTLE_MS);
                    usbSetLedOn(lib, true);
                }
                SGDeviceInfoParam info = new SGDeviceInfoParam();
                usbGetDeviceInfo(lib, info);
                int[] frame = officialFrameSize(device, info.imageWidth, info.imageHeight);
                int width = frame[0];
                int height = frame[1];
                byte[] raw = new byte[Math.max(1, width * height)];
                long captured = captureImageWithWatchdog(lib, raw, width, height);
                if (abortRequested) {
                    return statusJson(STATUS_ERROR, "", "أُلغي التقاط البصمة.");
                }
                if (captured == SGFDxErrorCode.SGFDX_ERROR_TIME_OUT) {
                    return statusJson(STATUS_NO_FINGER, "", emptyLensTimeoutMessage());
                }
                if (captured == SGFDxErrorCode.SGFDX_ERROR_DEV_ALREADY_OPEN) {
                    return statusJson(STATUS_ERROR, "", "القارئ مشغول — أعد الضغط بعد لحظة.");
                }
                if (captured != SGFDxErrorCode.SGFDX_ERROR_NONE) {
                    return statusJson(STATUS_ERROR, "", "فشل التقاط صورة البصمة من قارئ SecuGen.");
                }
                if (isBlankImage(raw)) {
                    return statusJson(STATUS_ERROR, "", emptyLensTimeoutMessage());
                }
                String pngUrl = grayToBluePngDataUrl(raw, width, height);
                if (pngUrl == null || pngUrl.trim().isEmpty()) {
                    return statusJson(STATUS_ERROR, "", "تعذر تجهيز صورة البصمة. أعد الضغط ثم ضع الإبهام وسط العدسة.");
                }
                readerReady = true;
                isReaderOpened = true;
                return statusJson(STATUS_SUCCESS, pngUrl, "تم التقاط البصمة.");
            } catch (Throwable e) {
                if (isClassNotFound(e)) {
                    return statusJson(STATUS_ERROR, "", missingLibraryMessage(device, "com.alcorlink.camera.AlDevManager"));
                }
                return statusJson(STATUS_ERROR, "", captureCatchMessage(e));
            } finally {
                try {
                    if (lib != null) usbSetLedOn(lib, false);
                    else keepSessionLedOff();
                } catch (Throwable ignored) {
                }
            }
        }
    }

    private boolean ensureReaderOpenedForCapture() {
        if (isReaderOpened && activeLib != null) {
            try {
                usbSetLedOn(activeLib, false);
                return true;
            } catch (Throwable ignored) {
                return silentReinitOnce();
            }
        }
        return silentReinitOnce();
    }

    private String readFingerprintAfterReopen() {
        JSGFPLib lib = activeLib;
        UsbDevice device = activeDevice;
        if (!isReaderOpened || lib == null) {
            return statusJson(STATUS_ERROR, "", FIELD_CABLE_MSG);
        }
        try {
            enableSmartCapture(lib);
            usbSetLedOn(lib, true);
            SGDeviceInfoParam info = new SGDeviceInfoParam();
            usbGetDeviceInfo(lib, info);
            int[] frame = officialFrameSize(device, info.imageWidth, info.imageHeight);
            int width = frame[0];
            int height = frame[1];
            byte[] raw = new byte[Math.max(1, width * height)];
            long captured = captureImageWithWatchdog(lib, raw, width, height);
            if (captured == SGFDxErrorCode.SGFDX_ERROR_TIME_OUT) {
                return statusJson(STATUS_NO_FINGER, "", emptyLensTimeoutMessage());
            }
            if (captured != SGFDxErrorCode.SGFDX_ERROR_NONE) {
                return statusJson(STATUS_ERROR, "", "فشل التقاط صورة البصمة من قارئ SecuGen.");
            }
            if (isBlankImage(raw)) {
                return statusJson(STATUS_ERROR, "", emptyLensTimeoutMessage());
            }
            String pngUrl = grayToBluePngDataUrl(raw, width, height);
            if (pngUrl == null || pngUrl.trim().isEmpty()) {
                return statusJson(STATUS_ERROR, "", "تعذر تجهيز صورة البصمة. أعد الضغط ثم ضع الإبهام وسط العدسة.");
            }
            readerReady = true;
            isReaderOpened = true;
            return statusJson(STATUS_SUCCESS, pngUrl, "تم التقاط البصمة.");
        } catch (Throwable retryFail) {
            return statusJson(STATUS_ERROR, "", captureCatchMessage(retryFail));
        } finally {
            try {
                if (lib != null) usbSetLedOn(lib, false);
            } catch (Throwable ignored) {
            }
        }
    }

    private boolean silentReinitOnce() {
        UsbDevice device = findSecuGenDevice();
        if (device == null) {
            device = findReaderDeviceWithRetry();
        }
        if (device == null || usbManager == null || !usbManager.hasPermission(device)) {
            destroyBrokenSession();
            return false;
        }
        if (activeLib != null && !usbCableDetached) {
            try {
                usbOpenDevice(activeLib);
                readerReady = true;
                isReaderOpened = true;
                lastInitFailed = false;
                return true;
            } catch (Throwable ignored) {
            }
        }
        lastInitFailed = false;
        OpenAttempt opened = openSdkWithAkxusRetry(device);
        if (!opened.ok || opened.lib == null) {
            destroyBrokenSession();
            lastOpenDiagnostic = opened.message;
            return false;
        }
        SGDeviceInfoParam info = new SGDeviceInfoParam();
        try {
            usbGetDeviceInfo(opened.lib, info);
        } catch (Throwable ignored) {
        }
        if (info.imageWidth <= 0 || info.imageHeight <= 0) {
            destroyBrokenSession();
            lastOpenDiagnostic = "INVALID_SENSOR_SIZE";
            return false;
        }
        readerReady = true;
        isReaderOpened = true;
        lastInitFailed = false;
        lastOpenDiagnostic = "READY " + info.imageWidth + "x" + info.imageHeight;
        initStatusJson = statusJson(STATUS_READY, "", "البصمة جاهزة");
        return true;
    }

    private static boolean isFatalUsbFailure(Throwable error) {
        Throwable current = error;
        while (current != null) {
            if (current instanceof NullPointerException) return true;
            String msg = current.getMessage();
            String name = current.getClass().getName();
            if (msg != null) {
                String low = msg.toLowerCase();
                if (low.contains("usb") || msg.contains("SgSetSensorResetInit") || msg.contains("AKXUS")) {
                    return true;
                }
            }
            if (name.contains("alcorlink") || name.contains("Usb")) return true;
            current = current.getCause();
        }
        return false;
    }

    private void beginReaderInitOnMain() {
        if (!initRequested && isReaderReady()) return;
        initStatusJson = statusJson(STATUS_INITIALIZING, "", "جاري تشغيل البصمة...");
        markReaderClosed();
        try {
            UsbDevice device = findSecuGenDevice();
            if (device == null) {
                initRequested = false;
                destroyBrokenSession();
                initStatusJson = statusJson(STATUS_NO_DEVICE, "", "وصّل سلك البصمة بمنفذ الشحن أولاً");
                return;
            }
            if (usbManager == null || !usbManager.hasPermission(device)) {
                initRequested = true;
                requestUsbPermissionAsync(device);
                initStatusJson = statusJson(
                        STATUS_WAIT_PERMISSION,
                        "",
                        "وافق على إذن USB ثم سيشتغل تلقائياً..."
                );
                return;
            }
            if (activeLib == null || !readerReady) {
                keepSessionLedOff();
            }
            OpenAttempt opened = openSdkWithAkxusRetry(device);
            if (!opened.ok || opened.lib == null) {
                initRequested = false;
                lastInitFailed = true;
                lastOpenDiagnostic = opened.message;
                initStatusJson = statusJson(STATUS_ERROR, "", arabicOpenMessage(opened.message));
                destroyBrokenSession();
                return;
            }
            JSGFPLib lib = opened.lib;
            SGDeviceInfoParam info = new SGDeviceInfoParam();
            try {
                usbGetDeviceInfo(lib, info);
            } catch (Throwable ignored) {
            }
            if (info.imageWidth <= 0 || info.imageHeight <= 0) {
                initRequested = false;
                lastInitFailed = true;
                lastOpenDiagnostic = "INVALID_SENSOR_SIZE";
                initStatusJson = statusJson(STATUS_ERROR, "", "تعذر قراءة أبعاد حساس البصمة بعد فتح القارئ.");
                destroyBrokenSession();
                return;
            }
            try {
                usbSetLedOn(lib, false);
            } catch (Throwable ignored) {
            }
            readerReady = true;
            isReaderOpened = true;
            lastInitFailed = false;
            initRequested = false;
            lastOpenDiagnostic = "READY " + info.imageWidth + "x" + info.imageHeight;
            initStatusJson = statusJson(STATUS_READY, "", "البصمة جاهزة");
        } catch (Throwable t) {
            initRequested = false;
            lastInitFailed = true;
            lastOpenDiagnostic = diagnosticMsg(t);
            initStatusJson = statusJson(STATUS_ERROR, "", isAkxusFailure(t) ? FIELD_CABLE_MSG : "تعذر تشغيل قارئ البصمة.");
            destroyBrokenSession();
        }
    }

    private void requestUsbPermissionAsync(UsbDevice device) {
        if (usbManager == null || device == null) return;
        permissionGranted.set(false);
        activity.runOnUiThread(() -> {
            try {
                int flags = PendingIntent.FLAG_UPDATE_CURRENT;
                if (Build.VERSION.SDK_INT >= 34) {
                    flags |= PendingIntent.FLAG_IMMUTABLE;
                } else if (Build.VERSION.SDK_INT >= 31) {
                    flags |= PendingIntent.FLAG_MUTABLE;
                }
                Intent intent = new Intent(ACTION_USB_PERMISSION);
                intent.setPackage(activity.getPackageName());
                PendingIntent pi = PendingIntent.getBroadcast(activity, 0, intent, flags);
                usbManager.requestPermission(device, pi);
            } catch (Exception ignored) {
            }
        });
    }

    private void postOnMain(Runnable task) {
        if (task == null) return;
        Handler handler = mainHandler;
        if (handler == null) {
            activity.runOnUiThread(task);
            return;
        }
        if (Looper.myLooper() == handler.getLooper()) {
            task.run();
        } else {
            handler.post(task);
        }
    }

    private boolean looksLikeFingerprintDevice(UsbDevice device) {
        if (device == null) return false;
        int vendor = device.getVendorId();
        if (vendor == VENDOR_ID || vendor == ALCOR_VENDOR_ID || vendor == ALCORLINK_VENDOR_ID) {
            return true;
        }
        String blob = "";
        try {
            blob = String.valueOf(device.getDeviceName()) + " "
                    + String.valueOf(device.getManufacturerName()) + " "
                    + String.valueOf(device.getProductName());
        } catch (Throwable ignored) {
            blob = String.valueOf(device.getDeviceName());
        }
        String low = blob.toLowerCase();
        return low.contains("secugen") || low.contains("alcor") || low.contains("biometric");
    }

    private UsbDevice findSecuGenDevice() {
        if (usbManager == null) return null;
        HashMap<String, UsbDevice> devices = usbManager.getDeviceList();
        if (devices == null || devices.isEmpty()) return null;
        UsbDevice namedFallback = null;
        UsbDevice anyUsb = null;
        for (UsbDevice device : devices.values()) {
            if (device == null) continue;
            if (anyUsb == null) anyUsb = device;
            if (!looksLikeFingerprintDevice(device)) continue;
            if (device.getVendorId() == VENDOR_ID && device.getProductId() == PRODUCT_U20_AL) {
                return device;
            }
            if (namedFallback == null) namedFallback = device;
        }
        return namedFallback != null ? namedFallback : anyUsb;
    }

    private UsbDevice findReaderDeviceWithRetry() {
        for (int attempt = 0; attempt < DEVICE_RETRY_COUNT; attempt++) {
            UsbDevice device = findSecuGenDevice();
            if (device != null) return device;
            if (attempt + 1 >= DEVICE_RETRY_COUNT) break;
            try {
                Thread.sleep(DEVICE_RETRY_MS);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                break;
            }
        }
        return findSecuGenDevice();
    }

    private boolean ensurePermission(UsbDevice device) throws InterruptedException {
        if (usbManager.hasPermission(device)) return true;
        permissionGranted.set(false);
        permissionLatch = new CountDownLatch(1);
        activity.runOnUiThread(() -> {
            try {
                int flags = PendingIntent.FLAG_UPDATE_CURRENT;
                // مطابقة طلب إذن USB في نموذج SecuGen v4.22: IMMUTABLE من أندرويد 14.
                if (Build.VERSION.SDK_INT >= 34) {
                    flags |= PendingIntent.FLAG_IMMUTABLE;
                } else if (Build.VERSION.SDK_INT >= 31) {
                    flags |= PendingIntent.FLAG_MUTABLE;
                }
                Intent intent = new Intent(ACTION_USB_PERMISSION);
                intent.setPackage(activity.getPackageName());
                PendingIntent pi = PendingIntent.getBroadcast(activity, 0, intent, flags);
                usbManager.requestPermission(device, pi);
            } catch (Exception e) {
                permissionGranted.set(false);
                CountDownLatch latch = permissionLatch;
                if (latch != null) latch.countDown();
            }
        });
        boolean finished = permissionLatch.await(PERMISSION_WAIT_MS, TimeUnit.MILLISECONDS);
        if (!finished) return usbManager.hasPermission(device);
        return permissionGranted.get() || usbManager.hasPermission(device);
    }

    private static String missingLibraryMessage(UsbDevice device, String missingClass) {
        String reader = "SecuGen Hamster Pro 20";
        if (device != null) {
            reader += " (USB " + device.getVendorId() + ":" + device.getProductId() + ")";
        }
        return "عُثر على قارئ " + reader + " عبر UsbManager ومُنح إذن USB، لكن مكتبة الكاميرا غير مكتملة داخل التطبيق. تعذر التقاط البصمة.";
    }

    private static boolean isClassNotFound(Throwable error) {
        Throwable current = error;
        while (current != null) {
            if (current instanceof ClassNotFoundException) {
                return true;
            }
            current = current.getCause();
        }
        return false;
    }

    private static String friendlyFailure(Throwable error) {
        if (isClassNotFound(error)) {
            return "عُثر على قارئ SecuGen عبر UsbManager، لكن مكتبة الكاميرا غير محمّلة داخل التطبيق. تعذر التقاط البصمة.";
        }
        return "تعذر التقاط البصمة من قارئ SecuGen.";
    }

    private String captureCatchMessage(Throwable error) {
        if (!hasUsbReaderListed()) {
            return "وصّل سلك البصمة بمنفذ الشحن أولاً";
        }
        if (isClassNotFound(error)) {
            return "عُثر على قارئ SecuGen عبر UsbManager، لكن مكتبة الكاميرا غير محمّلة داخل التطبيق. تعذر التقاط البصمة.";
        }
        return "تعذر التقاط البصمة من قارئ SecuGen.";
    }

    private boolean hasUsbReaderListed() {
        try {
            if (usbManager == null) return false;
            HashMap<String, UsbDevice> devices = usbManager.getDeviceList();
            return devices != null && !devices.isEmpty() && findSecuGenDevice() != null;
        } catch (Throwable ignored) {
            return false;
        }
    }

    private String captureWithSdk(UsbDevice device) {
        synchronized (sessionLock) {
            try {
                if (abortRequested) {
                    return result(ERR_CANCELLED, "", "أُلغي التقاط البصمة وأُغلق القارئ.");
                }
                OpenAttempt opened = openSdkWithAkxusRetry(device);
                if (opened.cancelled) {
                    return result(ERR_CANCELLED, "", "أُلغي التقاط البصمة وأُغلق القارئ.");
                }
                if (!opened.ok) {
                    return result(opened.errorCode, "", opened.message);
                }
                JSGFPLib lib = opened.lib;
                usbSetLedOn(lib, true);

                SGDeviceInfoParam info = new SGDeviceInfoParam();
                usbGetDeviceInfo(lib, info);
                int[] frame = officialFrameSize(device, info.imageWidth, info.imageHeight);
                int width = frame[0];
                int height = frame[1];
                byte[] raw = new byte[Math.max(1, width * height)];
                long captured = captureImageWithWatchdog(lib, raw, width, height);
                if (abortRequested) {
                    return result(ERR_CANCELLED, "", "أُلغي التقاط البصمة وأُغلق القارئ.");
                }
                if (captured == SGFDxErrorCode.SGFDX_ERROR_TIME_OUT) {
                    return result(54, "", emptyLensTimeoutMessage());
                }
                if (captured == SGFDxErrorCode.SGFDX_ERROR_DEV_ALREADY_OPEN) {
                    return result(59, "", "القارئ مشغول — أعد الضغط بعد لحظة.");
                }
                if (captured != SGFDxErrorCode.SGFDX_ERROR_NONE) {
                    return result((int) captured, "", "فشل التقاط صورة البصمة من قارئ SecuGen.");
                }
                if (isBlankImage(raw)) {
                    return result(ERR_CAPTURE, "", "عادت صورة البصمة فارغة بسبب تعليق منفذ القارئ.");
                }
                String pngUrl = grayToBluePngDataUrl(raw, width, height);
                if (pngUrl == null || pngUrl.trim().isEmpty()) {
                    return result(ERR_CAPTURE, "", "عادت صورة البصمة فارغة بسبب تعليق منفذ القارئ.");
                }
                return result(0, pngUrl, "تم التقاط البصمة.");
            } catch (Throwable e) {
                if (isClassNotFound(e)) {
                    return result(ERR_ALCOR_MISSING, "", missingLibraryMessage(device, "com.alcorlink.camera.AlDevManager"));
                }
                return result(ERR_CAPTURE, "", friendlyFailure(e));
            } finally {
                keepSessionLedOff();
            }
        }
    }

    private long captureImageWithWatchdog(JSGFPLib lib, byte[] raw, int width, int height) {
        final long[] box = {SGFDxErrorCode.SGFDX_ERROR_TIME_OUT};
        final Throwable[] thrown = {null};
        Thread worker = new Thread(() -> {
            try {
                box[0] = pollFingerImage(lib, raw, width, height);
            } catch (Throwable captureError) {
                thrown[0] = captureError;
                box[0] = SGFDxErrorCode.SGFDX_ERROR_TIME_OUT;
            }
        }, "khafar-secugen-getimage");
        worker.start();
        try {
            worker.join(CAPTURE_TIMEOUT_MS + DRY_SKIN_ACCEPT_MS + 2500L);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
        if (worker.isAlive()) {
            abortRequested = true;
            try {
                usbSetLedOn(lib, false);
            } catch (Throwable ignored) {
            }
            try {
                worker.join(800L);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
            return ERR_CAPTURE;
        }
        if (thrown[0] != null) {
            if (thrown[0] instanceof RuntimeException) {
                throw (RuntimeException) thrown[0];
            }
            if (thrown[0] instanceof Error) {
                throw (Error) thrown[0];
            }
            throw new RuntimeException(thrown[0]);
        }
        return box[0];
    }

    private String emptyLensTimeoutMessage() {
        return EMPTY_LENS_TIMEOUT_MSG + " (q=" + lastProbeQuality + ", sd=" + lastProbeStdDev + ")";
    }

    private long pollFingerImage(JSGFPLib lib, byte[] raw, int width, int height) {
        long startedAt = SystemClock.elapsedRealtime();
        long deadline = startedAt + CAPTURE_TIMEOUT_MS;
        int[] qualityBox = new int[1];
        byte[] bestBuffer = null;
        int bestQuality = -1;
        double bestStdDev = 0;
        double bestScore = Double.NEGATIVE_INFINITY;
        long firstTouchMs = 0L;
        boolean reopenedOnce = false;
        boolean firstFrame = true;
        lastProbeQuality = 0;
        lastProbeStdDev = 0;
        try {
            while (!abortRequested && SystemClock.elapsedRealtime() < deadline) {
                long got = usbGetImage(lib, raw);
                if (got != SGFDxErrorCode.SGFDX_ERROR_NONE) {
                    if (firstFrame && !reopenedOnce && !usbCableDetached) {
                        reopenedOnce = true;
                        reopenCaptureDeviceOnce(lib);
                        firstFrame = false;
                        continue;
                    }
                    if (got == SGFDxErrorCode.SGFDX_ERROR_DEV_ALREADY_OPEN && reopenedOnce) {
                        return got;
                    }
                    sleepQuiet(FINGER_POLL_MS);
                    continue;
                }
                firstFrame = false;
                if (isBlankImage(raw)) {
                    sleepQuiet(FINGER_POLL_MS);
                    continue;
                }
                qualityBox[0] = 0;
                try {
                    usbGetImageQuality(lib, width, height, raw, qualityBox);
                } catch (Throwable ignored) {
                    qualityBox[0] = 0;
                }
                int quality = qualityBox[0];
                FrameStats stats = analyzeLensGrid(raw, width, height);
                if (quality > lastProbeQuality) lastProbeQuality = quality;
                if (stats.maxStdDev > lastProbeStdDev) lastProbeStdDev = (int) Math.round(stats.maxStdDev);
                boolean fingerPresent = quality >= FINGER_QUALITY_TOUCH
                        || (stats.maxStdDev >= BLOCK_STD_MIN
                        && stats.maxRidgeGrad >= BLOCK_GRAD_MIN
                        && stats.maxDarkRatio >= BLOCK_DARK_MIN);
                if (fingerPresent) {
                    double score = (quality * 2.0) + stats.maxStdDev + stats.maxRidgeGrad;
                    if (bestBuffer == null || score > bestScore) {
                        bestScore = score;
                        bestQuality = quality;
                        bestStdDev = stats.maxStdDev;
                        bestBuffer = raw.clone();
                    }
                    if (firstTouchMs == 0L) {
                        firstTouchMs = SystemClock.elapsedRealtime();
                        deadline = Math.max(deadline, firstTouchMs + DRY_SKIN_ACCEPT_MS + 200L);
                    }
                }
                if (bestBuffer != null && firstTouchMs > 0L) {
                    long contactElapsed = SystemClock.elapsedRealtime() - firstTouchMs;
                    boolean clear = bestQuality >= FINGER_QUALITY_FAST
                            || (bestQuality >= FINGER_QUALITY_DRY && bestStdDev >= FINGER_STD_FAST);
                    if (contactElapsed >= FINGER_SETTLE_MS
                            && (clear || contactElapsed >= DRY_SKIN_ACCEPT_MS)) {
                        System.arraycopy(bestBuffer, 0, raw, 0, Math.min(bestBuffer.length, raw.length));
                        return SGFDxErrorCode.SGFDX_ERROR_NONE;
                    }
                }
                sleepQuiet(FINGER_POLL_MS);
            }
            return SGFDxErrorCode.SGFDX_ERROR_TIME_OUT;
        } finally {
            try {
                usbSetLedOn(lib, false);
            } catch (Throwable ignored) {
            }
        }
    }

    private void reopenCaptureDeviceOnce(JSGFPLib lib) {
        if (lib == null) return;
        try {
            usbSetLedOn(lib, false);
        } catch (Throwable ignored) {
        }
        try {
            usbCloseDevice(lib);
        } catch (Throwable ignored) {
        }
        sleepQuiet(200L);
        try {
            usbInit(lib);
        } catch (Throwable ignored) {
        }
        try {
            usbOpenDevice(lib);
        } catch (Throwable ignored) {
        }
        try {
            usbSetLedOn(lib, true);
        } catch (Throwable ignored) {
        }
    }

    private static void enableSmartCapture(JSGFPLib lib) {
        if (lib == null) return;
        try {
            Method method = lib.getClass().getMethod("SetSmartCapture", boolean.class);
            method.invoke(lib, true);
        } catch (Throwable ignored) {
        }
    }

    private static final class FrameStats {
        final double maxStdDev;
        final double maxRidgeGrad;
        final double maxDarkRatio;

        FrameStats(double maxStdDev, double maxRidgeGrad, double maxDarkRatio) {
            this.maxStdDev = maxStdDev;
            this.maxRidgeGrad = maxRidgeGrad;
            this.maxDarkRatio = maxDarkRatio;
        }
    }

    private static int grayAt(byte[] raw, int width, int height, int x, int y) {
        if (raw == null || x < 0 || y < 0 || x >= width || y >= height) return 255;
        int index = y * width + x;
        if (index < 0 || index >= raw.length) return 255;
        return raw[index] & 0xFF;
    }

    private static FrameStats analyzeLensGrid(byte[] raw, int width, int height) {
        if (raw == null || width < 6 || height < 6) {
            return new FrameStats(0, 0, 0);
        }
        int x0 = Math.max(0, (width * 10) / 100);
        int x1 = Math.min(width, (width * 90) / 100);
        int y0 = Math.max(0, (height * 10) / 100);
        int y1 = Math.min(height, (height * 90) / 100);
        int blockW = Math.max(2, (x1 - x0) / 3);
        int blockH = Math.max(2, (y1 - y0) / 3);
        double maxStd = 0;
        double maxGrad = 0;
        double maxDark = 0;
        for (int by = 0; by < 3; by++) {
            for (int bx = 0; bx < 3; bx++) {
                int left = x0 + bx * blockW;
                int top = y0 + by * blockH;
                int right = bx == 2 ? x1 : Math.min(x1, left + blockW);
                int bottom = by == 2 ? y1 : Math.min(y1, top + blockH);
                int count = 0;
                int dark = 0;
                int gradCount = 0;
                double sum = 0;
                double sumSq = 0;
                double gradSum = 0;
                for (int y = top; y < bottom; y++) {
                    for (int x = left; x < right; x++) {
                        int px = grayAt(raw, width, height, x, y);
                        count += 1;
                        sum += px;
                        sumSq += (double) px * px;
                        if (px < FINGER_DARK_CUT) dark += 1;
                        if (x + 2 < right && y + 2 < bottom) {
                            int rightPx = grayAt(raw, width, height, x + 2, y);
                            int downPx = grayAt(raw, width, height, x, y + 2);
                            gradSum += Math.abs(px - rightPx) + Math.abs(px - downPx);
                            gradCount += 1;
                        }
                    }
                }
                if (count <= 0) continue;
                double mean = sum / count;
                double variance = Math.max(0, (sumSq / count) - (mean * mean));
                double stdDev = Math.sqrt(variance);
                double ridgeGrad = gradCount > 0 ? gradSum / gradCount : 0;
                double darkRatio = (double) dark / (double) count;
                if (stdDev > maxStd) maxStd = stdDev;
                if (ridgeGrad > maxGrad) maxGrad = ridgeGrad;
                if (darkRatio > maxDark) maxDark = darkRatio;
            }
        }
        return new FrameStats(maxStd, maxGrad, maxDark);
    }

    private static boolean isBlankImage(byte[] raw) {
        if (raw == null || raw.length == 0) return true;
        for (byte value : raw) {
            if (value != 0) return false;
        }
        return true;
    }

    static String grayToBluePngDataUrl(byte[] gray, int width, int height) {
        if (gray == null || gray.length == 0 || width <= 0 || height <= 0) return "";
        int count = width * height;
        if (count <= 0) return "";
        int[] hist = new int[256];
        int samples = 0;
        int x0 = Math.max(0, (width * 10) / 100);
        int x1 = Math.min(width, (width * 90) / 100);
        int y0 = Math.max(0, (height * 10) / 100);
        int y1 = Math.min(height, (height * 90) / 100);
        for (int y = y0; y < y1; y++) {
            int row = y * width;
            for (int x = x0; x < x1; x++) {
                int index = row + x;
                if (index < 0 || index >= gray.length) continue;
                hist[gray[index] & 0xFF] += 1;
                samples += 1;
            }
        }
        if (samples <= 0) return "";
        int glass = percentileFromHist(hist, samples, 0.90);
        int ridge = percentileFromHist(hist, samples, 0.18);
        float span = Math.max(18f, glass - ridge);
        int[] pixels = new int[count];
        int active = 0;
        for (int i = 0; i < count; i++) {
            int lum = i < gray.length ? (gray[i] & 0xFF) : 255;
            if (lum >= glass - 1) {
                pixels[i] = 0;
                continue;
            }
            float soft = (glass - lum) / span;
            if (soft > 1f) soft = 1f;
            soft = (float) Math.pow(soft, 0.72);
            int alpha = Math.round(soft * 255f);
            if (alpha <= 0) {
                pixels[i] = 0;
                continue;
            }
            active += 1;
            pixels[i] = (alpha << 24) | (INK_R << 16) | (INK_G << 8) | INK_B;
        }
        if (active <= 0) return "";
        Bitmap bitmap = Bitmap.createBitmap(pixels, width, height, Bitmap.Config.ARGB_8888);
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        try {
            if (!bitmap.compress(Bitmap.CompressFormat.PNG, 100, out)) {
                return "";
            }
            String b64 = Base64.encodeToString(out.toByteArray(), Base64.NO_WRAP);
            if (b64 == null || b64.trim().isEmpty()) return "";
            return "data:image/png;base64," + b64;
        } finally {
            bitmap.recycle();
        }
    }

    private static int percentileFromHist(int[] hist, int samples, double ratio) {
        if (hist == null || samples <= 0) return 255;
        int target = Math.max(1, (int) Math.round(samples * ratio));
        int seen = 0;
        for (int value = 0; value < hist.length; value++) {
            seen += hist[value];
            if (seen >= target) return value;
        }
        return 255;
    }

    private OpenAttempt openSdkWithRecovery(UsbDevice device) {
        OpenAttempt first = openSdkOnce(device);
        if (first.ok || first.cancelled) {
            return first;
        }
        keepSessionLedOff();
        try {
            Thread.sleep(OTG_RETRY_WAIT_MS);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
        if (abortRequested) {
            return OpenAttempt.cancelled();
        }
        return openSdkOnce(device);
    }

    private OpenAttempt openSdkOnce(UsbDevice device) {
        JSGFPLib lib = null;
        try {
            if (activeLib != null && !usbCableDetached) {
                lib = activeLib;
                long openedExisting = usbOpenDevice(lib);
                if (openedExisting != SGFDxErrorCode.SGFDX_ERROR_NONE
                        && openedExisting != SGFDxErrorCode.SGFDX_ERROR_DEV_ALREADY_OPEN) {
                    sleepQuiet(OTG_RETRY_WAIT_MS);
                    openedExisting = usbOpenDevice(lib);
                }
                if (openedExisting == SGFDxErrorCode.SGFDX_ERROR_NONE
                        || openedExisting == SGFDxErrorCode.SGFDX_ERROR_DEV_ALREADY_OPEN) {
                    enableSmartCapture(lib);
                    return OpenAttempt.ok(lib);
                }
                return OpenAttempt.failed(
                        (int) openedExisting,
                        "تعذر فتح قارئ SecuGen بعد منح إذن USB."
                );
            }
            lib = new JSGFPLib(sdkContext, usbManager);
            rememberSession(lib, device);
            try {
                usbOpen(lib);
            } catch (Throwable ignored) {
            }
            long init = usbInit(lib);
            if (abortRequested) {
                return OpenAttempt.cancelled();
            }
            if (init != SGFDxErrorCode.SGFDX_ERROR_NONE) {
                return OpenAttempt.failed(
                        (int) init,
                        "عُثر على قارئ SecuGen عبر UsbManager، لكن تعذرت تهيئته. أعد توصيل السلك ثم حاول مرة أخرى."
                );
            }
            long opened = usbOpenDevice(lib);
            rememberSession(lib, device);
            if (abortRequested) {
                return OpenAttempt.cancelled();
            }
            if (opened != SGFDxErrorCode.SGFDX_ERROR_NONE) {
                return OpenAttempt.failed(
                        (int) opened,
                        "تعذر فتح قارئ SecuGen بعد منح إذن USB."
                );
            }
            enableSmartCapture(lib);
            return OpenAttempt.ok(lib);
        } catch (Throwable e) {
            if (isClassNotFound(e)) {
                return OpenAttempt.failed(
                        ERR_ALCOR_MISSING,
                        missingLibraryMessage(device, "com.alcorlink.camera.AlDevManager")
                );
            }
            if (isAkxusFailure(e) || isFatalUsbFailure(e)) {
                return OpenAttempt.failed(ERR_CAPTURE, FIELD_CABLE_MSG);
            }
            return OpenAttempt.failed(ERR_CAPTURE, friendlyFailure(e));
        }
    }

    private static final class OpenAttempt {
        final boolean ok;
        final boolean cancelled;
        final JSGFPLib lib;
        final int errorCode;
        final String message;

        private OpenAttempt(boolean ok, boolean cancelled, JSGFPLib lib, int errorCode, String message) {
            this.ok = ok;
            this.cancelled = cancelled;
            this.lib = lib;
            this.errorCode = errorCode;
            this.message = message;
        }

        static OpenAttempt ok(JSGFPLib lib) {
            return new OpenAttempt(true, false, lib, 0, "");
        }

        static OpenAttempt cancelled() {
            return new OpenAttempt(false, true, null, ERR_CANCELLED, "");
        }

        static OpenAttempt failed(int errorCode, String message) {
            return new OpenAttempt(false, false, null, errorCode, message);
        }
    }

    private void rememberSession(JSGFPLib lib, UsbDevice device) {
        synchronized (sessionLock) {
            activeLib = lib;
            activeDevice = device;
            activeAlcorCamera = findAlcorCamera(lib);
        }
    }

    private void keepSessionLedOff() {
        JSGFPLib lib = activeLib;
        if (lib == null) return;
        try {
            usbSetLedOn(lib, false);
        } catch (Throwable ignored) {
        }
    }

    private void closeSessionOnDetach() {
        synchronized (sessionLock) {
            closeSessionLocked();
        }
        markReaderClosed();
    }

    private void closeSessionLocked() {
        JSGFPLib lib = activeLib;
        UsbDevice device = activeDevice;
        Object camera = activeAlcorCamera;
        activeLib = null;
        activeDevice = null;
        activeAlcorCamera = null;
        markReaderClosed();
        if (lib != null) {
            try {
                usbSetLedOn(lib, false);
            } catch (Throwable ignored) {
            }
            try {
                usbCloseDevice(lib);
            } catch (Throwable ignored) {
            }
            try {
                usbClose(lib);
            } catch (Throwable ignored) {
            }
        }
        stopAlcorCamera(camera);
        releaseUsbCompletely(device);
        stopAlcorUsbWatcher();
    }

    private Object findAlcorCamera(JSGFPLib lib) {
        if (lib == null) return null;
        try {
            Field sensorField = lib.getClass().getDeclaredField("m_Sensor");
            sensorField.setAccessible(true);
            Object sensor = sensorField.get(lib);
            if (sensor == null) return null;
            Class<?> type = sensor.getClass();
            while (type != null) {
                try {
                    Field cameraField = type.getDeclaredField("m_au3826");
                    cameraField.setAccessible(true);
                    return cameraField.get(sensor);
                } catch (NoSuchFieldException ignored) {
                    type = type.getSuperclass();
                }
            }
        } catch (Throwable ignored) {
        }
        return null;
    }

    private void stopAlcorCamera(Object camera) {
        if (camera == null) return;
        invokeQuietly(camera, "LedOff");
        invokeQuietly(camera, "SGstopFramePollingThread");
        invokeQuietly(camera, "stopFramePollingThread");
        invokeQuietly(camera, "SGstopCamera");
        invokeQuietly(camera, "stopCamera");
        invokeQuietly(camera, "closeUSB");
        long deadline = SystemClock.elapsedRealtime() + CAMERA_CLOSE_WAIT_MS;
        while (SystemClock.elapsedRealtime() < deadline && alcorCameraOpen(camera)) {
            try {
                Thread.sleep(40L);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                break;
            }
        }
        invokeQuietly(camera, "LedOff");
        invokeQuietly(camera, "closeUSB");
    }

    private boolean alcorCameraOpen(Object camera) {
        try {
            Method method = camera.getClass().getMethod("isOpened");
            Object opened = method.invoke(camera);
            return opened instanceof Boolean && (Boolean) opened;
        } catch (Throwable ignored) {
            return false;
        }
    }

    private void releaseUsbCompletely(UsbDevice device) {
        UsbDeviceConnection connection = sdkUsbConnection();
        if (connection != null) {
            if (device != null) {
                for (int i = 0; i < device.getInterfaceCount(); i++) {
                    UsbInterface usbInterface = device.getInterface(i);
                    try {
                        connection.releaseInterface(usbInterface);
                    } catch (Throwable ignored) {
                    }
                }
            }
            try {
                connection.close();
            } catch (Throwable ignored) {
            }
        }
        clearSdkUsbConnection();
    }

    private UsbDeviceConnection sdkUsbConnection() {
        try {
            Class<?> type = Class.forName("SecuGen.Driver.SGUsbInterface");
            Object iface = type.getDeclaredConstructor().newInstance();
            Method getter = type.getMethod("getConnection");
            Object connection = getter.invoke(iface);
            return connection instanceof UsbDeviceConnection ? (UsbDeviceConnection) connection : null;
        } catch (Throwable ignored) {
            return null;
        }
    }

    private void clearSdkUsbConnection() {
        try {
            Class<?> type = Class.forName("SecuGen.Driver.SGUsbInterface");
            Object iface = type.getDeclaredConstructor().newInstance();
            Method setter = type.getMethod("setConnection", UsbDeviceConnection.class);
            setter.invoke(iface, new Object[] {null});
        } catch (Throwable ignored) {
        }
    }

    private void stopAlcorUsbWatcher() {
        try {
            Class<?> type = Class.forName("com.alcorlink.camera.AlDevManager");
            Field instanceField = type.getDeclaredField("a");
            instanceField.setAccessible(true);
            Object manager = instanceField.get(null);
            if (manager == null) return;
            type.getMethod("unregister").invoke(manager);
        } catch (Throwable ignored) {
        }
    }

    private static void invokeQuietly(Object target, String methodName) {
        try {
            Method method = target.getClass().getMethod(methodName);
            method.invoke(target);
        } catch (Throwable ignored) {
        }
    }

    static int[] officialFrameSize(UsbDevice device, int reportedWidth, int reportedHeight) {
        // Hamster Pro 20 / U20-AL official frame is 300x400. Swapped axes shear the ridges.
        if (device != null && device.getProductId() == PRODUCT_U20_AL) {
            return new int[] {300, 400};
        }
        int width = reportedWidth;
        int height = reportedHeight;
        if (width == 400 && height == 300) {
            width = 300;
            height = 400;
        }
        if (width <= 0) width = 300;
        if (height <= 0) height = 400;
        return new int[] {width, height};
    }

    static byte[] grayToBmp(byte[] gray, int width, int height) {
        int rowStride = (width + 3) & ~3;
        int paletteSize = 256 * 4;
        int pixelSize = rowStride * height;
        int headerSize = 14 + 40 + paletteSize;
        int fileSize = headerSize + pixelSize;
        ByteBuffer buf = ByteBuffer.allocate(fileSize).order(ByteOrder.LITTLE_ENDIAN);
        buf.put((byte) 'B');
        buf.put((byte) 'M');
        buf.putInt(fileSize);
        buf.putInt(0);
        buf.putInt(headerSize);
        buf.putInt(40);
        buf.putInt(width);
        buf.putInt(height);
        buf.putShort((short) 1);
        buf.putShort((short) 8);
        buf.putInt(0);
        buf.putInt(pixelSize);
        buf.putInt(2835);
        buf.putInt(2835);
        buf.putInt(256);
        buf.putInt(256);
        for (int i = 0; i < 256; i++) {
            buf.put((byte) i);
            buf.put((byte) i);
            buf.put((byte) i);
            buf.put((byte) 0);
        }
        byte[] pad = new byte[rowStride - width];
        for (int y = height - 1; y >= 0; y--) {
            int offset = y * width;
            for (int x = 0; x < width; x++) {
                int v = 0;
                int idx = offset + x;
                if (idx >= 0 && idx < gray.length) v = gray[idx] & 0xFF;
                buf.put((byte) v);
            }
            if (pad.length > 0) buf.put(pad);
        }
        return buf.array();
    }

    private static String result(int errorCode, String bmpBase64, String message) {
        try {
            JSONObject obj = new JSONObject();
            obj.put("ErrorCode", errorCode);
            obj.put("BMPBase64", bmpBase64 == null ? "" : bmpBase64);
            obj.put("message", message == null ? "" : message);
            return obj.toString();
        } catch (Exception e) {
            return "{\"ErrorCode\":" + errorCode + ",\"BMPBase64\":\"\",\"message\":\"تعذر تجهيز نتيجة البصمة\"}";
        }
    }

    private static String safeMsg(Throwable e) {
        if (e == null) return "";
        String msg = e.getMessage();
        return msg == null ? e.getClass().getSimpleName() : msg;
    }

    private static String diagnosticMsg(Throwable e) {
        if (e == null) return "";
        String name = e.getClass().getSimpleName();
        String msg = e.getMessage();
        if (msg == null || msg.trim().isEmpty()) return name;
        return name + ": " + msg;
    }

    private String captureOpenFailureJson() {
        UsbDevice device = findSecuGenDevice();
        if (device == null) {
            return statusJson(STATUS_NO_DEVICE, "", "وصّل سلك البصمة بمنفذ الشحن أولاً");
        }
        if (usbManager == null || !usbManager.hasPermission(device)) {
            return statusJson(STATUS_WAIT_PERMISSION, "", "وافق على إذن USB ثم أعد الضغط");
        }
        return statusJson(STATUS_ERROR, "", FIELD_CABLE_MSG);
    }

    private OpenAttempt openSdkWithAkxusRetry(UsbDevice device) {
        OpenAttempt first = openSdkOnce(device);
        if (first.ok || first.cancelled) return first;
        if (!FIELD_CABLE_MSG.equals(first.message) && !looksLikeAkxusMessage(first.message)) {
            return first;
        }
        destroyBrokenSession();
        sleepQuiet(OTG_RETRY_WAIT_MS);
        if (abortRequested) return OpenAttempt.cancelled();
        return openSdkOnce(device);
    }

    private static String arabicOpenMessage(String message) {
        if (message == null || message.trim().isEmpty()) return FIELD_CABLE_MSG;
        if (looksLikeAkxusMessage(message) || looksLikeEnglish(message)) return FIELD_CABLE_MSG;
        return message;
    }

    private static boolean looksLikeAkxusMessage(String message) {
        if (message == null) return false;
        String low = message.toLowerCase();
        return message.contains("SgSetSensorResetInit")
                || message.contains("AKXUS")
                || low.contains("nullpointer")
                || low.contains("alcorlink");
    }

    private static boolean looksLikeEnglish(String message) {
        if (message == null) return false;
        return message.matches(".*[A-Za-z]{4,}.*");
    }

    private static boolean isAkxusFailure(Throwable error) {
        Throwable current = error;
        while (current != null) {
            if (current instanceof NullPointerException) return true;
            String msg = current.getMessage();
            String name = current.getClass().getName();
            if (looksLikeAkxusMessage(msg) || (name != null && name.toLowerCase().contains("alcorlink"))) {
                return true;
            }
            current = current.getCause();
        }
        return false;
    }

    private static void sleepQuiet(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
    }

    private static boolean onUsbThread() {
        return "khafar-usb".equals(Thread.currentThread().getName());
    }

    private static <T> T usbCall(Callable<T> call) {
        if (onUsbThread()) {
            try {
                return call.call();
            } catch (Exception error) {
                if (error instanceof RuntimeException) throw (RuntimeException) error;
                throw new RuntimeException(error);
            }
        }
        Future<T> future = USB_EXECUTOR.submit(call);
        try {
            return future.get(20L, TimeUnit.SECONDS);
        } catch (Exception error) {
            throw new RuntimeException(error);
        }
    }

    private static void usbOpen(JSGFPLib lib) {
        if (lib == null) return;
        usbCall(() -> {
            synchronized (USB_LOCK) {
                lib.Open();
            }
            return null;
        });
    }

    private static long usbInit(JSGFPLib lib) {
        return usbCall(() -> {
            synchronized (USB_LOCK) {
                return lib.Init(SGFDxDeviceName.SG_DEV_AUTO);
            }
        });
    }

    private static long usbOpenDevice(JSGFPLib lib) {
        return usbCall(() -> {
            synchronized (USB_LOCK) {
                return lib.OpenDevice(0L);
            }
        });
    }

    private static void usbCloseDevice(JSGFPLib lib) {
        if (lib == null) return;
        usbCall(() -> {
            synchronized (USB_LOCK) {
                lib.CloseDevice();
            }
            return null;
        });
    }

    private static void usbClose(JSGFPLib lib) {
        if (lib == null) return;
        usbCall(() -> {
            synchronized (USB_LOCK) {
                lib.Close();
            }
            return null;
        });
    }

    private static void usbSetLedOn(JSGFPLib lib, boolean on) {
        if (lib == null) return;
        usbCall(() -> {
            synchronized (USB_LOCK) {
                lib.SetLedOn(on);
            }
            return null;
        });
    }

    private static long usbGetImage(JSGFPLib lib, byte[] raw) {
        return usbCall(() -> {
            synchronized (USB_LOCK) {
                return lib.GetImage(raw);
            }
        });
    }

    private static void usbGetDeviceInfo(JSGFPLib lib, SGDeviceInfoParam info) {
        if (lib == null || info == null) return;
        usbCall(() -> {
            synchronized (USB_LOCK) {
                lib.GetDeviceInfo(info);
            }
            return null;
        });
    }

    private static void usbGetImageQuality(JSGFPLib lib, int width, int height, byte[] raw, int[] qualityBox) {
        usbCall(() -> {
            synchronized (USB_LOCK) {
                lib.GetImageQuality((long) width, (long) height, raw, qualityBox);
            }
            return null;
        });
    }
}
