package be.hershalpandya.appforkids;

import static org.junit.Assert.assertTrue;

import java.util.ArrayList;
import java.util.List;
import org.junit.Test;

/** The look keeps the agreed contrast rules (R2 in docs/proposed-visual-direction.md). */
public final class LookTest {
  private static final double TEXT = 4.5;
  private static final double LARGE_TEXT_OR_EDGE = 3.0;
  private static final int WHITE = 0xffffffff;

  @Test
  public void theLookKeepsTheContrastRules() {
    List<String> faults = new ArrayList<>();
    Look.Palette c = Look.COLORS;
    need(faults, "words on panels", c.ink(), c.surface(), TEXT);
    need(faults, "words in the play area", c.ink(), c.task(), TEXT);
    need(faults, "words on the waiting tiles", c.ink(), c.waiting(), TEXT);
    need(faults, "words on the backdrop colour", c.onPage(), c.page(), TEXT);
    need(faults, "the app name", c.brand(), c.page(), TEXT);
    // Main buttons use 26sp text or larger.
    need(faults, "main button words", c.onPrimary(), c.primary(), LARGE_TEXT_OR_EDGE);
    need(faults, "button edges on panels", c.edge(), c.surface(), LARGE_TEXT_OR_EDGE);
    need(faults, "matched words", c.goodInk(), c.goodSoft(), TEXT);
    need(faults, "matched tile edges", c.goodDepth(), c.goodSoft(), LARGE_TEXT_OR_EDGE);
    need(faults, "the right answer's number", WHITE, c.good(), LARGE_TEXT_OR_EDGE);
    need(faults, "the chosen word", WHITE, c.selection(), TEXT);
    need(faults, "the mathematics label", WHITE, c.mathematics(), TEXT);
    need(faults, "the language label", WHITE, c.language(), TEXT);
    need(faults, "a retry hint", c.ink(), Look.ATTENTION, TEXT);
    need(faults, "a retry card's edge", Look.ATTENTION_EDGE, Look.ATTENTION, 3.0);
    assertTrue(String.join("\n", faults), faults.isEmpty());
  }

  private static void need(
      List<String> faults, String what, int foreground, int background, double ratio) {
    double actual = Look.contrast(foreground, background);
    if (actual < ratio) {
      faults.add(String.format("%s at %.2f:1, needs %.1f:1", what, actual, ratio));
    }
  }
}
