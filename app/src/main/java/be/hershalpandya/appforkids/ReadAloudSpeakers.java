package be.hershalpandya.appforkids;

import android.graphics.drawable.Drawable;
import android.view.View;
import android.widget.Button;
import android.widget.TextView;
import be.hershalpandya.appforkids.ReadAloudPlayer.Clip;
import java.util.ArrayList;
import java.util.List;

/**
 * A 🔊 beside each text or control that has an approved clip (#75). Tapping it reads only that
 * text. While it plays, the text is marked: a ring around a button, a highlighter band over plain
 * text, which has no padding for a ring to sit in. The mark is an overlay, so it moves neither the
 * layout nor the focus.
 */
final class ReadAloudSpeakers {
  /** Puts a 🔊 after a text on its row, outside it, and returns the 🔊. */
  interface Placement {
    View place(TextView text, Runnable play);
  }

  interface CurrentClip {
    Clip get();
  }

  private final class Spoken implements ReadAloudPlayer.Listener {
    final TextView view;
    final CurrentClip currentClip;
    final Placement placement;
    View speaker;

    Spoken(TextView view, CurrentClip currentClip, Placement placement) {
      this.view = view;
      this.currentClip = currentClip;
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
    spoken.add(new Spoken(view, currentClip, placement));
  }

  /** For a new screen. */
  void clear() {
    player.stop();
    spoken.clear();
  }

  /**
   * After the screen is built or its text changes, show a 🔊 beside each visible approved reading.
   * A text that never has a clip keeps its own layout.
   */
  void refresh() {
    for (Spoken text : spoken) {
      Clip clip = text.currentClip.get();
      boolean playable =
          text.view.getVisibility() == View.VISIBLE
              && clip != null
              && player.canPlay(List.of(clip));
      if (text.speaker == null && playable) {
        text.speaker =
            text.placement.place(
                text.view,
                () -> {
                  Clip current = text.currentClip.get();
                  if (current != null) player.play(List.of(current), text);
                });
      }
      if (text.speaker == null) continue;
      View row = (View) text.speaker.getParent();
      row.setVisibility(text.view.getVisibility());
      text.speaker.setVisibility(playable ? View.VISIBLE : View.GONE);
      if (playable) text.speaker.setContentDescription("Écouter\u00A0: " + clip.text());
    }
  }

  private void unmark() {
    if (marked != null) {
      marked.getOverlay().remove(mark);
      marked = null;
    }
  }
}
