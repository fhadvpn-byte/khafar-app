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
import android.util.Base64;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.HashMap;

import SecuGen.FDxSDKPro.JSGFPLib;
import SecuGen.FDxSDKPro.SGDeviceInfoParam;
import SecuGen.FDxSDKPro.SGFDxDeviceName;
import SecuGen.FDxSDKPro.SGFDxErrorCode;

/**
 * جلسة SecuGen U20-AL وفق مسار الشركة: JSGFPLib على سياق MainActivity،
 * والتهيئة على MainLooper، مع إبقاء الجهاز مفتوحاً طوال بقاء سلك OTG.
 */
final class SecuGenUsbCapture {
    static final int VENDOR_ID = 4450;
    static final int VENDOR_ALCOR = 1423;
    static final int VENDOR_ALCORLINK = 11391;
    static final int PRODUCT_U20_AL = 0x2370;
    static final String ACTION_USB_PERMISSION = "sa.gov.traffic.alaridah.khafar.USB_PERMISSION";

    static final String STATUS_IDLE = "IDLE";
    static final String STATUS_INITIALIZING = "INITIALIZING";
    static final String STATUS_READY = "READY";
    static final String STATUS_NO_DEVICE = "NO_DEVICE";
    static final String STATUS_WAITING_PERMISSION = "WAITING_PERMISSION";
    static final String STATUS_NOT_READY = "NOT_READY";
    static final String STATUS_CAPTURING = "CAPTURING";
    static final String STATUS_SUCCESS = "SUCCESS";
    static final String STATUS_NEED_PERMISSION = "NEED_PERMISSION";
    static final String STATUS_NO_FINGER = "NO_FINGER";
    static final String STATUS_ERROR = "ERROR";

    private static final int OPEN_ATTEMPTS = 6;
    private static final long OPEN_FIRST_DELAY_MS = 300L;
    private static final long OPEN_RETRY_MS = 250L;
    private static final long GETIMAGE_GAP_MS = 140L;
    private static final long GETIMAGE_WINDOW_MS = 8000L;
    private static final int CONTRAST_RANGE_MIN = 28;
    private static final int DARK_PIXEL_MAX = 150;

    interface WarmupListener {
        void onPermissionNeeded();
        void onReady();
        void onFailed(String message);
    }

    private final Activity activity;
    private final UsbManager usbManager;
    private final Handler mainHandler;
    private boolean receiverRegistered;
    private volatile boolean abortRequested;
    private volatile boolean deviceReady;
    private volatile boolean warmupRunning;
    private volatile boolean isPermissionRequestPending;
    private volatile boolean initRequested;
    private volatile int initGeneration;
    private volatile String initStatusJson = statusJson(STATUS_IDLE, "", "");
    private JSGFPLib sgfplib;
    private UsbDevice activeDevice;
    private int imageWidth = 300;
    private int imageHeight = 400;
    private long lastInitCode = Long.MIN_VALUE;
    private long lastOpenCode = Long.MIN_VALUE;
    private WarmupListener warmupListener;

    private final BroadcastReceiver permissionReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            if (intent == null || !ACTION_USB_PERMISSION.equals(intent.getAction())) return;
            boolean granted = intent.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED, false);
            isPermissionRequestPending = false;
            if (!granted) {
                initRequested = false;
                initStatusJson = statusJson(STATUS_ERROR, "", "رُفض إذن USB لقارئ البصمة.");
                if (warmupListener != null) warmupListener.onFailed("رُفض إذن USB لقارئ البصمة.");
                return;
            }
            if (initRequested) {
                final int generation = initGeneration;
                mainHandler.post(() -> beginReaderInit(true, generation));
                return;
            }
            if (warmupListener != null) {
                warmupListener.onReady();
            }
        }
    };

    SecuGenUsbCapture(Activity activity, Handler mainHandler) {
        this.activity = activity;
        this.mainHandler = mainHandler;
        this.usbManager = (UsbManager) activity.getSystemService(Context.USB_SERVICE);
    }

    void register() {
        if (receiverRegistered) return;
        IntentFilter filter = new IntentFilter(ACTION_USB_PERMISSION);
        if (Build.VERSION.SDK_INT >= 33) {
            activity.registerReceiver(permissionReceiver, filter, Context.RECEIVER_NOT_EXPORTED);
        } else {
            activity.registerReceiver(permissionReceiver, filter);
        }
        receiverRegistered = true;
    }

    void unregister() {
        if (!receiverRegistered) return;
        try {
            activity.unregisterReceiver(permissionReceiver);
        } catch (Exception ignored) {
        }
        receiverRegistered = false;
    }

    void requestAbort() {
        abortRequested = true;
    }

    void clearAbort() {
        abortRequested = false;
    }

    boolean isDeviceReady() {
        return deviceReady && sgfplib != null;
    }

    boolean isReaderReady() {
        return isDeviceReady();
    }

    String getInitStatusJson() {
        String json = initStatusJson;
        return json == null ? statusJson(STATUS_IDLE, "", "") : json;
    }

    static boolean isFingerprintVendor(int vendorId) {
        return vendorId == VENDOR_ID || vendorId == VENDOR_ALCOR || vendorId == VENDOR_ALCORLINK;
    }

    boolean isWarmupRunning() {
        return warmupRunning;
    }

    String lastOpenDiagnostic() {
        return "Init=" + (lastInitCode == Long.MIN_VALUE ? "?" : String.valueOf(lastInitCode))
                + " / Open=" + (lastOpenCode == Long.MIN_VALUE ? "?" : String.valueOf(lastOpenCode));
    }

    UsbManager usbManager() {
        return usbManager;
    }

    UsbDevice findSecuGenDevice() {
        if (usbManager == null) return null;
        HashMap<String, UsbDevice> devices = usbManager.getDeviceList();
        if (devices == null || devices.isEmpty()) return null;
        UsbDevice fallback = null;
        UsbDevice alcor = null;
        for (UsbDevice device : devices.values()) {
            if (device == null || !isFingerprintVendor(device.getVendorId())) continue;
            if (device.getVendorId() == VENDOR_ID && device.getProductId() == PRODUCT_U20_AL) return device;
            if (device.getVendorId() == VENDOR_ID && fallback == null) fallback = device;
            if (alcor == null) alcor = device;
        }
        return fallback != null ? fallback : alcor;
    }

    boolean hasUsbPermission(UsbDevice device) {
        try {
            return usbManager != null && device != null && usbManager.hasPermission(device);
        } catch (Throwable ignored) {
            return false;
        }
    }

    void requestUsbPermission(UsbDevice device) {
        if (usbManager == null || device == null) return;
        if (isPermissionRequestPending) return;
        isPermissionRequestPending = true;
        activity.runOnUiThread(() -> {
            try {
                int flags = PendingIntent.FLAG_UPDATE_CURRENT;
                if (Build.VERSION.SDK_INT >= 31) {
                    flags |= PendingIntent.FLAG_MUTABLE;
                }
                Intent intent = new Intent(ACTION_USB_PERMISSION);
                intent.setPackage(activity.getPackageName());
                PendingIntent pi = PendingIntent.getBroadcast(activity, 0, intent, flags);
                usbManager.requestPermission(device, pi);
            } catch (Exception ignored) {
                isPermissionRequestPending = false;
            }
        });
    }

    /** رصد الجهاز فقط. لا يطلب الإذن ولا يفتح العدسة. */
    void prepareUsbOnly(WarmupListener listener) {
        warmupListener = listener;
        UsbDevice device = findSecuGenDevice();
        if (device == null) {
            if (listener != null) listener.onFailed("لم يُعثر على قارئ SecuGen عبر منفذ الشحن.");
            return;
        }
        if (listener != null) listener.onReady();
    }

    /**
     * تهيئة القارئ عند ضغط زر التشغيل فقط.
     * يعيد JSON فوري للحالات السريعة، ويكمل الفتح على mainHandler.
     */
    String startReaderInit() {
        UsbDevice device = findSecuGenDevice();
        if (device == null) {
            initRequested = false;
            deviceReady = false;
            initStatusJson = statusJson(STATUS_NO_DEVICE, "", "وصّل سلك البصمة بمنفذ الشحن أولاً");
            return initStatusJson;
        }
        if (!hasUsbPermission(device)) {
            initRequested = true;
            initGeneration += 1;
            requestUsbPermission(device);
            initStatusJson = statusJson(STATUS_WAITING_PERMISSION, "", "وافق على إذن USB من نافذة النظام...");
            return initStatusJson;
        }
        initRequested = true;
        warmupRunning = false;
        initGeneration += 1;
        initStatusJson = statusJson(STATUS_INITIALIZING, "", "جاري تشغيل البصمة...");
        final int generation = initGeneration;
        mainHandler.post(() -> beginReaderInit(false, generation));
        return initStatusJson;
    }

    private void beginReaderInit(boolean afterPermission, int generation) {
        if (generation != initGeneration) return;
        warmupRunning = true;
        deviceReady = false;
        initStatusJson = statusJson(STATUS_INITIALIZING, "", "جاري تشغيل البصمة...");
        try {
            UsbDevice device = findSecuGenDevice();
            if (device == null) {
                failInit(STATUS_NO_DEVICE, "وصّل سلك البصمة بمنفذ الشحن أولاً");
                return;
            }
            if (!hasUsbPermission(device)) {
                warmupRunning = false;
                initRequested = true;
                requestUsbPermission(device);
                initStatusJson = statusJson(STATUS_WAITING_PERMISSION, "", "وافق على إذن USB من نافذة النظام...");
                return;
            }
            closeStaleSession();
            activeDevice = device;
            sgfplib = new JSGFPLib(activity, usbManager);
            try {
                sgfplib.Open();
            } catch (Throwable ignored) {
            }
            lastInitCode = sgfplib.Init(SGFDxDeviceName.SG_DEV_AUTO);
            if (lastInitCode != SGFDxErrorCode.SGFDX_ERROR_NONE) {
                failInit(STATUS_ERROR, "تعذرت تهيئة قارئ SecuGen (" + lastOpenDiagnostic() + ").");
                return;
            }
            mainHandler.postDelayed(() -> openDeviceAttempt(1, generation), OPEN_FIRST_DELAY_MS);
        } catch (Throwable t) {
            failInit(STATUS_ERROR, "تعذر تشغيل قارئ البصمة: " + diagnosticMsg(t));
        }
    }

    private void openDeviceAttempt(int attempt, int generation) {
        if (generation != initGeneration) return;
        try {
            if (sgfplib == null) {
                failInit(STATUS_ERROR, "تعذر فتح عدسة SecuGen (" + lastOpenDiagnostic() + ").");
                return;
            }
            lastOpenCode = sgfplib.OpenDevice(0L);
            if (lastOpenCode == SGFDxErrorCode.SGFDX_ERROR_NONE) {
                SGDeviceInfoParam info = new SGDeviceInfoParam();
                try {
                    sgfplib.GetDeviceInfo(info);
                } catch (Throwable ignored) {
                }
                if (info.imageWidth > 0 && info.imageHeight > 0) {
                    imageWidth = info.imageWidth;
                    imageHeight = info.imageHeight;
                }
                try {
                    sgfplib.SetLedOn(false);
                } catch (Throwable ignored) {
                }
                deviceReady = true;
                warmupRunning = false;
                initRequested = false;
                initStatusJson = statusJson(STATUS_READY, "", "البصمة جاهزة");
                if (warmupListener != null) warmupListener.onReady();
                return;
            }
            if (attempt < OPEN_ATTEMPTS) {
                mainHandler.postDelayed(() -> openDeviceAttempt(attempt + 1, generation), OPEN_RETRY_MS);
                return;
            }
            failInit(STATUS_ERROR, "تعذر فتح عدسة SecuGen (" + lastOpenDiagnostic() + ").");
        } catch (Throwable t) {
            if (attempt < OPEN_ATTEMPTS) {
                mainHandler.postDelayed(() -> openDeviceAttempt(attempt + 1, generation), OPEN_RETRY_MS);
                return;
            }
            failInit(STATUS_ERROR, "تعذر فتح عدسة SecuGen (" + lastOpenDiagnostic() + "): " + diagnosticMsg(t));
        }
    }

    private void closeStaleSession() {
        JSGFPLib lib = sgfplib;
        sgfplib = null;
        deviceReady = false;
        if (lib == null) return;
        try { lib.SetLedOn(false); } catch (Throwable ignored) {}
        try { lib.CloseDevice(); } catch (Throwable ignored) {}
        try { lib.Close(); } catch (Throwable ignored) {}
    }

    private void failInit(String status, String message) {
        warmupRunning = false;
        deviceReady = false;
        initRequested = false;
        initStatusJson = statusJson(status, "", message);
        closeStaleSession();
        if (warmupListener != null) warmupListener.onFailed(message);
    }

    /** إضاءة العدسة على الخيط المنسق بعد نجاح الفتح. */
    boolean turnLedOn() {
        if (!isDeviceReady()) return false;
        try {
            sgfplib.SetLedOn(true);
            return true;
        } catch (Throwable ignored) {
            return false;
        }
    }

    void turnLedOff() {
        if (sgfplib == null) return;
        try {
            sgfplib.SetLedOn(false);
        } catch (Throwable ignored) {
        }
    }

    /** بعد اللقطة: أطفئ العدسة وأبقِ الجلسة جاهزة للقطة التالية. */
    void standbyAfterCapture() {
        if (sgfplib == null) {
            deviceReady = false;
            return;
        }
        try {
            sgfplib.SetLedOn(false);
        } catch (Throwable ignored) {
        }
        deviceReady = true;
    }

    /** حلقة قراءة على خيط خلفي. لا تغلق الجهاز بعد اللقطة. */
    String readFingerprint() {
        abortRequested = false;
        if (!isDeviceReady()) {
            return statusJson(STATUS_ERROR, "", "العدسة غير جاهزة (" + lastOpenDiagnostic() + ").");
        }
        int width = Math.max(1, imageWidth);
        int height = Math.max(1, imageHeight);
        byte[] raw = new byte[width * height];
        long deadline = android.os.SystemClock.uptimeMillis() + GETIMAGE_WINDOW_MS;
        boolean gotFinger = false;
        while (android.os.SystemClock.uptimeMillis() < deadline) {
            if (abortRequested) {
                return statusJson(STATUS_ERROR, "", "أُلغي التقاط البصمة.");
            }
            try {
                sgfplib.GetImage(raw);
            } catch (Throwable ignored) {
            }
            if (hasRealFingerprintContrast(raw)) {
                gotFinger = true;
                break;
            }
            try {
                Thread.sleep(GETIMAGE_GAP_MS);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                break;
            }
        }
        if (!gotFinger) {
            return statusJson(STATUS_NO_FINGER, "", "لم يُوضع الإصبع على الزجاج خلال المهلة. أعد الضغط وضع الإصبع بهدوء.");
        }
        byte[] png = grayToBluePng(raw, width, height);
        String b64 = Base64.encodeToString(png, Base64.NO_WRAP);
        if (b64 == null || b64.trim().isEmpty()) {
            return statusJson(STATUS_ERROR, "", "تعذر تجهيز صورة البصمة.");
        }
        return statusJson(STATUS_SUCCESS, b64, "تم التقاط البصمة.");
    }

    /** يُغلق فقط عند فصل السلك أو تدمير النشاط، وعلى MainLooper. */
    void closeSessionOnMain() {
        deviceReady = false;
        warmupRunning = false;
        initRequested = false;
        initGeneration += 1;
        initStatusJson = statusJson(STATUS_IDLE, "", "");
        activeDevice = null;
        closeStaleSession();
    }

    static String idleJson() {
        return statusJson(STATUS_IDLE, "", "");
    }

    static String capturingJson() {
        return statusJson(STATUS_CAPTURING, "", "العدسة مضاءة — ضع الإصبع الآن...");
    }

    static String needPermissionJson() {
        return statusJson(STATUS_NEED_PERMISSION, "", "يلزم منح إذن USB لقارئ SecuGen ثم إعادة الضغط على زر الالتقاط.");
    }

    static String notReadyJson() {
        return statusJson(STATUS_NOT_READY, "", "اضغط تشغيل البصمة أولاً");
    }

    static String failureJson(String message) {
        return statusJson(STATUS_ERROR, "", message == null ? "تعذر التقاط البصمة من قارئ SecuGen." : message);
    }

    static String statusJson(String status, String bmpBase64, String message) {
        try {
            JSONObject obj = new JSONObject();
            obj.put("status", status == null ? STATUS_ERROR : status);
            obj.put("BMPBase64", bmpBase64 == null ? "" : bmpBase64);
            obj.put("message", message == null ? "" : message);
            int errorCode = STATUS_SUCCESS.equals(status) || STATUS_READY.equals(status) ? 0
                    : STATUS_NO_FINGER.equals(status) ? 54
                    : STATUS_NEED_PERMISSION.equals(status) || STATUS_WAITING_PERMISSION.equals(status) ? 1003
                    : STATUS_CAPTURING.equals(status) || STATUS_IDLE.equals(status)
                    || STATUS_INITIALIZING.equals(status) || STATUS_NOT_READY.equals(status)
                    || STATUS_NO_DEVICE.equals(status) ? -1
                    : 1004;
            obj.put("ErrorCode", errorCode);
            return obj.toString();
        } catch (Exception e) {
            return "{\"status\":\"ERROR\",\"ErrorCode\":1004,\"BMPBase64\":\"\",\"message\":\"تعذر تجهيز نتيجة البصمة\"}";
        }
    }

    private static boolean hasRealFingerprintContrast(byte[] raw) {
        if (raw == null || raw.length < 64) return false;
        int min = 255;
        int max = 0;
        int dark = 0;
        long sum = 0L;
        for (byte value : raw) {
            int v = value & 0xFF;
            if (v < min) min = v;
            if (v > max) max = v;
            if (v < DARK_PIXEL_MAX) dark++;
            sum += v;
        }
        int range = max - min;
        if (range < CONTRAST_RANGE_MIN) return false;
        int mean = (int) (sum / raw.length);
        if (mean > 232 && range < 40) return false;
        return dark >= Math.max(24, raw.length / 90);
    }

    private static String diagnosticMsg(Throwable e) {
        if (e == null) return "";
        String name = e.getClass().getSimpleName();
        String msg = e.getMessage();
        if (msg == null || msg.trim().isEmpty()) return name;
        return name + ": " + msg;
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

    /** حوّل التدرج الرمادي إلى PNG بحبر أزرق رسمي #0038A8 دون تغيير عتبات الواجهة. */
    static byte[] grayToBluePng(byte[] gray, int width, int height) {
        int w = Math.max(1, width);
        int h = Math.max(1, height);
        int[] pixels = new int[w * h];
        for (int y = 0; y < h; y++) {
            for (int x = 0; x < w; x++) {
                int idx = y * w + x;
                int v = 255;
                if (gray != null && idx >= 0 && idx < gray.length) v = gray[idx] & 0xFF;
                if (v >= 242) {
                    pixels[idx] = 0x00FFFFFF;
                } else {
                    int alpha = Math.min(255, Math.max(40, (255 - v) * 2));
                    pixels[idx] = (alpha << 24) | 0x000038A8;
                }
            }
        }
        Bitmap bmp = Bitmap.createBitmap(pixels, w, h, Bitmap.Config.ARGB_8888);
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        bmp.compress(Bitmap.CompressFormat.PNG, 100, out);
        bmp.recycle();
        return out.toByteArray();
    }
}
