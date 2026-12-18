package sa.gov.traffic.alaridah.khafar;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.Matrix;
import android.graphics.SurfaceTexture;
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
import android.view.OrientationEventListener;
import android.view.Surface;
import android.view.TextureView;
import android.widget.Button;
import android.widget.Toast;

import java.io.File;
import java.io.FileOutputStream;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;

/**
 * كاميرا خلفية مدمجة داخل التطبيق — بدون ACTION_IMAGE_CAPTURE الخارجي.
 * الشاشة تبقى طولية ثابتة، واتجاه الصورة يُحسب من حساس الميل.
 */
public class CameraCaptureActivity extends Activity {
    public static final String EXTRA_PHOTO_PATH = "photo_path";

    private static final int MODE_AUTO = 0;
    private static final int MODE_LOCK_LANDSCAPE = 1;
    private static final int MODE_LOCK_PORTRAIT = 2;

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

    private OrientationEventListener orientationListener;
    private int sensorRotationDeg = 0;
    private int orientMode = MODE_AUTO;
    private int lastUiRotationDeg = 0;

    private final TextureView.SurfaceTextureListener surfaceListener = new TextureView.SurfaceTextureListener() {
        @Override
        public void onSurfaceTextureAvailable(SurfaceTexture surface, int width, int height) {
            openBackCamera();
        }

        @Override
        public void onSurfaceTextureSizeChanged(SurfaceTexture surface, int width, int height) {
            configureTransform(width, height);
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
        // قفل طولي ثابت يمنع الشاشة السوداء عند تدوير الجهاز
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
        setupOrientationListener();
        refreshOrientUi(false);
        if (Build.VERSION.SDK_INT >= 23
                && checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            Toast.makeText(this, "يلزم إذن الكاميرا", Toast.LENGTH_SHORT).show();
            setResult(RESULT_CANCELED);
            finish();
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        startCameraThread();
        if (orientationListener != null && orientationListener.canDetectOrientation()) {
            orientationListener.enable();
        }
        if (textureView.isAvailable()) {
            openBackCamera();
        } else {
            textureView.setSurfaceTextureListener(surfaceListener);
        }
    }

    @Override
    protected void onPause() {
        if (orientationListener != null) {
            orientationListener.disable();
        }
        closeCamera();
        stopCameraThread();
        super.onPause();
    }

    private void setupOrientationListener() {
        orientationListener = new OrientationEventListener(this) {
            @Override
            public void onOrientationChanged(int orientation) {
                if (orientation == OrientationEventListener.ORIENTATION_UNKNOWN) {
                    return;
                }
                int mapped = rotationFromTilt(orientation);
                if (mapped == sensorRotationDeg) {
                    return;
                }
                sensorRotationDeg = mapped;
                if (orientMode == MODE_AUTO) {
                    runOnUiThread(() -> refreshOrientUi(true));
                }
            }
        };
    }

    /**
     * زاوية الميل الحقيقية من الحساس (حتى مع قفل تدوير النظام):
     * 45..135 → +90 ، 135..225 → 180 ، 225..315 → 270 (−90) ، وإلا 0 طولي.
     */
    private static int rotationFromTilt(int orientation) {
        if (orientation >= 45 && orientation <= 135) {
            return 90;
        }
        if (orientation >= 225 && orientation <= 315) {
            return 270;
        }
        if (orientation >= 135 && orientation <= 225) {
            return 180;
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
            if (sensorRotationDeg == 90 || sensorRotationDeg == 270) {
                return sensorRotationDeg;
            }
            // مسكة العرض المعتادة عند تثبيت الوضع يدوياً والمستند على الطاولة
            return 270;
        }
        return sensorRotationDeg;
    }

    private boolean isLandscapeRotation(int rotationDeg) {
        return rotationDeg == 90 || rotationDeg == 270;
    }

    private void refreshOrientUi(boolean animate) {
        int rotation = captureRotationDeg();
        boolean landscape = isLandscapeRotation(rotation);
        String label = landscape ? "↔️ التصوير بالعرض" : "↕️ التصوير بالطول";
        if (orientMode == MODE_AUTO) {
            label = label + "  •  تلقائي";
        } else {
            label = label + "  •  مثبت";
        }
        if (btnOrientMode != null) {
            btnOrientMode.setText(label);
        }
        if (btnShutter == null) {
            return;
        }
        float target = rotation;
        if (rotation == 270) {
            target = -90f;
        }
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
        if (cameraDevice != null) return;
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
            if (Build.VERSION.SDK_INT >= 23
                    && checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
                return;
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
            return new Size(Math.max(viewW, 1280), Math.max(viewH, 720));
        }
        final int vw = Math.max(viewW, 1);
        final int vh = Math.max(viewH, 1);
        return Collections.min(Arrays.asList(choices), new Comparator<Size>() {
            @Override
            public int compare(Size a, Size b) {
                float ra = Math.abs((a.getWidth() / (float) a.getHeight()) - (vw / (float) vh));
                float rb = Math.abs((b.getWidth() / (float) b.getHeight()) - (vw / (float) vh));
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
                previewSize = new Size(1280, 720);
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
        // المعاينة غالباً أفقية بينما الشاشة عمودية — بدّل الأبعاد عند الحاجة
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
            bmp = applyCaptureRotation(bmp, captureRotationDeg());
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
