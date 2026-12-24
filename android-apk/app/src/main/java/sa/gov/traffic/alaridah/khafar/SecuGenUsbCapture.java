package sa.gov.traffic.alaridah.khafar;

import android.app.Activity;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.hardware.usb.UsbDevice;
import android.hardware.usb.UsbManager;
import android.os.Build;
import android.util.Base64;

import org.json.JSONObject;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.HashMap;

import SecuGen.FDxSDKPro.JSGFPLib;
import SecuGen.FDxSDKPro.SGDeviceInfoParam;
import SecuGen.FDxSDKPro.SGFDxDeviceName;
import SecuGen.FDxSDKPro.SGFDxErrorCode;

/**
 * التقاط بصمة SecuGen U20-AL عند الطلب فقط عبر USB OTG.
 * كل نداءات JSGFPLib تُنفَّذ على خيط SecuGenThread ذي Looper، وتُغلق الجلسة على الخيط نفسه.
 */
final class SecuGenUsbCapture {
    static final int VENDOR_ID = 0x1162;
    static final int PRODUCT_U20_AL = 0x2370;
    static final String ACTION_USB_PERMISSION = "sa.gov.traffic.alaridah.khafar.USB_PERMISSION";

    static final String STATUS_IDLE = "IDLE";
    static final String STATUS_CAPTURING = "CAPTURING";
    static final String STATUS_SUCCESS = "SUCCESS";
    static final String STATUS_NEED_PERMISSION = "NEED_PERMISSION";
    static final String STATUS_NO_FINGER = "NO_FINGER";
    static final String STATUS_ERROR = "ERROR";

    private static final int GETIMAGE_ATTEMPTS = 22;
    private static final long GETIMAGE_GAP_MS = 140L;
    private static final int CONTRAST_RANGE_MIN = 28;
    private static final int DARK_PIXEL_MAX = 150;

    private final Activity activity;
    private final Context sdkContext;
    private final UsbManager usbManager;
    private boolean receiverRegistered;
    private volatile boolean abortRequested;
    private JSGFPLib activeLib;
    private UsbDevice activeDevice;

    private final BroadcastReceiver permissionReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            // منح الإذن يُقرأ لاحقاً عبر usbManager.hasPermission عند ضغطة الالتقاط التالية.
        }
    };

    SecuGenUsbCapture(Activity activity) {
        this.activity = activity;
        this.sdkContext = new KhafarSdkContext(activity.getApplicationContext());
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

    boolean isWaitingForUsbPermission() {
        return false;
    }

    void requestAbort() {
        abortRequested = true;
    }

    UsbManager usbManager() {
        return usbManager;
    }

    UsbDevice findSecuGenDevice() {
        if (usbManager == null) return null;
        HashMap<String, UsbDevice> devices = usbManager.getDeviceList();
        if (devices == null || devices.isEmpty()) return null;
        UsbDevice fallback = null;
        for (UsbDevice device : devices.values()) {
            if (device == null || device.getVendorId() != VENDOR_ID) continue;
            if (device.getProductId() == PRODUCT_U20_AL) return device;
            if (fallback == null) fallback = device;
        }
        return fallback;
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

    /**
     * يُستدعى حصراً من SecuGenThread. لا ينتظر إذن USB ولا يغلق المكتبة من خيط آخر.
     */
    void clearAbort() {
        abortRequested = false;
    }

    String captureOnSdkThread() {
        JSGFPLib lib = null;
        try {
            UsbDevice device = findSecuGenDevice();
            if (device == null) {
                return statusJson(STATUS_ERROR, "", "لم يُعثر على قارئ SecuGen عبر منفذ الشحن. صِل القارئ ثم أعد المحاولة.");
            }
            if (!hasUsbPermission(device)) {
                requestUsbPermission(device);
                return statusJson(STATUS_NEED_PERMISSION, "", "يلزم منح إذن USB لقارئ SecuGen ثم إعادة الضغط على زر الالتقاط.");
            }
            lib = new JSGFPLib(sdkContext, usbManager);
            activeLib = lib;
            activeDevice = device;
            try {
                lib.Open();
            } catch (Throwable ignored) {
            }
            if (abortRequested) {
                return statusJson(STATUS_ERROR, "", "أُلغي التقاط البصمة.");
            }
            long init;
            try {
                init = lib.Init(SGFDxDeviceName.SG_DEV_AUTO);
            } catch (Throwable t) {
                return statusJson(STATUS_ERROR, "", friendlyFailure(t));
            }
            if (init != SGFDxErrorCode.SGFDX_ERROR_NONE) {
                return statusJson(STATUS_ERROR, "", "تعذرت تهيئة قارئ SecuGen (رمز " + init + ").");
            }
            if (abortRequested) {
                return statusJson(STATUS_ERROR, "", "أُلغي التقاط البصمة.");
            }
            long opened;
            try {
                opened = lib.OpenDevice(0L);
            } catch (Throwable t) {
                return statusJson(STATUS_ERROR, "", friendlyFailure(t));
            }
            if (opened != SGFDxErrorCode.SGFDX_ERROR_NONE) {
                return statusJson(STATUS_ERROR, "", "تعذر فتح قارئ SecuGen بعد منح إذن USB (رمز " + opened + ").");
            }
            try {
                lib.SetLedOn(true);
            } catch (Throwable ignored) {
            }

            SGDeviceInfoParam info = new SGDeviceInfoParam();
            try {
                lib.GetDeviceInfo(info);
            } catch (Throwable ignored) {
            }
            int[] frame = officialFrameSize(device, info.imageWidth, info.imageHeight);
            int width = frame[0];
            int height = frame[1];
            byte[] raw = new byte[Math.max(1, width * height)];
            boolean gotFinger = false;
            for (int attempt = 0; attempt < GETIMAGE_ATTEMPTS; attempt++) {
                if (abortRequested) {
                    return statusJson(STATUS_ERROR, "", "أُلغي التقاط البصمة.");
                }
                try {
                    lib.GetImage(raw);
                } catch (Throwable ignored) {
                }
                if (hasRealFingerprintContrast(raw)) {
                    gotFinger = true;
                    break;
                }
                if (attempt + 1 < GETIMAGE_ATTEMPTS) {
                    try {
                        Thread.sleep(GETIMAGE_GAP_MS);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        break;
                    }
                }
            }
            if (!gotFinger) {
                return statusJson(STATUS_NO_FINGER, "", "لم يُوضع الإصبع على الزجاج خلال المهلة. أعد الضغط وضع الإصبع فور إضاءة العدسة.");
            }
            byte[] bmp = grayToBmp(raw, width, height);
            String b64 = Base64.encodeToString(bmp, Base64.NO_WRAP);
            if (b64 == null || b64.trim().isEmpty()) {
                return statusJson(STATUS_ERROR, "", "تعذر تجهيز صورة البصمة.");
            }
            return statusJson(STATUS_SUCCESS, b64, "تم التقاط البصمة.");
        } catch (Throwable e) {
            return statusJson(STATUS_ERROR, "", friendlyFailure(e));
        } finally {
            closeSessionOnSdkThread();
        }
    }

    void closeSessionOnSdkThread() {
        JSGFPLib lib = activeLib;
        activeLib = null;
        activeDevice = null;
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

    static String idleJson() {
        return statusJson(STATUS_IDLE, "", "");
    }

    static String capturingJson() {
        return statusJson(STATUS_CAPTURING, "", "العدسة مضاءة — ضع الإصبع الآن...");
    }

    static String needPermissionJson() {
        return statusJson(STATUS_NEED_PERMISSION, "", "يلزم منح إذن USB لقارئ SecuGen ثم إعادة الضغط على زر الالتقاط.");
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
            int errorCode = STATUS_SUCCESS.equals(status) ? 0
                    : STATUS_NO_FINGER.equals(status) ? 54
                    : STATUS_NEED_PERMISSION.equals(status) ? 1003
                    : STATUS_CAPTURING.equals(status) || STATUS_IDLE.equals(status) ? -1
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

    private static String missingLibraryMessage(UsbDevice device, String missingClass) {
        String reader = "SecuGen Hamster Pro 20";
        if (device != null) {
            reader += " (USB " + device.getVendorId() + ":" + device.getProductId() + ")";
        }
        return "عُثر على قارئ " + reader + " عبر UsbManager ومُنح إذن USB، لكن مكتبة الكاميرا غير مكتملة داخل التطبيق"
                + " (" + missingClass + "). تعذر التقاط البصمة دون إسقاط التطبيق.";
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
            return missingLibraryMessage(null, "com.alcorlink.camera.AlDevManager");
        }
        return "تعذر التقاط البصمة من قارئ SecuGen: " + diagnosticMsg(error);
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

    private static String diagnosticMsg(Throwable e) {
        if (e == null) return "";
        String name = e.getClass().getSimpleName();
        String msg = e.getMessage();
        if (msg == null || msg.trim().isEmpty()) return name;
        return name + ": " + msg;
    }
}
