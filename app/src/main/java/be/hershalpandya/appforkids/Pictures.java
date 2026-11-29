package be.hershalpandya.appforkids;

import android.content.res.AssetManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.graphics.drawable.Drawable;
import java.io.IOException;
import java.io.InputStream;
import java.util.HashMap;
import java.util.Map;

/**
 * The bundled pictures in {@code assets/art}, decoded once. A missing picture is {@code null}: a
 * worksheet draft may have no card picture yet, and the screen then shows its subject colour.
 */
final class Pictures {
  private final AssetManager assets;
  private final Map<String, Bitmap> decoded = new HashMap<>();

  Pictures(AssetManager assets) {
    this.assets = assets;
  }

  Bitmap get(String path) {
    if (decoded.containsKey(path)) return decoded.get(path);
    Bitmap bitmap = null;
    try (InputStream in = assets.open(path)) {
      bitmap = BitmapFactory.decodeStream(in);
    } catch (IOException missing) {
      // Shown without the picture.
    }
    decoded.put(path, bitmap);
    return bitmap;
  }

  /**
   * Fills its bounds with the picture, cropping the overflow evenly. As a scroll view's background
   * it stays put while the page scrolls, so the decoration stays at the screen's edges.
   */
  static final class Backdrop extends Drawable {
    private final Bitmap bitmap;
    private final int fallback;
    private final Paint paint = new Paint(Paint.FILTER_BITMAP_FLAG);
    private final Matrix matrix = new Matrix();

    Backdrop(Bitmap bitmap, int fallback) {
      this.bitmap = bitmap;
      this.fallback = fallback;
    }

    @Override
    public void draw(Canvas canvas) {
      Rect bounds = getBounds();
      canvas.drawColor(fallback);
      if (bitmap == null || bounds.isEmpty()) return;
      float scale =
          Math.max(
              bounds.width() / (float) bitmap.getWidth(),
              bounds.height() / (float) bitmap.getHeight());
      matrix.setScale(scale, scale);
      matrix.postTranslate(
          bounds.left + (bounds.width() - bitmap.getWidth() * scale) / 2,
          bounds.top + (bounds.height() - bitmap.getHeight() * scale) / 2);
      canvas.save();
      canvas.clipRect(bounds);
      canvas.drawBitmap(bitmap, matrix, paint);
      canvas.restore();
    }

    @Override
    public void setAlpha(int alpha) {
      paint.setAlpha(alpha);
    }

    @Override
    public void setColorFilter(ColorFilter filter) {
      paint.setColorFilter(filter);
    }

    @Override
    public int getOpacity() {
      return PixelFormat.OPAQUE;
    }
  }
}
