package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class WorksheetPresentationTest {
  @Test
  public void previewReadsApprovedPromptAndRetryButSkipsMismatchedChoice() throws Exception {
    String id = "compter-les-etoiles";
    JSONObject draft = starter(id, "mathematics", "counting");
    String prompt = draft.getString("instructions");
    JSONObject question = draft.getJSONArray("questions").getJSONObject(0);
    question.put("prompt", prompt);
    question.getJSONArray("choices").put(2, AppScreens.P1_GAME);
    question.put(
        "presentation",
        new JSONObject()
            .put("prompt", clip(id, "instructions"))
            .put("choice-1", clip(id, "title"))
            .put("choice-3", clip(id, "title"))
            .put("retryFeedback", clip(id, "retry-1")));

    AppScreens app = preview(draft, AppScreens.P1_GAME);
    app.speakerBeside(prompt).speakerBeside(AppScreens.P1_GAME);
    assertFalse(app.speakers().contains("3"));
    app.tap("3").speakerBeside(question.getString("retryFeedback"));
    app.tap("4");
    assertFalse(app.speakers().contains(question.getString("retryFeedback")));
  }

  @Test
  public void matchingPreviewShowsTheCurrentRetrySpeaker() throws Exception {
    String id = "les-mots-de-meme-sens";
    JSONObject draft = starter(id, "french", "synonyms");
    JSONObject pair = draft.getJSONArray("pairs").getJSONObject(0);
    pair.put("presentation", new JSONObject().put("retryFeedback", clip(id, "retry-1")));

    AppScreens app = preview(draft, AppScreens.P3_GAME);
    app.tap("content").tap("débuter").speakerBeside(pair.getString("retryFeedback"));
    app.tap("heureux");
    assertFalse(app.speakers().contains(pair.getString("retryFeedback")));
  }

  @Test
  public void matchingTileFitsItsWordSymbolAndSpeakerOnAPhone() throws Exception {
    String id = "les-mots-de-meme-sens";
    JSONObject draft = starter(id, "french", "synonyms");
    JSONObject pair = draft.getJSONArray("pairs").getJSONObject(0);
    pair.put("left", AppScreens.P3_GAME);
    pair.put(
        "presentation", new JSONObject().put("left", clip(id, "title").put("symbol", "language")));

    AppScreens app = preview(draft, AppScreens.P3_GAME, Device.PHONE_100);
    assertTrue(app.speakers().contains(AppScreens.P3_GAME));
    app.checkLayout("matching tile with a symbol and speaker");
    app.tap(AppScreens.P3_GAME).tap("heureux");
    assertTrue(app.speakers().contains(AppScreens.P3_GAME));
  }

  @Test
  public void loadsCompletionAudioWithOrWithoutWorkedExampleAudio() throws Exception {
    String id = "compter-les-etoiles";
    JSONObject draft = starter(id, "mathematics", "counting");
    JSONObject presentation = new JSONObject().put("completionMessage", clip(id, "completion"));
    draft.put("presentation", presentation);

    GameDefinition completionOnly = load(draft);
    assertEquals(
        "game-compter-les-etoiles-completion", completionOnly.completionPresentation.clip());
    assertEquals(GamePresentation.NONE, completionOnly.workedExamplePresentation);

    presentation.put("workedExample", clip(id, "worked-example"));
    GameDefinition both = load(draft);
    assertEquals("game-compter-les-etoiles-completion", both.completionPresentation.clip());
    assertEquals("game-compter-les-etoiles-worked-example", both.workedExamplePresentation.clip());
  }

  @Test
  public void shuffledGamesKeepTheirPlayOrderWhenResumed() throws Exception {
    JSONObject draft =
        starter("compter-les-etoiles", "mathematics", "counting")
            .put("vocabularyVersion", 3)
            .put("questionOrder", "shuffled");
    GameDefinition game = load(draft);
    assertTrue(game.shuffled);

    GameRound.shuffler = new java.util.Random(3);
    GameRound round = new GameRound(game);
    for (int i = 0; i < 20 && round.order().equals(java.util.List.of(0, 1, 2)); i++) {
      round = new GameRound(game);
    }
    java.util.List<Integer> order = round.order();
    assertEquals(java.util.Set.of(0, 1, 2), new java.util.HashSet<>(order));
    assertFalse("rounds change the order", order.equals(java.util.List.of(0, 1, 2)));
    assertEquals(game.questions.get(order.get(0)), round.question());

    ExerciseProgress saved =
        ExerciseProgress.questions(
            game.revision, 0, GameRound.Feedback.NONE, java.util.List.of(0, 0, 0), order);
    GameRound resumed = GameRound.restore(game, ExerciseProgress.fromJson(saved.toJson()));
    assertEquals(order, resumed.order());
    assertEquals(round.question(), resumed.question());

    GameDefinition fixed = load(starter("compter-les-etoiles", "mathematics", "counting"));
    assertEquals(java.util.List.of(0, 1, 2), new GameRound(fixed).order());
  }

  @Test
  public void roundsAskOneRandomFormOfEachQuestionAndKeepItWhenResumed() throws Exception {
    JSONObject draft = starter("compter-les-etoiles", "mathematics", "counting");
    JSONObject first = draft.getJSONArray("questions").getJSONObject(0);
    draft
        .getJSONArray("questions")
        .getJSONObject(0)
        .put(
            "variations",
            new JSONArray()
                .put(new JSONObject(first.toString()).put("prompt", "Variante A"))
                .put(new JSONObject(first.toString()).put("prompt", "Variante B")));
    GameDefinition game = load(draft);
    assertEquals(2, game.questions.get(0).variations.size());
    assertEquals(0, game.questions.get(1).variations.size());

    java.util.Set<String> prompts = new java.util.HashSet<>();
    GameRound round = null;
    for (int seed = 0; seed < 40; seed++) {
      GameRound.shuffler = new java.util.Random(seed);
      round = new GameRound(game);
      assertEquals(0, (int) round.variants().get(1));
      prompts.add(round.question().prompt);
    }
    assertEquals(java.util.Set.of(first.getString("prompt"), "Variante A", "Variante B"), prompts);

    GameRound.shuffler = new java.util.Random(5);
    round = new GameRound(game);
    ExerciseProgress saved =
        ExerciseProgress.questions(
            game.revision,
            0,
            GameRound.Feedback.NONE,
            java.util.List.of(0, 0, 0),
            round.order(),
            round.variants());
    GameRound resumed = GameRound.restore(game, ExerciseProgress.fromJson(saved.toJson()));
    assertEquals(round.variants(), resumed.variants());
    assertEquals(round.question(), resumed.question());

    ExerciseProgress outOfRange =
        ExerciseProgress.questions(
            game.revision,
            0,
            GameRound.Feedback.NONE,
            java.util.List.of(0, 0, 0),
            java.util.List.of(),
            java.util.List.of(0, 1, 0));
    assertNull("question 2 has no variation 1", GameRound.restore(game, outOfRange));
    ExerciseProgress older =
        ExerciseProgress.questions(
            game.revision, 0, GameRound.Feedback.NONE, java.util.List.of(0, 0, 0));
    assertEquals(first.getString("prompt"), GameRound.restore(game, older).question().prompt);
  }

  @Test
  public void matchingRoundsPlayOneSetOfPairsAndKeepItWhenResumed() throws Exception {
    JSONObject draft = starter("les-mots-de-meme-sens", "french", "synonyms");
    JSONArray base = draft.getJSONArray("pairs");
    JSONArray other = new JSONArray();
    for (int i = 0; i < base.length(); i++) {
      other.put(
          new JSONObject(base.getJSONObject(i).toString())
              .put("left", "gauche" + i)
              .put("right", "droite" + i));
    }
    GameDefinition game = load(draft.put("pairVariations", new JSONArray().put(other)));
    assertEquals(2, game.pairForms.size());

    java.util.Set<String> firsts = new java.util.HashSet<>();
    MatchingRound round = null;
    GameRound.shuffler = new java.util.Random(7);
    for (int i = 0; i < 30; i++) {
      round = MatchingRound.start(game);
      firsts.add(round.pairs().get(0).left);
    }
    assertEquals(2, firsts.size());

    GameRound.shuffler = new java.util.Random(1);
    round = MatchingRound.start(game);
    ExerciseProgress saved =
        ExerciseProgress.matching(
            game.revision,
            java.util.List.of(),
            round.attemptCounts(),
            MatchingRound.NO_SELECTION,
            null,
            round.variant());
    saved = ExerciseProgress.fromJson(saved.toJson());
    MatchingRound resumed = MatchingRound.restore(game.pairsFor(saved), saved);
    assertEquals(round.pairs().get(0).left, resumed.pairs().get(0).left);

    ExerciseProgress outOfRange =
        ExerciseProgress.matching(
            game.revision,
            java.util.List.of(),
            round.attemptCounts(),
            MatchingRound.NO_SELECTION,
            null,
            2);
    assertNull(MatchingRound.restore(game.pairsFor(outOfRange), outOfRange));
  }

  @Test
  public void longStarRowsShowEveryStarWhole() throws Exception {
    String nine = "★ ★ ★ ★ ★ ★ ★ ★ ★";
    for (Device device : new Device[] {Device.TABLET_100, Device.TABLET_130, Device.PHONE_100}) {
      JSONObject draft = starter("compter-les-etoiles", "mathematics", "counting");
      JSONObject first = draft.getJSONArray("questions").getJSONObject(0);
      first.put("visualRows", new JSONArray().put(nine));
      JSONArray forms = first.optJSONArray("variations");
      for (int i = 0; forms != null && i < forms.length(); i++) {
        forms.getJSONObject(i).put("visualRows", new JSONArray().put(nine));
      }
      preview(draft, AppScreens.P1_GAME, device).picturesWhole(nine);
    }
  }

  @Test
  public void questionPictureShowsWithItsDescription() throws Exception {
    JSONObject draft =
        starter("compter-les-etoiles", "mathematics", "counting").put("vocabularyVersion", 3);
    draft
        .getJSONArray("questions")
        .getJSONObject(0)
        .put(
            "picture",
            new JSONObject().put("art", "planets/mars").put("description", "Une planète rouge"));
    GameDefinition game = load(draft);
    assertEquals("art/planets/mars.webp", game.questions.get(0).picture.path());
    assertTrue(preview(draft, AppScreens.P1_GAME).hasDescription("Une planète rouge"));
  }

  @Test
  @GraphicsMode(GraphicsMode.Mode.NATIVE)
  public void questionCueAndEmptyVisualAreaOnAPhone() throws Exception {
    Path fixture = Path.of("..", "tests", "fixtures", "le-verbe-aller.json");
    JSONObject draft =
        new JSONObject(new String(Files.readAllBytes(fixture), StandardCharsets.UTF_8));
    AppScreens app = preview(draft, draft.getString("title"), Device.PHONE_100);
    app.capture("question-text-cue");
    app.tap("allons").tap("Suivant").capture("question-no-visual");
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

  private static JSONObject clip(String id, String suffix) throws Exception {
    return new JSONObject().put("clip", "game-" + id + "-" + suffix);
  }

  private static AppScreens preview(JSONObject draft, String title) throws Exception {
    return preview(draft, title, Device.TABLET_100);
  }

  private static AppScreens preview(JSONObject draft, String title, Device device)
      throws Exception {
    Path file =
        RuntimeEnvironment.getApplication().getFilesDir().toPath().resolve("worksheet-draft.json");
    Files.write(file, draft.toString().getBytes(StandardCharsets.UTF_8));
    try {
      return new AppScreens(device).launch().tap(title).tap("Jouer");
    } finally {
      Files.delete(file);
    }
  }
}
