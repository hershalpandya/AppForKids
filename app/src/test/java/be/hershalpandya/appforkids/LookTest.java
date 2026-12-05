package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import java.util.ArrayList;
import java.util.List;
import org.junit.Test;

/** Every look keeps the agreed contrast rules (R2 in docs/proposed-visual-direction.md). */
public final class LookTest {
  private static final double TEXT = 4.5;
  private static final double LARGE_TEXT_OR_EDGE = 3.0;
  private static final int WHITE = 0xffffffff;

  @Test
  public void everyLookKeepsTheContrastRules() {
    List<String> faults = new ArrayList<>();
    for (Look look : Look.values()) {
      Look.Palette c = look.colors;
      need(faults, look, "words on panels", c.ink(), c.surface(), TEXT);
      need(faults, look, "words in the play area", c.ink(), c.task(), TEXT);
      need(faults, look, "words on the waiting tiles", c.ink(), c.waiting(), TEXT);
      need(faults, look, "words on the backdrop colour", c.onPage(), c.page(), TEXT);
      need(faults, look, "the app name", c.brand(), c.page(), TEXT);
      // Main buttons use 26sp text or larger.
      need(faults, look, "main button words", c.onPrimary(), c.primary(), LARGE_TEXT_OR_EDGE);
      need(faults, look, "button edges on panels", c.edge(), c.surface(), LARGE_TEXT_OR_EDGE);
      need(faults, look, "matched words", c.goodInk(), c.goodSoft(), TEXT);
      need(faults, look, "matched tile edges", c.goodDepth(), c.goodSoft(), LARGE_TEXT_OR_EDGE);
      need(faults, look, "the right answer's number", WHITE, c.good(), LARGE_TEXT_OR_EDGE);
      need(faults, look, "the chosen word", WHITE, c.selection(), TEXT);
      need(faults, look, "the mathematics label", WHITE, c.mathematics(), TEXT);
      need(faults, look, "the language label", WHITE, c.language(), TEXT);
      need(faults, look, "a retry hint", c.ink(), Look.ATTENTION, TEXT);
      need(faults, look, "a retry card's edge", Look.ATTENTION_EDGE, Look.ATTENTION, 3.0);
    }
    assertTrue(String.join("\n", faults), faults.isEmpty());
  }

  @Test
  public void anUnknownSavedLookFallsBackToTheDefault() {
    assertEquals(Look.COSMOS, Look.named("cosmos"));
    assertEquals(Look.DEFAULT, Look.named("disparu"));
    assertEquals(Look.DEFAULT, Look.named(null));
  }

  private static void need(
      List<String> faults, Look look, String what, int foreground, int background, double ratio) {
    double actual = Look.contrast(foreground, background);
    if (actual < ratio) {
      faults.add(String.format("%s: %s at %.2f:1, needs %.1f:1", look.id, what, actual, ratio));
    }
  }
}
