package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Random;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

/** A round saves, resumes and scores the same way whichever mechanic it plays. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class RoundTest {
  private GameDefinition questions;
  private GameDefinition pairs;

  @Before
  public void loadStarters() throws Exception {
    GameRound.shuffler = new Random(11);
    questions = load(starter("compter-les-etoiles", "mathematics", "counting"));
    pairs = load(starter("les-mots-de-meme-sens", "french", "synonyms"));
  }

  @Test
  public void aQuestionRoundResumesWithItsScoreAndPlace() throws Exception {
    GameRound round = (GameRound) Round.start(questions);
    round.answer("wrong");
    round.answer(round.question().answer);
    round.advanceToNextQuestion();

    Round resumed = Round.resume(questions, saved(round));

    assertEquals(1, resumed.answeredCount());
    assertEquals(3, resumed.itemCount());
    assertEquals(1, resumed.score());
    assertFalse(resumed.isComplete());
    assertEquals(round.question(), ((GameRound) resumed).question());
  }

  @Test
  public void aMatchingRoundResumesWithItsChosenWordAndFeedback() throws Exception {
    MatchingRound round = (MatchingRound) Round.start(pairs);
    round.select(0);
    round.match(0);
    round.select(1);
    round.match(2);

    MatchingRound resumed = (MatchingRound) Round.resume(pairs, saved(round));

    assertEquals(1, resumed.answeredCount());
    assertEquals(2, resumed.score());
    assertEquals(1, resumed.selected());
    assertEquals(round.feedbackMessage(), resumed.feedbackMessage());
  }

  @Test
  public void aRoundIsCompleteOnlyOnceEveryItemIsDone() {
    GameRound round = (GameRound) Round.start(questions);
    for (int i = 0; i < round.itemCount(); i++) {
      assertFalse(round.isComplete());
      round.answer(round.question().answer);
      if (!round.isLastQuestion()) round.advanceToNextQuestion();
    }
    assertTrue(round.isComplete());
    assertEquals(GameRound.maximum(3), round.score());

    MatchingRound board = (MatchingRound) Round.start(pairs);
    for (int i = 0; i < board.itemCount(); i++) {
      board.select(i);
      board.match(i);
    }
    assertTrue(board.isComplete());
  }

  @Test
  public void nothingResumesFromAnotherRevisionOrMechanic() throws Exception {
    ExerciseProgress questionPlace = saved(Round.start(questions));
    assertNotNull(Round.resume(questions, questionPlace));
    assertNull(Round.resume(questions, null));
    assertNull(Round.resume(pairs, questionPlace));

    JSONObject newer = new JSONObject(questionPlace.toJson().toString()).put("revision", 3);
    assertNull(Round.resume(questions, ExerciseProgress.fromJson(newer)));
  }

  @Test
  public void aPlaceThatDoesNotFitTheGameIsNotResumed() throws Exception {
    ExerciseProgress tooShort =
        ExerciseProgress.questions(questions.revision, 0, GameRound.Feedback.NONE, List.of(0, 0));
    assertNull(Round.resume(questions, tooShort));

    ExerciseProgress matchedUntried =
        ExerciseProgress.matching(
            pairs.revision, List.of(0), List.of(0, 0, 0), MatchingRound.NO_SELECTION, null);
    assertNull("a matched pair needs a try", Round.resume(pairs, matchedUntried));
  }

  /** The place as it is stored: through its JSON, as {@link LocalData} keeps it. */
  private static ExerciseProgress saved(Round round) throws Exception {
    return ExerciseProgress.fromJson(new JSONObject(round.progress().toJson().toString()));
  }

  private static GameDefinition load(JSONObject draft) throws Exception {
    return GameDefinition.load(
        new ByteArrayInputStream(draft.toString().getBytes(StandardCharsets.UTF_8)),
        RuntimeEnvironment.getApplication());
  }

  private static JSONObject starter(String id, String subject, String topic) throws Exception {
    Path source = Path.of("..", "tests", "fixtures", "starter-catalogue", id + ".json");
    return new JSONObject(new String(Files.readAllBytes(source), StandardCharsets.UTF_8))
        .put("schemaVersion", 2)
        .put("revision", 2)
        .put("vocabularyVersion", 1)
        .put(
            "classification",
            new JSONArray()
                .put(
                    new JSONObject()
                        .put("subject", subject)
                        .put("topics", new JSONArray().put(topic))));
  }
}
