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
import java.util.concurrent.CountDownLatch;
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
 * GetDeviceInfo، GetImageEx(byte[], long, long)، SetLedOn، CloseDevice، Close.
 */
final class SecuGenUsbCapture {
    static final int VENDOR_ID = 0x1162;
    static final int PRODUCT_U20_AL = 0x2370;
    static final String ACTION_USB_PERMISSION = "sa.gov.traffic.alaridah.khafar.USB_PERMISSION";

    private static final int ERR_NO_DEVICE = 1002;
    private static final int ERR_PERMISSION = 1003;
    private static final int ERR_SDK_MISSING = 1001;
    private static final int ERR_CAPTURE = 1004;
    private static final long PERMISSION_WAIT_MS = 20000L;
    private static final long CAPTURE_TIMEOUT_MS = 10000L;
    private static final long CAPTURE_QUALITY = 50L;

    private final Activity activity;
    private final UsbManager usbManager;
    private final AtomicBoolean permissionGranted = new AtomicBoolean(false);
    private CountDownLatch permissionLatch;
    private boolean receiverRegistered;

    private final BroadcastReceiver permissionReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            if (intent == null || !ACTION_USB_PERMISSION.equals(intent.getAction())) return;
            boolean granted = intent.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED, false);
            permissionGranted.set(granted);
            CountDownLatch latch = permissionLatch;
            if (latch != null) latch.countDown();
        }
    };

    SecuGenUsbCapture(Activity activity) {
        this.activity = activity;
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

    String captureJson() {
        try {
            UsbDevice device = findSecuGenDevice();
            if (device == null) {
                return result(ERR_NO_DEVICE, "", "لم يُعثر على قارئ SecuGen عبر منفذ OTG. صِل القارئ ثم أعد الضغط على زر التقاط البصمة.");
            }
            if (!ensurePermission(device)) {
                return result(ERR_PERMISSION, "", "رُفض إذن USB لقارئ SecuGen. وافق على طلب الإذن الظاهر أمامك ثم أعد المحاولة.");
            }
            if (!sdkAvailable()) {
                return result(
                        ERR_SDK_MISSING,
                        "",
                        "تم التعرف على قارئ SecuGen U20-AL ومنح إذن USB، لكن مكتبة FDx SDK غير محمّلة داخل التطبيق."
                );
            }
            return captureWithSdk();
        } catch (Exception e) {
            return result(ERR_CAPTURE, "", "تعذر التقاط البصمة من قارئ SecuGen: " + safeMsg(e));
        }
    }

    private UsbDevice findSecuGenDevice() {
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

    private boolean ensurePermission(UsbDevice device) throws InterruptedException {
        if (usbManager.hasPermission(device)) return true;
        permissionGranted.set(false);
        permissionLatch = new CountDownLatch(1);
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

    private boolean sdkAvailable() {
        try {
            Class.forName("SecuGen.FDxSDKPro.JSGFPLib");
            return true;
        } catch (Throwable ignored) {
            return false;
        }
    }

    private String captureWithSdk() {
        JSGFPLib lib = null;
        try {
            lib = new JSGFPLib(activity, usbManager);
            lib.Open();
            long init = lib.Init(SGFDxDeviceName.SG_DEV_AUTO);
            if (init != SGFDxErrorCode.SGFDX_ERROR_NONE) {
                return result((int) init, "", "تعذر تهيئة قارئ SecuGen. أعد توصيل السلك ثم حاول مرة أخرى.");
            }
            long opened = lib.OpenDevice(0L);
            if (opened != SGFDxErrorCode.SGFDX_ERROR_NONE) {
                return result((int) opened, "", "تعذر فتح قارئ SecuGen بعد منح إذن USB.");
            }
            lib.SetLedOn(true);

            SGDeviceInfoParam info = new SGDeviceInfoParam();
            lib.GetDeviceInfo(info);
            int width = info.imageWidth > 0 ? info.imageWidth : 300;
            int height = info.imageHeight > 0 ? info.imageHeight : 400;
            byte[] raw = new byte[Math.max(1, width * height)];
            long captured = lib.GetImageEx(raw, CAPTURE_TIMEOUT_MS, CAPTURE_QUALITY);
            if (captured == SGFDxErrorCode.SGFDX_ERROR_TIME_OUT) {
                return result(54, "", "انتهت المهلة دون استشعار الإصبع — أعد الضغط واطلب من المواطن وضع إصبعه فور إضاءة العدسة");
            }
            if (captured == SGFDxErrorCode.SGFDX_ERROR_DEV_ALREADY_OPEN) {
                return result(59, "", "القارئ مشغول — افصل سلك البصمة وأعد شبكه");
            }
            if (captured != SGFDxErrorCode.SGFDX_ERROR_NONE) {
                return result((int) captured, "", "فشل التقاط صورة البصمة من قارئ SecuGen.");
            }
            byte[] bmp = grayToBmp(raw, width, height);
            String b64 = Base64.encodeToString(bmp, Base64.NO_WRAP);
            return result(0, b64, "تم التقاط البصمة.");
        } catch (Throwable e) {
            return result(ERR_CAPTURE, "", "تعذر تشغيل مكتبة SecuGen: " + safeMsg(e));
        } finally {
            closeQuietly(lib);
        }
    }

    private void closeQuietly(JSGFPLib lib) {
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
}
