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

  private final class Spoken implements ReadAloudPlayer.Listener {
    final TextView view;
    final String key;
    View speaker;

    Spoken(TextView view, String key) {
      this.view = view;
      this.key = key;
    }

    Clip clip() {
      return new Clip(key, view.getText().toString());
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
    spoken.add(new Spoken(view, key));
  }

  /** For a new screen. */
  void clear() {
    player.stop();
    spoken.clear();
  }

  /**
   * Once the screen is built: puts a 🔊 beside each text added since {@link #clear} that shows its
   * approved words. A text with no clip keeps its own layout.
   */
  void place() {
    for (Spoken text : spoken) {
      if (text.speaker == null && player.canPlay(List.of(text.clip()))) {
        text.speaker = placement.place(text.view, () -> player.play(List.of(text.clip()), text));
      }
    }
    refresh();
  }

  /**
   * After the screen changes a text's words or visibility: a 🔊 shows only while its text shows
   * words with an approved clip.
   */
  void refresh() {
    for (Spoken text : spoken) {
      if (text.speaker == null) continue;
      View row = (View) text.speaker.getParent();
      row.setVisibility(text.view.getVisibility());
      boolean playable = player.canPlay(List.of(text.clip()));
      text.speaker.setVisibility(playable ? View.VISIBLE : View.GONE);
      text.speaker.setContentDescription("Écouter\u00A0: " + text.view.getText());
    }
  }

  private void unmark() {
    if (marked != null) {
      marked.getOverlay().remove(mark);
      marked = null;
    }
  }
}
