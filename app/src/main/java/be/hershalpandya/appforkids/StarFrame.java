package be.hershalpandya.appforkids;

import android.annotation.SuppressLint;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Rect;
import android.view.View;
import java.util.ArrayList;
import java.util.List;

/**
 * A row of stars to count, drawn whole: more than five go in lines of five, like a five-frame, and
 * a card too narrow for the preferred size shrinks every star alike. A child counts only whole
 * stars, so none is ever cut off by its card.
 */
// Created from validated worksheet data in Java, never inflated from XML.
@SuppressLint("ViewConstructor")
final class StarFrame extends View {
  static final int PER_LINE = 5;

  private final Bitmap star;
  private final int count;
  private final int preferredSide;
  private final int across;
  private final int above;
  private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
  private final Rect[] cells;
  private final Rect drawn = new Rect();
  private int side;

  /**
   * {@code preferredSide} is each star's size when the card is wide enough; {@code across} and
   * {@code above} are the space beside and above each star, in pixels.
   */
  StarFrame(Context context, Bitmap star, int count, int preferredSide, int across, int above) {
    super(context);
    this.star = star;
    this.count = count;
    this.preferredSide = preferredSide;
    this.across = across;
    this.above = above;
    this.side = preferredSide;
    cells = new Rect[count];
    for (int i = 0; i < count; i++) cells[i] = new Rect();
  }

  @Override
  protected void onMeasure(int widthSpec, int heightSpec) {
    int perLine = Math.min(count, PER_LINE);
    int wanted = perLine * (preferredSide + 2 * across);
    int width = MeasureSpec.getMode(widthSpec) == MeasureSpec.UNSPECIFIED ? wanted : 0;
    if (width == 0) width = MeasureSpec.getSize(widthSpec);
    side = Math.max(1, Math.min(preferredSide, width / perLine - 2 * across));
    int lines = (count + PER_LINE - 1) / PER_LINE;
    int contentWidth = perLine * (side + 2 * across);
    int measuredWidth =
        MeasureSpec.getMode(widthSpec) == MeasureSpec.EXACTLY
            ? width
            : Math.min(width, contentWidth);
    setMeasuredDimension(measuredWidth, lines * (side + 2 * above));
  }

  @Override
  protected void onLayout(boolean changed, int left, int top, int right, int bottom) {
    int perLine = Math.min(count, PER_LINE);
    int cell = side + 2 * across;
    int start = (getWidth() - perLine * cell) / 2;
    for (int i = 0; i < count; i++) {
      int x = start + (i % PER_LINE) * cell + across;
      int y = (i / PER_LINE) * (side + 2 * above) + above;
      cells[i].set(x, y, x + side, y + side);
    }
  }

  /** Where each star is drawn, in this view's coordinates, line by line. */
  List<Rect> starBounds() {
    List<Rect> bounds = new ArrayList<>();
    for (Rect cell : cells) bounds.add(new Rect(cell));
    return bounds;
  }

  @Override
  protected void onDraw(Canvas canvas) {
    float scale = Math.min((float) side / star.getWidth(), (float) side / star.getHeight());
    int width = Math.round(star.getWidth() * scale);
    int height = Math.round(star.getHeight() * scale);
    for (Rect cell : cells) {
      int x = cell.left + (side - width) / 2;
      int y = cell.top + (side - height) / 2;
      drawn.set(x, y, x + width, y + height);
      canvas.drawBitmap(star, null, drawn, paint);
    }
  }
}
