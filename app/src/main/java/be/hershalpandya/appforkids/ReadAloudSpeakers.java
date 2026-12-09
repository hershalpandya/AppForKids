package be.hershalpandya.appforkids;

import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.Paint;
import android.graphics.PixelFormat;
import android.graphics.RectF;
import android.graphics.drawable.Drawable;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.View;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.TextView;
import be.hershalpandya.appforkids.ReadAloudPlayer.Clip;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * A 🔊 beside each text or control that has an approved clip (#75). Tapping it reads only that
 * text. While it plays, the text is marked: a ring around a button, a highlighter band over plain
 * text, which has no padding for a ring to sit in. The mark is an overlay, so it moves neither the
 * layout nor the focus.
 *
 * <p>In P3 and later games each 🔊 waits {@link #READING_DELAY_MS} before it can be tapped, so the
 * child tries to read first (#124). A ring around the dimmed 🔊 fills while it waits (#191).
 */
final class ReadAloudSpeakers {
  private static final long READING_DELAY_MS = 15_000;
  private static final long RING_TICK_MS = 100;

  /** How visible a waiting 🔊 stays, as a fraction and as an image alpha. */
  private static final float WAITING_OPACITY = 0.45f;

  /** Puts a 🔊 after a text on its row, outside it, and returns the 🔊. */
  interface Placement {
    View place(TextView text, Runnable play);
  }

  interface CurrentClip {
    Clip get();
  }

  /** Clips read one after another for one text, such as « Meilleur score · 5 · sur · 6 ». */
  interface CurrentClips {
    List<Clip> get();
  }

  private final class Spoken implements ReadAloudPlayer.Listener {
    final TextView view;
    final CurrentClips currentClips;
    final Placement placement;
    View speaker;
    WaitRing waitRing;

    Spoken(TextView view, CurrentClips currentClips, Placement placement) {
      this.view = view;
      this.currentClips = currentClips;
      this.placement = placement;
    }

    @Override
    public void naming(int step) {
      unmark();
      marked = view;
      mark = view instanceof Button ? ring : band;
      mark.setBounds(0, 0, view.getWidth(), view.getHeight());
      view.getOverlay().add(mark);
    }

    @Override
    public void stopped() {
      unmark();
    }
  }

  private final ReadAloudPlayer player;
  private final Drawable ring;
  private final Drawable band;
  private final Placement placement;
  private final float ringWidth;
  private final List<Spoken> spoken = new ArrayList<>();
  private final Handler handler = new Handler(Looper.getMainLooper());
  private final Runnable unlock = this::refresh;
  private final Runnable fill = this::fillRings;
  private Map<List<Clip>, Long> availableAt = Map.of();
  private boolean delaySpeakers;
  private View marked;
  private Drawable mark;

  ReadAloudSpeakers(
      ReadAloudPlayer player, Drawable ring, Drawable band, Placement placement, float ringWidth) {
    this.player = player;
    this.ring = ring;
    this.band = band;
    this.placement = placement;
    this.ringWidth = ringWidth;
  }

  /** Reads {@code view}'s words with the clip {@code key}, if it was approved for those words. */
  void add(TextView view, String key) {
    add(view, () -> new Clip(key, view.getText().toString()));
  }

  /** For text that changes during play or includes a visual selection marker. */
  void add(TextView view, CurrentClip currentClip) {
    add(view, currentClip, placement);
  }

  void add(TextView view, CurrentClip currentClip, Placement placement) {
    spoken.add(
        new Spoken(
            view,
            () -> {
              Clip clip = currentClip.get();
              return clip == null ? null : List.of(clip);
            },
            placement));
  }

  /** Reads {@code view} as {@code clips} in turn; the 🔊 shows only if every clip is approved. */
  void addSequence(TextView view, List<Clip> clips) {
    spoken.add(new Spoken(view, () -> clips, placement));
  }

  private boolean canPlayAll(List<Clip> clips) {
    if (clips == null || clips.isEmpty()) return false;
    for (Clip clip : clips) if (!player.canPlay(List.of(clip))) return false;
    return true;
  }

  /** Rebuilds the views while keeping the deadlines for text that is still on screen. */
  void clear() {
    handler.removeCallbacks(unlock);
    handler.removeCallbacks(fill);
    player.stop();
    spoken.clear();
  }

  void startScreen(boolean delaySpeakers) {
    this.delaySpeakers = delaySpeakers;
    availableAt = Map.of();
  }

  /**
   * After the screen is built or its text changes, show a 🔊 beside each visible approved reading.
   * A text that never has a clip keeps its own layout.
   */
  void refresh() {
    handler.removeCallbacks(unlock);
    handler.removeCallbacks(fill);
    long now = SystemClock.uptimeMillis();
    long nextUnlock = Long.MAX_VALUE;
    Map<List<Clip>, Long> visible = new HashMap<>();
    for (Spoken text : spoken) {
      List<Clip> clips = text.currentClips.get();
      boolean playable = text.view.getVisibility() == View.VISIBLE && canPlayAll(clips);
      if (text.speaker == null && playable) {
        text.speaker =
            text.placement.place(
                text.view,
                () -> {
                  List<Clip> current = text.currentClips.get();
                  if (text.speaker.isEnabled() && current != null) player.play(current, text);
                });
      }
      if (text.speaker == null) continue;
      View row = (View) text.speaker.getParent();
      row.setVisibility(text.view.getVisibility());
      text.speaker.setVisibility(playable ? View.VISIBLE : View.GONE);
      if (playable) {
        Long existingDeadline = availableAt.get(clips);
        long deadline = now;
        if (delaySpeakers) {
          deadline = existingDeadline == null ? now + READING_DELAY_MS : existingDeadline;
        }
        visible.put(clips, deadline);
        boolean enabled = deadline <= now;
        text.speaker.setEnabled(enabled);
        dim(text.speaker, !enabled);
        if (enabled) {
          clearRing(text);
        } else if (text.waitRing == null || text.waitRing.deadline != deadline) {
          text.waitRing = new WaitRing(deadline, ringColor(text.speaker), ringWidth);
          text.speaker.setForeground(text.waitRing);
        }
        if (!enabled) nextUnlock = Math.min(nextUnlock, deadline);
        String name = clips.size() == 1 ? clips.get(0).text() : text.view.getText().toString();
        text.speaker.setContentDescription(
            text.speaker.getContext().getString(R.string.listen_to, name));
      } else {
        clearRing(text);
      }
    }
    availableAt = visible;
    if (nextUnlock != Long.MAX_VALUE) {
      handler.postAtTime(unlock, nextUnlock);
      fillRings();
    }
  }

  /** Moves every waiting ring on to the time that has passed, until the last 🔊 unlocks. */
  private void fillRings() {
    long now = SystemClock.uptimeMillis();
    boolean waiting = false;
    for (Spoken text : spoken) {
      if (text.waitRing == null) continue;
      text.waitRing.fillTo(now);
      waiting |= now < text.waitRing.deadline;
    }
    if (waiting) handler.postDelayed(fill, RING_TICK_MS);
  }

  private static void clearRing(Spoken text) {
    text.speaker.setForeground(null);
    text.waitRing = null;
  }

  /** The 🔊 icon fades while it waits; the ring around it keeps its full colour. */
  private static void dim(View speaker, boolean waiting) {
    if (speaker instanceof ImageView image) {
      image.setImageAlpha(waiting ? Math.round(255 * WAITING_OPACITY) : 255);
    } else {
      speaker.setAlpha(waiting ? WAITING_OPACITY : 1f);
    }
  }

  /** The ring takes the 🔊's own colour, which follows the look. */
  private static int ringColor(View speaker) {
    if (speaker instanceof ImageView image && image.getImageTintList() != null) {
      return image.getImageTintList().getDefaultColor();
    }
    return 0xFF000000;
  }

  /**
   * A ring around a waiting 🔊 that fills clockwise from the top, so the child can see the 🔊 is
   * getting ready. It shows no numbers: it is not a countdown to beat (R7). Its level, 0 to 10000,
   * is how much of the wait has passed.
   */
  static final class WaitRing extends Drawable {
    private static final int TRACK_ALPHA = 90;
    final long deadline;
    private final Paint track = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint filled = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF oval = new RectF();

    WaitRing(long deadline, int color, float width) {
      this.deadline = deadline;
      for (Paint paint : new Paint[] {track, filled}) {
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(width);
        paint.setColor(color);
      }
      filled.setStrokeCap(Paint.Cap.ROUND);
      track.setAlpha(TRACK_ALPHA);
      fillTo(SystemClock.uptimeMillis());
    }

    /** Sets the level to the share of the wait that has passed at {@code now}. */
    void fillTo(long now) {
      long left = Math.max(0, deadline - now);
      setLevel((int) (10_000 - Math.min(10_000, left * 10_000 / READING_DELAY_MS)));
    }

    @Override
    protected boolean onLevelChange(int level) {
      invalidateSelf();
      return true;
    }

    @Override
    public void draw(Canvas canvas) {
      float inset = track.getStrokeWidth() / 2;
      float size = Math.min(getBounds().width(), getBounds().height()) - 2 * inset;
      oval.set(0, 0, size, size);
      oval.offset(getBounds().exactCenterX() - size / 2, getBounds().exactCenterY() - size / 2);
      canvas.drawOval(oval, track);
      canvas.drawArc(oval, -90, 360f * getLevel() / 10_000, false, filled);
    }

    @Override
    public void setAlpha(int alpha) {
      filled.setAlpha(alpha);
      track.setAlpha(alpha * TRACK_ALPHA / 255);
    }

    @Override
    public void setColorFilter(ColorFilter filter) {
      track.setColorFilter(filter);
      filled.setColorFilter(filter);
    }

    @Override
    public int getOpacity() {
      return PixelFormat.TRANSLUCENT;
    }
  }

  private void unmark() {
    if (marked != null) {
      marked.getOverlay().remove(mark);
      marked = null;
    }
  }
}
