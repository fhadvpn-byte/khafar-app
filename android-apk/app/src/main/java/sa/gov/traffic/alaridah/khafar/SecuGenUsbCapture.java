package sa.gov.traffic.alaridah.khafar;

import android.app.Activity;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.graphics.Bitmap;
import android.hardware.usb.UsbDevice;
import android.hardware.usb.UsbManager;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.util.Base64;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.lang.reflect.Method;
import java.util.HashMap;
import java.util.concurrent.Callable;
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
 * التقاط بصمة SecuGen عبر USB OTG بالدالة الرسمية GetImageEx فقط.
 * كل نداءات JSGFPLib تجري على خيط عتاد واحد، والجلسة تبقى مفتوحة حتى فصل السلك.
 */
final class SecuGenUsbCapture {
    static final int VENDOR_ID = 0x1162;
    static final int ALCOR_VENDOR_ID = 1423;
    static final int ALCORLINK_VENDOR_ID = 11391;
    static final String ACTION_USB_PERMISSION = "sa.gov.traffic.alaridah.khafar.USB_PERMISSION";

    static final String STATUS_IDLE = "IDLE";
    static final String STATUS_INITIALIZING = "INITIALIZING";
    static final String STATUS_READY = "READY";
    static final String STATUS_NO_DEVICE = "NO_DEVICE";
    static final String STATUS_WAITING_PERMISSION = "WAITING_PERMISSION";
    static final String STATUS_WAIT_PERMISSION = "WAIT_PERMISSION";
    static final String STATUS_NOT_READY = "NOT_READY";
    static final String STATUS_CAPTURING = "CAPTURING";
    static final String STATUS_SUCCESS = "SUCCESS";
    static final String STATUS_NEED_PERMISSION = "NEED_PERMISSION";
    static final String STATUS_NO_FINGER = "NO_FINGER";
    static final String STATUS_ERROR = "ERROR";

    private static final int FALLBACK_WIDTH = 300;
    private static final int FALLBACK_HEIGHT = 400;
    private static final long GET_IMAGE_TIMEOUT_MS = 10000L;
    private static final long GET_IMAGE_QUALITY = 28L;
    private static final long REOPEN_WAIT_MS = 250L;
    private static final long USB_CALL_WAIT_MS = 25000L;
    private static final int GLASS_CUT = 232;
    private static final int INK_R = 13;
    private static final int INK_G = 62;
    private static final int INK_B = 158;

    static final String MSG_NO_DEVICE =
            "وصّل سلك البصمة بمنفذ الشحن (OTG) أولاً ثم اضغط الزر";
    static final String MSG_NEED_PERMISSION =
            "اقبل إذن الـ USB الظاهر على الشاشة ثم اضغط الزر مرة أخرى";
    static final String MSG_TIMEOUT =
            "انتهت المهلة دون استشعار بصمة واضحة — اضغط الزر وضع باطن الإصبع وسط الضوء الأخضر";
    static final String MSG_BUSY =
            "العدسة مضاءة حالياً — أكمل البصمة الحالية أولاً";
    static final String MSG_CAPTURE_FAIL =
            "تعذر التقاط البصمة. أعد الضغط ثم ضع الإصبع وسط الضوء الأخضر";

    private final Activity activity;
    private final Context sdkContext;
    private final UsbManager usbManager;
    private final ExecutorService usbExecutor = Executors.newSingleThreadExecutor(r -> {
        Thread thread = new Thread(r, "khafar-usb");
        thread.setDaemon(true);
        return thread;
    });
    private final AtomicBoolean capturing = new AtomicBoolean(false);
    private final AtomicBoolean abortRequested = new AtomicBoolean(false);

    private Handler mainHandler;
    private boolean permissionReceiverRegistered;
    private boolean usbWatchRegistered;
    private JSGFPLib sgfplib;
    private UsbDevice activeDevice;
    private int imgWidth = FALLBACK_WIDTH;
    private int imgHeight = FALLBACK_HEIGHT;
    private volatile boolean readerReady;
    private volatile String initStatusJson = statusJson(STATUS_IDLE, "", "");
    private volatile String lastOpenDiagnostic = "";

    private final BroadcastReceiver permissionReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            if (intent == null || !ACTION_USB_PERMISSION.equals(intent.getAction())) return;
            boolean granted = intent.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED, false);
            if (granted) {
                initStatusJson = statusJson(STATUS_READY, "", "إذن USB مقبول — اضغط زر التقاط البصمة");
            } else {
                initStatusJson = statusJson(STATUS_WAIT_PERMISSION, "", MSG_NEED_PERMISSION);
            }
        }
    };

    private final BroadcastReceiver usbWatchReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            if (intent == null) return;
            if (UsbManager.ACTION_USB_DEVICE_DETACHED.equals(intent.getAction())) {
                usbExecutor.execute(SecuGenUsbCapture.this::closeSessionOnUsbThread);
                readerReady = false;
                initStatusJson = statusJson(STATUS_NO_DEVICE, "", MSG_NO_DEVICE);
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

    void register() {
        if (!permissionReceiverRegistered) {
            IntentFilter filter = new IntentFilter(ACTION_USB_PERMISSION);
            try {
                if (Build.VERSION.SDK_INT >= 33) {
                    activity.registerReceiver(permissionReceiver, filter, Context.RECEIVER_NOT_EXPORTED);
                } else {
                    activity.registerReceiver(permissionReceiver, filter);
                }
                permissionReceiverRegistered = true;
            } catch (Exception ignored) {
                permissionReceiverRegistered = false;
            }
        }
        if (!usbWatchRegistered) {
            IntentFilter filter = new IntentFilter();
            filter.addAction(UsbManager.ACTION_USB_DEVICE_ATTACHED);
            filter.addAction(UsbManager.ACTION_USB_DEVICE_DETACHED);
            try {
                if (Build.VERSION.SDK_INT >= 33) {
                    activity.registerReceiver(usbWatchReceiver, filter, Context.RECEIVER_EXPORTED);
                } else {
                    activity.registerReceiver(usbWatchReceiver, filter);
                }
                usbWatchRegistered = true;
            } catch (Exception ignored) {
                usbWatchRegistered = false;
            }
        }
    }

    void unregister() {
        if (usbWatchRegistered) {
            try {
                activity.unregisterReceiver(usbWatchReceiver);
            } catch (Exception ignored) {
            }
            usbWatchRegistered = false;
        }
        if (!permissionReceiverRegistered) return;
        try {
            activity.unregisterReceiver(permissionReceiver);
        } catch (Exception ignored) {
        }
        permissionReceiverRegistered = false;
    }

    void requestAbort() {
        abortRequested.set(true);
    }

    void clearAbort() {
        abortRequested.set(false);
    }

    void releaseSdk() {
        abortRequested.set(true);
        capturing.set(false);
        usbExecutor.execute(this::closeSessionOnUsbThread);
        readerReady = false;
        initStatusJson = statusJson(STATUS_IDLE, "", "");
    }

    String startReaderInit() {
        register();
        abortRequested.set(false);
        UsbDevice device = findSecuGenDevice();
        if (device == null) {
            readerReady = false;
            initStatusJson = statusJson(STATUS_NO_DEVICE, "", MSG_NO_DEVICE);
            return initStatusJson;
        }
        if (usbManager == null || !usbManager.hasPermission(device)) {
            requestUsbPermission(device);
            readerReady = false;
            initStatusJson = statusJson(STATUS_WAIT_PERMISSION, "", MSG_NEED_PERMISSION);
            return initStatusJson;
        }
        initStatusJson = statusJson(STATUS_INITIALIZING, "", "جاري تجهيز قارئ البصمة...");
        usbExecutor.execute(() -> {
            boolean opened = ensureOpenedOnUsbThread();
            if (opened) {
                readerReady = true;
                initStatusJson = statusJson(STATUS_READY, "", "البصمة جاهزة");
            } else {
                readerReady = false;
                initStatusJson = statusJson(STATUS_ERROR, "", MSG_CAPTURE_FAIL);
            }
        });
        return initStatusJson;
    }

    String checkReaderStatus() {
        if (readerReady && sgfplib != null) return STATUS_READY;
        UsbDevice device = findSecuGenDevice();
        if (device == null) return STATUS_NO_DEVICE;
        if (usbManager == null || !usbManager.hasPermission(device)) return STATUS_WAIT_PERMISSION;
        return STATUS_READY;
    }

    String getInitStatusJson() {
        return initStatusJson == null ? statusJson(STATUS_IDLE, "", "") : initStatusJson;
    }

    boolean isReaderReady() {
        return readerReady && sgfplib != null;
    }

    boolean hasConnectedReader() {
        return findSecuGenDevice() != null || (readerReady && sgfplib != null);
    }

    String lastOpenDiagnostic() {
        return lastOpenDiagnostic == null ? "" : lastOpenDiagnostic;
    }

    void standbyAfterCapture() {
        usbExecutor.execute(() -> {
            if (sgfplib == null) return;
            try {
                sgfplib.SetLedOn(false);
            } catch (Throwable ignored) {
            }
        });
    }

    String readFingerprint() {
        if (!capturing.compareAndSet(false, true)) {
            return statusJson(STATUS_ERROR, "", MSG_BUSY);
        }
        abortRequested.set(false);
        try {
            return usbCall(this::captureOnUsbThread);
        } catch (Throwable ignored) {
            return statusJson(STATUS_ERROR, "", MSG_CAPTURE_FAIL);
        } finally {
            capturing.set(false);
        }
    }

    static String failureJson(String message) {
        return statusJson(STATUS_ERROR, "", arabicOrFallback(message, MSG_CAPTURE_FAIL));
    }

    static String statusJson(String status, String bmpBase64, String message) {
        try {
            JSONObject obj = new JSONObject();
            int errorCode = 0;
            if (STATUS_NO_DEVICE.equals(status) || STATUS_NOT_READY.equals(status)) errorCode = 1002;
            else if (STATUS_WAITING_PERMISSION.equals(status)
                    || STATUS_WAIT_PERMISSION.equals(status)
                    || STATUS_NEED_PERMISSION.equals(status)) {
                errorCode = 1003;
            } else if (STATUS_NO_FINGER.equals(status)) {
                errorCode = 54;
            } else if (STATUS_ERROR.equals(status)) {
                errorCode = 1004;
            }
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
        return statusJson(STATUS_CAPTURING, "", "ضع الإصبع وسط الضوء الأخضر");
    }

    static String notReadyJson() {
        return statusJson(STATUS_NOT_READY, "", MSG_NO_DEVICE);
    }

    private String captureOnUsbThread() {
        UsbDevice device = findSecuGenDevice();
        if (device == null) {
            closeSessionOnUsbThread();
            return statusJson(STATUS_NO_DEVICE, "", MSG_NO_DEVICE);
        }
        if (usbManager == null || !usbManager.hasPermission(device)) {
            requestUsbPermission(device);
            return statusJson(STATUS_WAIT_PERMISSION, "", MSG_NEED_PERMISSION);
        }
        if (!ensureOpenedOnUsbThread() || sgfplib == null) {
            return statusJson(STATUS_ERROR, "", MSG_CAPTURE_FAIL);
        }

        byte[] buffer = new byte[Math.max(1, imgWidth * imgHeight)];
        long err = SGFDxErrorCode.SGFDX_ERROR_FUNCTION_FAILED;
        try {
            try {
                sgfplib.SetLedOn(true);
            } catch (Throwable ignored) {
            }
            err = sgfplib.GetImageEx(buffer, GET_IMAGE_TIMEOUT_MS, GET_IMAGE_QUALITY);
            if (isHardwareCaptureError(err) && !abortRequested.get()) {
                if (silentReopenOnUsbThread()) {
                    try {
                        sgfplib.SetLedOn(true);
                    } catch (Throwable ignored) {
                    }
                    buffer = new byte[Math.max(1, imgWidth * imgHeight)];
                    err = sgfplib.GetImageEx(buffer, GET_IMAGE_TIMEOUT_MS, GET_IMAGE_QUALITY);
                }
            }
        } catch (Throwable ignored) {
            lastOpenDiagnostic = "capture";
            return statusJson(STATUS_ERROR, "", MSG_CAPTURE_FAIL);
        } finally {
            try {
                if (sgfplib != null) sgfplib.SetLedOn(false);
            } catch (Throwable ignored) {
            }
        }

        if (abortRequested.get()) {
            return statusJson(STATUS_ERROR, "", "أُلغي التقاط البصمة.");
        }
        if (err == SGFDxErrorCode.SGFDX_ERROR_NONE) {
            String pngUrl = grayToBluePngDataUrl(buffer, imgWidth, imgHeight);
            if (pngUrl == null || pngUrl.trim().isEmpty()) {
                return statusJson(STATUS_ERROR, "", MSG_CAPTURE_FAIL);
            }
            readerReady = true;
            return statusJson(STATUS_SUCCESS, pngUrl, "تم التقاط البصمة.");
        }
        if (err == SGFDxErrorCode.SGFDX_ERROR_TIME_OUT
                || err == SGFDxErrorCode.SGFDX_ERROR_WRONG_IMAGE) {
            return statusJson(STATUS_NO_FINGER, "", MSG_TIMEOUT);
        }
        return statusJson(STATUS_ERROR, "", MSG_CAPTURE_FAIL);
    }

    private boolean ensureOpenedOnUsbThread() {
        if (sgfplib != null && readerReady && activeDevice != null) {
            return true;
        }
        UsbDevice device = findSecuGenDevice();
        if (device == null || usbManager == null || !usbManager.hasPermission(device)) {
            return false;
        }
        closeSessionOnUsbThread();
        try {
            JSGFPLib lib = new JSGFPLib(sdkContext, usbManager);
            if (lib.GetJniLoadStatus() != SGFDxErrorCode.SGFDX_ERROR_NONE) {
                lastOpenDiagnostic = "jni";
                return false;
            }
            long init = lib.Init(SGFDxDeviceName.SG_DEV_AUTO);
            if (init != SGFDxErrorCode.SGFDX_ERROR_NONE) {
                lastOpenDiagnostic = "init";
                closeLibQuietly(lib);
                return false;
            }
            long opened = lib.OpenDevice(0L);
            if (opened != SGFDxErrorCode.SGFDX_ERROR_NONE
                    && opened != SGFDxErrorCode.SGFDX_ERROR_DEV_ALREADY_OPEN) {
                lastOpenDiagnostic = "open";
                closeLibQuietly(lib);
                return false;
            }
            SGDeviceInfoParam info = new SGDeviceInfoParam();
            lib.GetDeviceInfo(info);
            imgWidth = info.imageWidth > 0 ? info.imageWidth : FALLBACK_WIDTH;
            imgHeight = info.imageHeight > 0 ? info.imageHeight : FALLBACK_HEIGHT;
            enableSmartCapture(lib);
            sgfplib = lib;
            activeDevice = device;
            readerReady = true;
            lastOpenDiagnostic = "";
            try {
                lib.SetLedOn(false);
            } catch (Throwable ignored) {
            }
            return true;
        } catch (Throwable ignored) {
            lastOpenDiagnostic = "open";
            closeSessionOnUsbThread();
            return false;
        }
    }

    private boolean silentReopenOnUsbThread() {
        JSGFPLib lib = sgfplib;
        if (lib == null) return ensureOpenedOnUsbThread();
        try {
            lib.SetLedOn(false);
        } catch (Throwable ignored) {
        }
        try {
            lib.CloseDevice();
        } catch (Throwable ignored) {
        }
        sleepQuiet(REOPEN_WAIT_MS);
        try {
            long init = lib.Init(SGFDxDeviceName.SG_DEV_AUTO);
            if (init != SGFDxErrorCode.SGFDX_ERROR_NONE) {
                readerReady = false;
                return ensureOpenedOnUsbThread();
            }
            long opened = lib.OpenDevice(0L);
            if (opened != SGFDxErrorCode.SGFDX_ERROR_NONE
                    && opened != SGFDxErrorCode.SGFDX_ERROR_DEV_ALREADY_OPEN) {
                readerReady = false;
                return ensureOpenedOnUsbThread();
            }
            SGDeviceInfoParam info = new SGDeviceInfoParam();
            lib.GetDeviceInfo(info);
            imgWidth = info.imageWidth > 0 ? info.imageWidth : FALLBACK_WIDTH;
            imgHeight = info.imageHeight > 0 ? info.imageHeight : FALLBACK_HEIGHT;
            enableSmartCapture(lib);
            readerReady = true;
            return true;
        } catch (Throwable ignored) {
            readerReady = false;
            return ensureOpenedOnUsbThread();
        }
    }

    private void closeSessionOnUsbThread() {
        JSGFPLib lib = sgfplib;
        sgfplib = null;
        activeDevice = null;
        readerReady = false;
        closeLibQuietly(lib);
    }

    private static void closeLibQuietly(JSGFPLib lib) {
        if (lib == null) return;
        try {
            lib.SetLedOn(false);
        } catch (Throwable ignored) {
        }
        try {
            lib.CloseDevice();
        } catch (Throwable ignored) {
        }
        try {
            lib.Close();
        } catch (Throwable ignored) {
        }
    }

    private static boolean isHardwareCaptureError(long err) {
        return err != SGFDxErrorCode.SGFDX_ERROR_NONE
                && err != SGFDxErrorCode.SGFDX_ERROR_TIME_OUT
                && err != SGFDxErrorCode.SGFDX_ERROR_WRONG_IMAGE;
    }

    private static void enableSmartCapture(JSGFPLib lib) {
        if (lib == null) return;
        try {
            Method method = lib.getClass().getMethod("SetSmartCapture", boolean.class);
            method.invoke(lib, true);
        } catch (Throwable ignored) {
        }
    }

    private UsbDevice findSecuGenDevice() {
        if (usbManager == null) return null;
        HashMap<String, UsbDevice> devices = usbManager.getDeviceList();
        if (devices == null || devices.isEmpty()) return null;
        UsbDevice alcorFallback = null;
        for (UsbDevice device : devices.values()) {
            if (device == null) continue;
            int vendor = device.getVendorId();
            if (vendor == VENDOR_ID) return device;
            if (alcorFallback == null
                    && (vendor == ALCOR_VENDOR_ID || vendor == ALCORLINK_VENDOR_ID)) {
                alcorFallback = device;
            }
        }
        return alcorFallback;
    }

    private void requestUsbPermission(UsbDevice device) {
        if (usbManager == null || device == null) return;
        Runnable ask = () -> {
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
        };
        if (Looper.myLooper() == Looper.getMainLooper()) {
            ask.run();
        } else if (mainHandler != null) {
            mainHandler.post(ask);
        } else {
            activity.runOnUiThread(ask);
        }
    }

    private <T> T usbCall(Callable<T> call) throws Exception {
        if ("khafar-usb".equals(Thread.currentThread().getName())) {
            return call.call();
        }
        Future<T> future = usbExecutor.submit(call);
        return future.get(USB_CALL_WAIT_MS, TimeUnit.MILLISECONDS);
    }

    static String grayToBluePngDataUrl(byte[] gray, int width, int height) {
        if (gray == null || width <= 0 || height <= 0) return "";
        int count = width * height;
        if (count <= 0 || gray.length < count) return "";
        int[] pixels = new int[count];
        int ink = 0;
        for (int i = 0; i < count; i++) {
            int value = gray[i] & 0xFF;
            if (value >= GLASS_CUT) {
                pixels[i] = 0;
                continue;
            }
            double norm = (GLASS_CUT - value) / (double) GLASS_CUT;
            int alpha = Math.min(255, Math.max(35, (int) Math.round(Math.pow(norm, 0.70) * 255.0)));
            pixels[i] = (alpha << 24) | (INK_R << 16) | (INK_G << 8) | INK_B;
            ink += 1;
        }
        if (ink <= 0) return "";
        Bitmap bitmap = Bitmap.createBitmap(pixels, width, height, Bitmap.Config.ARGB_8888);
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        try {
            if (!bitmap.compress(Bitmap.CompressFormat.PNG, 100, out)) return "";
            String b64 = Base64.encodeToString(out.toByteArray(), Base64.NO_WRAP);
            if (b64 == null || b64.trim().isEmpty()) return "";
            return "data:image/png;base64," + b64;
        } finally {
            bitmap.recycle();
        }
    }

    private static String arabicOrFallback(String message, String fallback) {
        if (message == null || message.trim().isEmpty()) return fallback;
        if (message.matches(".*[A-Za-z]{4,}.*")) return fallback;
        return message;
    }

    private static void sleepQuiet(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
    }
}
