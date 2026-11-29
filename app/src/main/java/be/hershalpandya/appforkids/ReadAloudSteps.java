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
  private record Step(TextView view, String key) {}

  private final List<Step> instructions = new ArrayList<>();
  private final List<Step> controls = new ArrayList<>();
  private final Drawable ring;
  private final Drawable band;
  private final Consumer<View> reveal;
  private Drawable mark;
  private List<Step> playing = List.of();
  private View highlighted;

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

  /**
   * The clips for what the screen shows now, with each view's current words: a hidden view is left
   * out, and changed words no longer match their approved clip.
   */
  List<Clip> clips() {
    List<Step> shown = new ArrayList<>();
    for (Step step : instructions) if (shown(step.view)) shown.add(step);
    for (Step step : controls) if (shown(step.view)) shown.add(step);
    playing = shown;
    List<Clip> clips = new ArrayList<>();
    for (Step step : shown) clips.add(new Clip(step.key, step.view.getText().toString()));
    return clips;
  }

  private static boolean shown(View view) {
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
    if (step >= playing.size()) return;
    highlighted = playing.get(step).view;
    mark = highlighted instanceof Button ? ring : band;
    mark.setBounds(0, 0, highlighted.getWidth(), highlighted.getHeight());
    highlighted.getOverlay().add(mark);
    reveal.accept(highlighted);
  }

  @Override
  public void stopped() {
    if (highlighted != null) {
      highlighted.getOverlay().remove(mark);
      highlighted = null;
    }
  }
}
