package be.hershalpandya.appforkids;

import android.graphics.drawable.Drawable;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.View;
import android.widget.Button;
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
 */
final class ReadAloudSpeakers {
  private static final long READING_DELAY_MS = 30_000;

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
  private final List<Spoken> spoken = new ArrayList<>();
  private final Handler handler = new Handler(Looper.getMainLooper());
  private final Runnable unlock = this::refresh;
  private Map<List<Clip>, Long> availableAt = Map.of();
  private boolean delaySpeakers;
  private View marked;
  private Drawable mark;

  ReadAloudSpeakers(ReadAloudPlayer player, Drawable ring, Drawable band, Placement placement) {
    this.player = player;
    this.ring = ring;
    this.band = band;
    this.placement = placement;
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
        text.speaker.setAlpha(enabled ? 1f : 0.45f);
        if (!enabled) nextUnlock = Math.min(nextUnlock, deadline);
        String name = clips.size() == 1 ? clips.get(0).text() : text.view.getText().toString();
        text.speaker.setContentDescription(
            text.speaker.getContext().getString(R.string.listen_to, name));
      }
    }
    availableAt = visible;
    if (nextUnlock != Long.MAX_VALUE) handler.postAtTime(unlock, nextUnlock);
  }

  private void unmark() {
    if (marked != null) {
      marked.getOverlay().remove(mark);
      marked = null;
    }
  }
}
