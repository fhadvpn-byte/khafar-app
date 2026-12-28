package sa.gov.traffic.alaridah.khafar;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.Matrix;
import android.graphics.SurfaceTexture;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.hardware.camera2.CameraAccessException;
import android.hardware.camera2.CameraCaptureSession;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraDevice;
import android.hardware.camera2.CameraManager;
import android.hardware.camera2.CaptureRequest;
import android.hardware.camera2.params.StreamConfigurationMap;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.util.Size;
import android.view.TextureView;
import android.view.Surface;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.Toast;

import java.io.File;
import java.io.FileOutputStream;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;

/**
 * كاميرا خلفية مدمجة — الشاشة طولية ثابتة، والمعاينة 4:3،
 * واتجاه الصورة من مقياس التسارع مباشرة حتى مع قفل التدوير.
 */
public class CameraCaptureActivity extends Activity implements SensorEventListener {
    public static final String EXTRA_PHOTO_PATH = "photo_path";

    private static final int MODE_AUTO = 0;
    private static final int MODE_LOCK_LANDSCAPE = 1;
    private static final int MODE_LOCK_PORTRAIT = 2;
    private static final int REQ_CAMERA_PERMISSION = 41;

    private TextureView textureView;
    private Button btnShutter;
    private Button btnOrientMode;
    private CameraDevice cameraDevice;
    private CameraCaptureSession captureSession;
    private CaptureRequest.Builder previewBuilder;
    private Size previewSize;
    private HandlerThread cameraThread;
    private Handler cameraHandler;
    private boolean capturing;

    private SensorManager sensorManager;
    private Sensor accelerometer;
    private float lastAx;
    private float lastAy;
    private boolean haveAccel;
    private int sensorRotationDeg = 0;
    private int orientMode = MODE_AUTO;
    private int lastUiRotationDeg = 0;

    private final TextureView.SurfaceTextureListener surfaceListener = new TextureView.SurfaceTextureListener() {
        @Override
        public void onSurfaceTextureAvailable(SurfaceTexture surface, int width, int height) {
            maybeStartCameraSession();
        }

        @Override
        public void onSurfaceTextureSizeChanged(SurfaceTexture surface, int width, int height) {
            configureTransform(width, height);
            if (cameraDevice != null && (captureSession == null || width > 0 && height > 0)) {
                startPreview();
            } else {
                maybeStartCameraSession();
            }
        }

        @Override
        public boolean onSurfaceTextureDestroyed(SurfaceTexture surface) {
            return true;
        }

        @Override
        public void onSurfaceTextureUpdated(SurfaceTexture surface) {
        }
    };

    private final CameraDevice.StateCallback stateCallback = new CameraDevice.StateCallback() {
        @Override
        public void onOpened(CameraDevice camera) {
            cameraDevice = camera;
            startPreview();
        }

        @Override
        public void onDisconnected(CameraDevice camera) {
            camera.close();
            cameraDevice = null;
        }

        @Override
        public void onError(CameraDevice camera, int error) {
            camera.close();
            cameraDevice = null;
            runOnUiThread(() -> {
                Toast.makeText(CameraCaptureActivity.this, "تعذر فتح الكاميرا", Toast.LENGTH_SHORT).show();
                setResult(RESULT_CANCELED);
                finish();
            });
        }
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_PORTRAIT);
        setContentView(R.layout.activity_camera);
        textureView = findViewById(R.id.cameraPreview);
        btnShutter = findViewById(R.id.btnShutter);
        btnOrientMode = findViewById(R.id.btnOrientMode);
        Button btnCancel = findViewById(R.id.btnCancelCapture);
        btnCancel.setOnClickListener(v -> {
            setResult(RESULT_CANCELED);
            finish();
        });
        btnShutter.setOnClickListener(v -> captureStill());
        btnOrientMode.setOnClickListener(v -> cycleOrientMode());
        textureView.post(this::fitPreviewToFourThree);
        sensorManager = (SensorManager) getSystemService(SENSOR_SERVICE);
        if (sensorManager != null) {
            accelerometer = sensorManager.getDefaultSensor(Sensor.TYPE_ACCELEROMETER);
        }
        refreshOrientUi(false);
        textureView.setSurfaceTextureListener(surfaceListener);
        if (!hasCameraPermission()) {
            if (Build.VERSION.SDK_INT >= 23) {
                requestPermissions(new String[]{Manifest.permission.CAMERA}, REQ_CAMERA_PERMISSION);
            }
        } else {
            maybeStartCameraSession();
        }
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode != REQ_CAMERA_PERMISSION) {
            return;
        }
        boolean granted = grantResults != null
                && grantResults.length > 0
                && grantResults[0] == PackageManager.PERMISSION_GRANTED;
        if (granted) {
            maybeStartCameraSession();
            return;
        }
        Toast.makeText(this, "يلزم إذن الكاميرا لالتقاط الصورة", Toast.LENGTH_SHORT).show();
        setResult(RESULT_CANCELED);
        finish();
    }

    @Override
    protected void onResume() {
        super.onResume();
        startCameraThread();
        if (sensorManager != null && accelerometer != null) {
            sensorManager.registerListener(this, accelerometer, SensorManager.SENSOR_DELAY_GAME);
        }
        textureView.setSurfaceTextureListener(surfaceListener);
        textureView.post(this::fitPreviewToFourThree);
        if (textureView.isAvailable()) {
            maybeStartCameraSession();
        }
    }

    private boolean hasCameraPermission() {
        return Build.VERSION.SDK_INT < 23
                || checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED;
    }

    private void maybeStartCameraSession() {
        if (!hasCameraPermission() || textureView == null) {
            return;
        }
        if (cameraHandler == null) {
            startCameraThread();
        }
        if (textureView.isAvailable()) {
            openBackCamera();
            if (cameraDevice != null) {
                startPreview();
            }
            return;
        }
        textureView.post(() -> {
            if (textureView != null && textureView.isAvailable() && hasCameraPermission()) {
                openBackCamera();
            }
        });
    }

    @Override
    protected void onPause() {
        if (sensorManager != null) {
            sensorManager.unregisterListener(this);
        }
        closeCamera();
        stopCameraThread();
        super.onPause();
    }

    @Override
    public void onSensorChanged(SensorEvent event) {
        if (event == null || event.sensor == null
                || event.sensor.getType() != Sensor.TYPE_ACCELEROMETER
                || event.values == null || event.values.length < 2) {
            return;
        }
        lastAx = event.values[0];
        lastAy = event.values[1];
        haveAccel = true;
        int mapped = rotationFromAccel(lastAx, lastAy);
        if (mapped == sensorRotationDeg) {
            return;
        }
        sensorRotationDeg = mapped;
        if (orientMode == MODE_AUTO) {
            refreshOrientUi(true);
        }
    }

    @Override
    public void onAccuracyChanged(Sensor sensor, int accuracy) {
    }

    /** إطار معاينة طولي 4:3 بدل شريط الشاشة النحيف 20:9. */
    private void fitPreviewToFourThree() {
        if (textureView == null) return;
        ViewParentSize screen = parentSize();
        if (screen.w <= 0 || screen.h <= 0) return;
        int w = screen.w;
        int h = Math.round(w * 4f / 3f);
        int maxH = Math.max(1, screen.h - dp(140));
        if (h > maxH) {
            h = maxH;
            w = Math.round(h * 3f / 4f);
        }
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(w, h);
        lp.gravity = android.view.Gravity.CENTER;
        textureView.setLayoutParams(lp);
    }

    private ViewParentSize parentSize() {
        ViewParentSize out = new ViewParentSize();
        if (textureView != null && textureView.getParent() instanceof android.view.View) {
            android.view.View parent = (android.view.View) textureView.getParent();
            out.w = parent.getWidth();
            out.h = parent.getHeight();
        }
        if (out.w <= 0 || out.h <= 0) {
            android.util.DisplayMetrics dm = getResources().getDisplayMetrics();
            out.w = dm.widthPixels;
            out.h = dm.heightPixels;
        }
        return out;
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private static final class ViewParentSize {
        int w;
        int h;
    }

    /**
     * إمالة فورية من مقياس التسارع:
     * Math.abs(ax) > Math.abs(ay) * 0.8 → ax > 0 ? 270 : 90 ، وإلا 0 طولي.
     */
    private static int rotationFromAccel(float ax, float ay) {
        if (Math.abs(ax) > Math.abs(ay) * 0.8f) {
            return ax > 0f ? 270 : 90;
        }
        return 0;
    }

    private void cycleOrientMode() {
        if (orientMode == MODE_AUTO) {
            orientMode = MODE_LOCK_LANDSCAPE;
        } else if (orientMode == MODE_LOCK_LANDSCAPE) {
            orientMode = MODE_LOCK_PORTRAIT;
        } else {
            orientMode = MODE_AUTO;
        }
        refreshOrientUi(true);
    }

    private int captureRotationDeg() {
        if (orientMode == MODE_LOCK_PORTRAIT) {
            return 0;
        }
        if (orientMode == MODE_LOCK_LANDSCAPE) {
            return 270;
        }
        if (haveAccel) {
            return rotationFromAccel(lastAx, lastAy);
        }
        return sensorRotationDeg;
    }

    private boolean wantsLandscapeOutput() {
        int rotation = captureRotationDeg();
        return orientMode == MODE_LOCK_LANDSCAPE || rotation == 90 || rotation == 270;
    }

    private void refreshOrientUi(boolean animate) {
        boolean landscape = wantsLandscapeOutput();
        String label;
        if (orientMode == MODE_LOCK_LANDSCAPE) {
            label = "↔️ بالعرض  •  مثبت";
        } else if (landscape) {
            label = "↔️ التصوير بالعرض" + (orientMode == MODE_AUTO ? "  •  تلقائي" : "  •  مثبت");
        } else {
            label = "↕️ التصوير بالطول" + (orientMode == MODE_AUTO ? "  •  تلقائي" : "  •  مثبت");
        }
        if (btnOrientMode != null) {
            btnOrientMode.setText(label);
        }
        if (btnShutter == null) {
            return;
        }
        int rotation = captureRotationDeg();
        float target = rotation == 270 ? -90f : rotation;
        if (!animate) {
            btnShutter.setRotation(target);
            lastUiRotationDeg = rotation;
            return;
        }
        if (rotation == lastUiRotationDeg) {
            return;
        }
        lastUiRotationDeg = rotation;
        btnShutter.animate().cancel();
        btnShutter.animate()
                .rotation(target)
                .setDuration(220)
                .start();
    }

    private Bitmap applyCaptureRotation(Bitmap src, int rotationDeg) {
        if (src == null || rotationDeg == 0) {
            return src;
        }
        Matrix matrix = new Matrix();
        matrix.postRotate(rotationDeg);
        Bitmap rotated = Bitmap.createBitmap(
                src, 0, 0, src.getWidth(), src.getHeight(), matrix, true);
        if (rotated != src) {
            src.recycle();
        }
        return rotated;
    }

    private Bitmap centerCropToRatio(Bitmap src, float targetRatio) {
        if (src == null || targetRatio <= 0f) return src;
        int w = src.getWidth();
        int h = src.getHeight();
        if (w <= 0 || h <= 0) return src;
        float current = w / (float) h;
        int nw = w;
        int nh = h;
        if (current > targetRatio) {
            nw = Math.max(1, Math.round(h * targetRatio));
        } else if (current < targetRatio) {
            nh = Math.max(1, Math.round(w / targetRatio));
        } else {
            return src;
        }
        int x = Math.max(0, (w - nw) / 2);
        int y = Math.max(0, (h - nh) / 2);
        if (x + nw > w) nw = w - x;
        if (y + nh > h) nh = h - y;
        Bitmap cropped = Bitmap.createBitmap(src, x, y, nw, nh);
        if (cropped != src) {
            src.recycle();
        }
        return cropped;
    }

    private void startCameraThread() {
        cameraThread = new HandlerThread("khafar-camera2");
        cameraThread.start();
        cameraHandler = new Handler(cameraThread.getLooper());
    }

    private void stopCameraThread() {
        if (cameraThread != null) {
            cameraThread.quitSafely();
            try {
                cameraThread.join();
            } catch (InterruptedException ignored) {
            }
            cameraThread = null;
            cameraHandler = null;
        }
    }

    private void openBackCamera() {
        if (cameraDevice != null) {
            startPreview();
            return;
        }
        if (!hasCameraPermission()) {
            return;
        }
        try {
            CameraManager manager = (CameraManager) getSystemService(CAMERA_SERVICE);
            if (manager == null) throw new CameraAccessException(CameraAccessException.CAMERA_ERROR);
            String chosen = null;
            for (String id : manager.getCameraIdList()) {
                CameraCharacteristics chars = manager.getCameraCharacteristics(id);
                Integer facing = chars.get(CameraCharacteristics.LENS_FACING);
                if (facing != null && facing == CameraCharacteristics.LENS_FACING_BACK) {
                    chosen = id;
                    StreamConfigurationMap map = chars.get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP);
                    if (map != null) {
                        previewSize = choosePreviewSize(
                                map.getOutputSizes(SurfaceTexture.class),
                                textureView.getWidth(),
                                textureView.getHeight());
                    }
                    break;
                }
            }
            if (chosen == null) {
                String[] ids = manager.getCameraIdList();
                if (ids.length == 0) throw new CameraAccessException(CameraAccessException.CAMERA_ERROR);
                chosen = ids[0];
            }
            manager.openCamera(chosen, stateCallback, cameraHandler);
        } catch (Exception e) {
            Toast.makeText(this, "تعذر تشغيل الكاميرا الخلفية", Toast.LENGTH_SHORT).show();
            setResult(RESULT_CANCELED);
            finish();
        }
    }

    private static Size choosePreviewSize(Size[] choices, int viewW, int viewH) {
        if (choices == null || choices.length == 0) {
            return new Size(1280, 960);
        }
        final float target = 4f / 3f;
        return Collections.min(Arrays.asList(choices), new Comparator<Size>() {
            @Override
            public int compare(Size a, Size b) {
                float ra = Math.abs((a.getWidth() / (float) a.getHeight()) - target);
                float rb = Math.abs((b.getWidth() / (float) b.getHeight()) - target);
                int cmp = Float.compare(ra, rb);
                if (cmp != 0) return cmp;
                return Integer.compare(b.getWidth() * b.getHeight(), a.getWidth() * a.getHeight());
            }
        });
    }

    private void startPreview() {
        if (cameraDevice == null || textureView == null || !textureView.isAvailable()) return;
        try {
            SurfaceTexture texture = textureView.getSurfaceTexture();
            if (texture == null) return;
            if (previewSize == null) {
                previewSize = new Size(1280, 960);
            }
            texture.setDefaultBufferSize(previewSize.getWidth(), previewSize.getHeight());
            Surface surface = new Surface(texture);
            previewBuilder = cameraDevice.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW);
            previewBuilder.addTarget(surface);
            previewBuilder.set(CaptureRequest.CONTROL_AF_MODE, CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE);
            cameraDevice.createCaptureSession(Collections.singletonList(surface),
                    new CameraCaptureSession.StateCallback() {
                        @Override
                        public void onConfigured(CameraCaptureSession session) {
                            if (cameraDevice == null) return;
                            captureSession = session;
                            try {
                                captureSession.setRepeatingRequest(previewBuilder.build(), null, cameraHandler);
                                runOnUiThread(() -> configureTransform(textureView.getWidth(), textureView.getHeight()));
                            } catch (CameraAccessException ignored) {
                            }
                        }

                        @Override
                        public void onConfigureFailed(CameraCaptureSession session) {
                            runOnUiThread(() ->
                                    Toast.makeText(CameraCaptureActivity.this, "تعذر بدء المعاينة", Toast.LENGTH_SHORT).show());
                        }
                    }, cameraHandler);
        } catch (Exception e) {
            Toast.makeText(this, "تعذر بدء معاينة الكاميرا", Toast.LENGTH_SHORT).show();
        }
    }

    private void configureTransform(int viewWidth, int viewHeight) {
        if (textureView == null || previewSize == null || viewWidth == 0 || viewHeight == 0) return;
        float viewRatio = viewWidth / (float) viewHeight;
        float previewRatio = previewSize.getWidth() / (float) previewSize.getHeight();
        if (viewHeight > viewWidth && previewSize.getWidth() > previewSize.getHeight()) {
            previewRatio = previewSize.getHeight() / (float) previewSize.getWidth();
        }
        Matrix matrix = new Matrix();
        float scaleX = 1f;
        float scaleY = 1f;
        if (previewRatio > viewRatio) {
            scaleX = previewRatio / viewRatio;
        } else {
            scaleY = viewRatio / previewRatio;
        }
        matrix.setScale(scaleX, scaleY, viewWidth / 2f, viewHeight / 2f);
        textureView.setTransform(matrix);
    }

    private void captureStill() {
        if (capturing || textureView == null || !textureView.isAvailable()) return;
        capturing = true;
        btnShutter.setEnabled(false);
        try {
            Bitmap bmp = textureView.getBitmap();
            if (bmp == null) {
                capturing = false;
                btnShutter.setEnabled(true);
                Toast.makeText(this, "تعذر التقاط الصورة", Toast.LENGTH_SHORT).show();
                return;
            }
            int rotation = captureRotationDeg();
            bmp = applyCaptureRotation(bmp, rotation);
            if (wantsLandscapeOutput()) {
                bmp = centerCropToRatio(bmp, 4f / 3f);
            } else {
                bmp = centerCropToRatio(bmp, 3f / 4f);
            }
            File dir = new File(getCacheDir(), "shared_pdfs");
            if (!dir.exists()) {
                //noinspection ResultOfMethodCallIgnored
                dir.mkdirs();
            }
            File out = new File(dir, "cam_" + System.currentTimeMillis() + ".jpg");
            try (FileOutputStream fos = new FileOutputStream(out, false)) {
                bmp.compress(Bitmap.CompressFormat.JPEG, 90, fos);
                fos.flush();
            }
            bmp.recycle();
            if (!out.exists() || out.length() <= 0) {
                capturing = false;
                btnShutter.setEnabled(true);
                Toast.makeText(this, "تعذر حفظ الصورة", Toast.LENGTH_SHORT).show();
                return;
            }
            Intent data = new Intent();
            data.putExtra(EXTRA_PHOTO_PATH, out.getAbsolutePath());
            setResult(RESULT_OK, data);
            finish();
        } catch (Exception e) {
            capturing = false;
            btnShutter.setEnabled(true);
            Toast.makeText(this, "تعذر حفظ الصورة", Toast.LENGTH_SHORT).show();
        }
    }

    private void closeCamera() {
        try {
            if (captureSession != null) {
                captureSession.close();
                captureSession = null;
            }
        } catch (Exception ignored) {
        }
        try {
            if (cameraDevice != null) {
                cameraDevice.close();
                cameraDevice = null;
            }
        } catch (Exception ignored) {
        }
    }
}
