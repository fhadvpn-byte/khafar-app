package sa.gov.traffic.alaridah.khafar;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.content.UriMatcher;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.webkit.MimeTypeMap;

import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.util.Locale;

/**
 * مزود ملفات متوافق مع androidx FileProvider — يدعم كاميرا HONOR MagicOS
 * (query بأعمدة projection كاملة بما فيها _data) وكتابة/قراءة EXTRA_OUTPUT.
 */
public class PdfFileProvider extends ContentProvider {
    public static final String AUTHORITY = "sa.gov.traffic.alaridah.khafar.files";
    private static final int CODE_FILE = 1;
    private static final UriMatcher MATCHER = new UriMatcher(UriMatcher.NO_MATCH);

    static {
        MATCHER.addURI(AUTHORITY, "shared/*", CODE_FILE);
    }

    public static File sharedDir(Context ctx) {
        File dir = new File(ctx.getCacheDir(), "shared_pdfs");
        if (!dir.exists()) {
            //noinspection ResultOfMethodCallIgnored
            dir.mkdirs();
        }
        return dir;
    }

    public static Uri uriFor(Context ctx, String fileName) {
        return new Uri.Builder()
                .scheme("content")
                .authority(AUTHORITY)
                .appendPath("shared")
                .appendPath(fileName)
                .build();
    }

    public static File fileFor(Context ctx, String fileName) {
        String safe = fileName == null ? "file.bin" : fileName.replace("..", "_").replace("/", "_").replace("\\", "_");
        return new File(sharedDir(ctx), safe);
    }

    @Override
    public boolean onCreate() {
        Context ctx = getContext();
        if (ctx != null) {
            sharedDir(ctx);
        }
        return true;
    }

    private File resolvePath(Uri uri) throws FileNotFoundException {
        if (MATCHER.match(uri) != CODE_FILE) {
            throw new FileNotFoundException("Unsupported uri: " + uri);
        }
        Context ctx = getContext();
        if (ctx == null) {
            throw new FileNotFoundException("No context");
        }
        return fileFor(ctx, uri.getLastPathSegment());
    }

    private File resolveFile(Uri uri, boolean createIfMissing) throws FileNotFoundException {
        File f = resolvePath(uri);
        if (!f.exists()) {
            if (!createIfMissing) {
                throw new FileNotFoundException("Missing: " + f.getName());
            }
            File parent = f.getParentFile();
            if (parent != null && !parent.exists()) {
                //noinspection ResultOfMethodCallIgnored
                parent.mkdirs();
            }
            try {
                //noinspection ResultOfMethodCallIgnored
                f.createNewFile();
            } catch (IOException e) {
                throw new FileNotFoundException("Cannot create: " + f.getName());
            }
        }
        return f;
    }

    private static boolean modeAllowsWrite(String mode) {
        if (mode == null) return false;
        String m = mode.toLowerCase(Locale.US);
        return m.contains("w") || m.contains("t") || m.contains("a");
    }

    @Override
    public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        int fileMode = ParcelFileDescriptor.parseMode(mode);
        File f = resolveFile(uri, modeAllowsWrite(mode));
        return ParcelFileDescriptor.open(f, fileMode);
    }

    @Override
    public Cursor query(Uri uri, String[] projection, String selection, String[] selectionArgs, String sortOrder) {
        try {
            // مثل FileProvider: اسمح بـ query حتى قبل إنشاء الملف (كاميرا HONOR تسأل أولاً)
            File file = resolvePath(uri);
            if (projection == null) {
                projection = new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE};
            }
            String[] cols = new String[projection.length];
            Object[] vals = new Object[projection.length];
            for (int i = 0; i < projection.length; i++) {
                String col = projection[i];
                cols[i] = col;
                if (OpenableColumns.DISPLAY_NAME.equals(col)
                        || MediaStore.MediaColumns.DISPLAY_NAME.equals(col)) {
                    vals[i] = file.getName();
                } else if (OpenableColumns.SIZE.equals(col)
                        || MediaStore.MediaColumns.SIZE.equals(col)) {
                    vals[i] = file.exists() ? file.length() : 0L;
                } else if ("_data".equals(col) || MediaStore.MediaColumns.DATA.equals(col)) {
                    // عمود مطلوب من HONOR — نرجعه باسم العمود وقيمة null الآمنة (مثل FileProvider)
                    vals[i] = null;
                } else if (MediaStore.MediaColumns.MIME_TYPE.equals(col)) {
                    vals[i] = getType(uri);
                } else {
                    vals[i] = null;
                }
            }
            MatrixCursor mc = new MatrixCursor(cols, 1);
            mc.addRow(vals);
            return mc;
        } catch (Exception e) {
            return null;
        }
    }

    @Override
    public String getType(Uri uri) {
        String name = uri.getLastPathSegment();
        if (name == null || name.trim().isEmpty()) {
            return "application/octet-stream";
        }
        String lower = name.toLowerCase(Locale.US);
        if (lower.endsWith(".jpg") || lower.endsWith(".jpeg")) {
            return "image/jpeg";
        }
        if (lower.endsWith(".png")) {
            return "image/png";
        }
        if (lower.endsWith(".webp")) {
            return "image/webp";
        }
        if (lower.endsWith(".gif")) {
            return "image/gif";
        }
        if (lower.endsWith(".bmp")) {
            return "image/bmp";
        }
        if (lower.endsWith(".heic") || lower.endsWith(".heif")) {
            return "image/heic";
        }
        if (lower.endsWith(".pdf")) {
            return "application/pdf";
        }
        int dot = lower.lastIndexOf('.');
        if (dot >= 0 && dot < lower.length() - 1) {
            String ext = lower.substring(dot + 1);
            String mapped = MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext);
            if (mapped != null && !mapped.trim().isEmpty()) {
                return mapped;
            }
        }
        return "application/octet-stream";
    }

    @Override
    public Uri insert(Uri uri, ContentValues values) {
        return null;
    }

    @Override
    public int delete(Uri uri, String selection, String[] selectionArgs) {
        return 0;
    }

    @Override
    public int update(Uri uri, ContentValues values, String selection, String[] selectionArgs) {
        return 0;
    }
}
