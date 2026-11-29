package be.hershalpandya.appforkids;

import android.annotation.SuppressLint;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.view.View;

// Created from validated worksheet data in Java, never inflated from XML.
@SuppressLint("ViewConstructor")
final class CakeDiagramView extends View {
  private static final int STRAWBERRY = 0xFFF487A6;
  private static final int VANILLA = 0xFFFFEAC3;
  private static final int CRUMB = 0xFFD18A56;
  private static final int FILLING = 0xFF964B38;
  private static final int CUT = 0xFF6F342C;
  private static final float CENTER_X = 80;
  private static final float CENTER_Y = 73;
  private static final float RADIUS = 55;
  private static final int[][] SQUARE_EDGE = {
    {1, -1}, {1, 0}, {1, 1}, {0, 1}, {-1, 1}, {-1, 0}, {-1, -1}, {0, -1}
  };

  private final CakeDiagram diagram;
  private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
  private final Path slice = new Path();
  private final RectF top =
      new RectF(CENTER_X - RADIUS, CENTER_Y - RADIUS, CENTER_X + RADIUS, CENTER_Y + RADIUS);

  CakeDiagramView(Context context, CakeDiagram diagram) {
    super(context);
    this.diagram = diagram;
    setContentDescription(diagram.description());
    setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_YES);
  }

  @Override
  protected void onDraw(Canvas canvas) {
    super.onDraw(canvas);
    float size = Math.min(getWidth(), getHeight());
    canvas.save();
    canvas.translate((getWidth() - size) / 2, (getHeight() - size) / 2);
    canvas.scale(size / 160, size / 160);

    paint.setColor(0xFFABC9CE);
    canvas.drawOval(5, 25, 155, 151, paint);
    paint.setColor(0xFFEFF9F8);
    canvas.drawOval(8, 23, 152, 146, paint);

    boolean round = diagram.shape().equals("round");
    drawLayer(canvas, round, 14, FILLING);
    drawLayer(canvas, round, 10, CRUMB);
    drawLayer(canvas, round, 6, FILLING);
    drawLayer(canvas, round, 3, CRUMB);

    float angle = 360f / diagram.parts();
    for (int index = 0; index < diagram.parts(); index++) {
      boolean highlighted = index < diagram.highlighted();
      float start = -45 + angle * index;
      slice.reset();
      slice.moveTo(CENTER_X, CENTER_Y);
      if (round) {
        slice.arcTo(top, start, angle);
      } else {
        int corners = 8 / diagram.parts();
        for (int offset = 0; offset <= corners; offset++) {
          int[] point = SQUARE_EDGE[(index * corners + offset) % SQUARE_EDGE.length];
          slice.lineTo(CENTER_X + RADIUS * point[0], CENTER_Y + RADIUS * point[1]);
        }
      }
      slice.close();
      paint.setColor(highlighted ? STRAWBERRY : VANILLA);
      canvas.drawPath(slice, paint);
      paint.setStyle(Paint.Style.STROKE);
      paint.setStrokeWidth(1.8f);
      paint.setColor(CUT);
      canvas.drawPath(slice, paint);
      paint.setStyle(Paint.Style.FILL);
      drawSprinkles(canvas, start + angle / 2, highlighted);
    }
    if (!round && diagram.parts() == 8) {
      paint.setColor(CUT);
      paint.setStrokeWidth(3.2f);
      canvas.drawLine(top.left, top.top, top.right, top.bottom, paint);
      canvas.drawLine(top.right, top.top, top.left, top.bottom, paint);
    }
    canvas.restore();
  }

  private void drawLayer(Canvas canvas, boolean round, int depth, int color) {
    canvas.save();
    canvas.translate(0, depth);
    paint.setColor(color);
    if (round) {
      canvas.drawOval(top, paint);
    } else {
      canvas.drawRect(top, paint);
    }
    canvas.restore();
  }

  private void drawSprinkles(Canvas canvas, float angle, boolean highlighted) {
    canvas.save();
    canvas.rotate(angle, CENTER_X, CENTER_Y);
    paint.setColor(highlighted ? 0xFF833654 : 0xFFC59052);
    canvas.drawRoundRect(109, 67, 113, 69.5f, 1.25f, 1.25f, paint);
    canvas.drawRoundRect(118, 74, 122, 76.5f, 1.25f, 1.25f, paint);
    paint.setColor(0xFFFFFBEE);
    canvas.drawCircle(111, 77, 1.6f, paint);
    canvas.restore();
  }
}
