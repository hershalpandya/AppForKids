package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import android.content.Context;
import android.content.SharedPreferences;
import java.util.List;
import java.util.Map;
import org.json.JSONObject;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

/** A saved place is a convenience: one unreadable entry must not stop play or results (#92). */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class LocalDataProgressTest {
  private static final LocalData.Child ZOE = new LocalData.Child("z", "Zoe");
  private static final ExerciseProgress FIRST_QUESTION =
      ExerciseProgress.questions(1, 0, GameRound.Feedback.NONE, List.of(0, 0, 0));

  private SharedPreferences preferences;
  private LocalData data;

  @Before
  public void openStore() {
    preferences =
        RuntimeEnvironment.getApplication().getSharedPreferences("test", Context.MODE_PRIVATE);
    preferences.edit().clear().commit();
    data = new LocalData(preferences);
  }

  @Test
  public void anUnreadableEntryIsKeptForRepairWithoutBlockingPlay() throws Exception {
    JSONObject future =
        new JSONObject(FIRST_QUESTION.toJson().toString()).put("type", "FROM_A_NEWER_BUILD");
    String damaged = new JSONObject().put("z", new JSONObject().put("other", future)).toString();
    preferences.edit().putString("progress", damaged).commit();

    assertFalse(data.progressReadable());
    assertTrue(data.saveProgress(ZOE, "game", FIRST_QUESTION));
    assertNotNull(data.progress(ZOE, "game"));
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 6, 6));
    assertNull(data.progress(ZOE, "game"));
    assertTrue(data.resetResults(new LocalData.Child("y", "Yan")));

    // Only the parent's repair, which warns that unreadable data is lost, removes the entry.
    assertFalse(data.progressReadable());
    assertTrue(preferences.getString("progress", "").contains("FROM_A_NEWER_BUILD"));
    LocalData.Recovery recovery = data.prepareRecovery();
    assertTrue(recovery.progressUnreadable);
    assertTrue(data.recoverResults(recovery));
    assertTrue(data.progressReadable());
  }

  @Test
  public void placesInRemovedGamesOrOlderRevisionsAreForgotten() {
    assertTrue(data.saveProgress(ZOE, "current", FIRST_QUESTION));
    assertTrue(data.saveProgress(ZOE, "revised", FIRST_QUESTION));
    assertTrue(data.saveProgress(ZOE, "removed", FIRST_QUESTION));

    data.dropStaleProgress(Map.of("current", 1, "revised", 2));

    assertNotNull(data.progress(ZOE, "current"));
    assertNull(data.progress(ZOE, "revised"));
    assertNull(data.progress(ZOE, "removed"));
    assertEquals(1, data.progress(ZOE, "current").revision);
  }

  @Test
  public void savedPlayTimeSurvivesAReload() {
    assertTrue(data.saveProgress(ZOE, "game", FIRST_QUESTION.withSeconds(75)));
    assertEquals(75, data.progress(ZOE, "game").seconds);
    assertEquals(0, FIRST_QUESTION.seconds);
  }

  @Test
  public void aNegativePlayTimeMakesTheEntryUnreadable() throws Exception {
    JSONObject bad = new JSONObject(FIRST_QUESTION.toJson().toString()).put("seconds", -3);
    preferences
        .edit()
        .putString("progress", new JSONObject().put("z", new JSONObject().put("g", bad)).toString())
        .commit();
    assertNull(data.progress(ZOE, "g"));
  }

  @Test
  public void theBestResultKeepsTheTimeOfThatGame() {
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 4, 6, 100));
    assertEquals(100, data.result(ZOE, "game", 1).seconds);

    // Lower score: neither the score nor the time changes.
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 3, 6, 20));
    assertEquals(4, data.result(ZOE, "game", 1).score);
    assertEquals(100, data.result(ZOE, "game", 1).seconds);

    // Same score, faster: the time improves.
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 4, 6, 60));
    assertEquals(60, data.result(ZOE, "game", 1).seconds);

    // Same score, slower: kept.
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 4, 6, 90));
    assertEquals(60, data.result(ZOE, "game", 1).seconds);

    // Higher score: replaces, even if slower.
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 6, 6, 200));
    assertEquals(6, data.result(ZOE, "game", 1).score);
    assertEquals(200, data.result(ZOE, "game", 1).seconds);
  }

  @Test
  public void anUntimedResultGainsATimeFromAnEqualScore() {
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 4, 6));
    assertEquals(0, data.result(ZOE, "game", 1).seconds);
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 4, 6, 45));
    assertEquals(45, data.result(ZOE, "game", 1).seconds);
  }
}
