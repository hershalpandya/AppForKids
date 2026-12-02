package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

/** Play time counts only while the exercise is on screen (#107). */
public final class PlayTimerTest {
  @Test
  public void countsOnlyWhileRunning() {
    PlayTimer timer = new PlayTimer();
    timer.reset(0);
    timer.start(1_000);
    assertTrue(timer.running());
    assertEquals(5, timer.seconds(6_000));
    timer.stop(11_000);
    assertFalse(timer.running());
    assertEquals(10, timer.seconds(500_000));
    timer.start(600_000);
    timer.stop(603_000);
    assertEquals(13, timer.seconds(900_000));
  }

  @Test
  public void resumesFromSavedSeconds() {
    PlayTimer timer = new PlayTimer();
    timer.reset(90);
    timer.start(0);
    assertEquals(100, timer.seconds(10_000));
  }

  @Test
  public void startingTwiceKeepsTheFirstStart() {
    PlayTimer timer = new PlayTimer();
    timer.reset(0);
    timer.start(0);
    timer.start(4_000);
    assertEquals(5, timer.seconds(5_000));
  }

  @Test
  public void aNightOnScreenIsCapped() {
    PlayTimer timer = new PlayTimer();
    timer.reset(0);
    timer.start(0);
    assertEquals(PlayTimer.MAX_SECONDS, timer.seconds(5L * 24 * 3600 * 1000));
  }

  @Test
  public void formatsForParents() {
    assertEquals("45 s", PlayTimer.format(45));
    assertEquals("2 min 05 s", PlayTimer.format(125));
    assertEquals("1 h 03 min", PlayTimer.format(3780));
  }
}
