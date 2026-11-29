package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import be.hershalpandya.appforkids.ReadAloudPlayer.Clip;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.Test;

/** The 🔊 of one screen: its instruction, then each control in turn (#70). */
public final class ReadAloudPlayerTest {
  private static final Clip HEADING = new Clip("chooser-heading", "Qui va jouer ?");
  private static final Clip PLAY = new Clip("play", "Jouer");
  private static final Clip BACK = new Clip("back-to-catalogue", "Retour au catalogue");

  /** Plays nothing aloud: it records what it was asked and finishes a clip on request. */
  private static final class FakeSpeaker implements ReadAloudPlayer.Speaker {
    final List<String> started = new ArrayList<>();
    final List<String> missing = new ArrayList<>();
    Runnable finishCurrent;
    boolean playing;

    @Override
    public boolean has(String path) {
      return !missing.contains(path);
    }

    @Override
    public void start(String path, Runnable finished) {
      assertFalse("two clips at once", playing);
      playing = true;
      started.add(path);
      finishCurrent =
          () -> {
            playing = false;
            finished.run();
          };
    }

    @Override
    public void stop() {
      playing = false;
      finishCurrent = null;
    }

    void finish() {
      Runnable done = finishCurrent;
      finishCurrent = null;
      done.run();
    }
  }

  /** What the screen would highlight: the named step, or -1 when nothing is highlighted. */
  private static final class Highlights implements ReadAloudPlayer.Listener {
    final List<Integer> named = new ArrayList<>();
    int current = -1;
    int stops;

    @Override
    public void naming(int step) {
      named.add(step);
      current = step;
    }

    @Override
    public void stopped() {
      current = -1;
      stops++;
    }
  }

  private final FakeSpeaker speaker = new FakeSpeaker();
  private final ReadAloudPlayer player =
      new ReadAloudPlayer(
          Map.of(HEADING.key(), HEADING.text(), PLAY.key(), PLAY.text(), BACK.key(), BACK.text()),
          speaker);

  @Test
  public void namesTheInstructionThenEachControlInTurn() {
    Highlights highlights = new Highlights();
    player.play(List.of(HEADING, PLAY, BACK), highlights);

    assertEquals(List.of("audio/chooser-heading.mp3"), speaker.started);
    assertEquals(0, highlights.current);
    speaker.finish();
    assertEquals(1, highlights.current);
    speaker.finish();
    assertEquals(2, highlights.current);
    speaker.finish();

    assertEquals(
        List.of("audio/chooser-heading.mp3", "audio/play.mp3", "audio/back-to-catalogue.mp3"),
        speaker.started);
    assertEquals(List.of(0, 1, 2), highlights.named);
    assertEquals("the highlight goes once the last control is named", -1, highlights.current);
    assertEquals(1, highlights.stops);
  }

  @Test
  public void tappingAgainRestartsFromTheInstruction() {
    Highlights first = new Highlights();
    player.play(List.of(HEADING, PLAY, BACK), first);
    speaker.finish();

    Highlights second = new Highlights();
    player.play(List.of(HEADING, PLAY, BACK), second);

    assertEquals("the first playback's highlight is cleared", -1, first.current);
    assertEquals(0, second.current);
    assertEquals(
        List.of("audio/chooser-heading.mp3", "audio/play.mp3", "audio/chooser-heading.mp3"),
        speaker.started);
  }

  @Test
  public void stopEndsPlaybackAndTheHighlight() {
    Highlights highlights = new Highlights();
    player.play(List.of(HEADING, PLAY), highlights);

    player.stop();

    assertFalse(speaker.playing);
    assertEquals(-1, highlights.current);
    assertEquals(1, highlights.stops);
    player.stop();
    assertEquals("stopping twice reports once", 1, highlights.stops);
  }

  @Test
  public void aClipFinishingAfterAStopDoesNotResumeTheSequence() {
    Highlights highlights = new Highlights();
    player.play(List.of(HEADING, PLAY), highlights);
    Runnable lateFinish = speaker.finishCurrent;
    player.stop();

    lateFinish.run();

    assertEquals(List.of("audio/chooser-heading.mp3"), speaker.started);
    assertEquals(List.of(0), highlights.named);
  }

  @Test
  public void skipsStepsWithoutAnApprovedClipAndPlaysTheRest() {
    Clip newGameTitle = new Clip("game-nouveau-title", "Un nouveau jeu");
    Clip changedText = new Clip("play", "Jouer maintenant");
    Highlights highlights = new Highlights();

    player.play(List.of(newGameTitle, changedText, BACK), highlights);

    assertEquals("named by its place on the screen", List.of(2), highlights.named);
    assertEquals(List.of("audio/back-to-catalogue.mp3"), speaker.started);
  }

  @Test
  public void aScreenWithNoApprovedClipShowsNoSpeaker() {
    speaker.missing.add("audio/play.mp3");

    assertFalse(player.canPlay(List.of(new Clip("unknown", "Rien"), PLAY)));
    assertTrue(player.canPlay(List.of(new Clip("unknown", "Rien"), BACK)));
    assertFalse(player.canPlay(List.of()));
  }
}
