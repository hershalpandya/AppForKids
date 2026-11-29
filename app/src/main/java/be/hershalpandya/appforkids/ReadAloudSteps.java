package be.hershalpandya.appforkids;

import android.graphics.drawable.Drawable;
import android.view.View;
import android.view.ViewParent;
import android.widget.Button;
import android.widget.TextView;
import androidx.core.util.Consumer;
import be.hershalpandya.appforkids.ReadAloudPlayer.Clip;
import java.util.ArrayList;
import java.util.List;

/**
 * What one screen's 🔊 reads (#70): its instructions first, then each control in screen order.
 * While a step plays, its view is marked: a ring around a button, a highlighter band over plain
 * text, which has no padding for a ring to sit in. The mark is an overlay, so it moves neither the
 * layout nor the focus.
 */
final class ReadAloudSteps implements ReadAloudPlayer.Listener {
  private record Step(TextView view, String key) {
    Clip clip() {
      return new Clip(key, view.getText().toString());
    }
  }

  private final List<Step> instructions = new ArrayList<>();
  private final List<Step> controls = new ArrayList<>();
  private final Drawable ring;
  private final Drawable band;
  private final Consumer<View> reveal;
  private List<Step> playing = List.of();
  private View marked;
  private Drawable mark;

  /**
   * {@code reveal} scrolls a step's view into sight, such as a game card lower in the catalogue.
   */
  ReadAloudSteps(Drawable ring, Drawable band, Consumer<View> reveal) {
    this.ring = ring;
    this.band = band;
    this.reveal = reveal;
  }

  void instruction(TextView view, String key) {
    instructions.add(new Step(view, key));
  }

  void control(TextView view, String key) {
    controls.add(new Step(view, key));
  }

  /** For a new screen. */
  void clear() {
    stopped();
    instructions.clear();
    controls.clear();
  }

  boolean playable(ReadAloudPlayer player) {
    return player.canPlay(clips(shown()));
  }

  /** Reads what the screen shows now, with each view's current words. */
  void play(ReadAloudPlayer player) {
    List<Step> shown = shown();
    playing = shown;
    player.play(clips(shown), this);
  }

  /** A hidden view is left out; changed words no longer match their approved clip. */
  private List<Step> shown() {
    List<Step> shown = new ArrayList<>();
    for (Step step : instructions) if (isShown(step.view)) shown.add(step);
    for (Step step : controls) if (isShown(step.view)) shown.add(step);
    return shown;
  }

  private static List<Clip> clips(List<Step> steps) {
    List<Clip> clips = new ArrayList<>();
    for (Step step : steps) clips.add(step.clip());
    return clips;
  }

  private static boolean isShown(View view) {
    for (View current = view; ; ) {
      if (current.getVisibility() != View.VISIBLE) return false;
      ViewParent parent = current.getParent();
      if (!(parent instanceof View)) return true;
      current = (View) parent;
    }
  }

  @Override
  public void naming(int step) {
    stopped();
    marked = playing.get(step).view;
    mark = marked instanceof Button ? ring : band;
    mark.setBounds(0, 0, marked.getWidth(), marked.getHeight());
    marked.getOverlay().add(mark);
    reveal.accept(marked);
  }

  @Override
  public void stopped() {
    if (marked != null) {
      marked.getOverlay().remove(mark);
      marked = null;
    }
  }
}
