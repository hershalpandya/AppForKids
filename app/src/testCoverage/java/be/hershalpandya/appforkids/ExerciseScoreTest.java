package be.hershalpandya.appforkids;

import static be.hershalpandya.appforkids.AppScreens.P1_GAME;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

/** Scores stay visible to a parent while a child is still working through a game. */
@RunWith(RobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 35)
public final class ExerciseScoreTest {
  @Test
  public void parentSeesThePartialScoreEarnedOnTheSecondTry() {
    AppScreens app = new AppScreens(Device.TABLET_100);
    app.launch().addChild("Zoe").tap("Zoe").tap(P1_GAME).tap("Jouer");
    app.tap("3").tap("4").tap("Retour au catalogue");
    app.speakerBeside("En cours\u00A0: 1/6 · 1/3 éléments");
    app.tap("Changer d’enfant");
    app.tap("Espace parents").passParentCheck();

    assertTrue(
        app.visibleTexts().toString(),
        app.hasText("Les étoiles à compter — En cours\u00A0: 1/6 · 1/3 éléments"));
  }

  @Test
  public void savedPlaceAndAttemptsSurviveActivityRestart() {
    AppScreens app = new AppScreens(Device.TABLET_100);
    app.launch()
        .addChild("Zoe")
        .tap("Zoe")
        .tap(P1_GAME)
        .tap("Jouer")
        .tap("3")
        .tap("4")
        .tap("Suivant")
        .tap("Retour au catalogue")
        .relaunch()
        .tap("Zoe")
        .tap(P1_GAME);

    assertTrue(app.visibleTexts().toString(), app.hasText("Question 2 sur 3"));
    app.tap("Retour au catalogue").tap("Changer d’enfant").tap("Espace parents").passParentCheck();
    assertTrue(app.hasText("Les étoiles à compter — En cours\u00A0: 1/6 · 1/3 éléments"));
  }

  @Test
  public void progressBelongsToTheChildWhoStartedTheGame() {
    AppScreens app = new AppScreens(Device.TABLET_100);
    app.launch()
        .addChild("Zoe")
        .addChild("Noah")
        .tap("Zoe")
        .tap(P1_GAME)
        .tap("Jouer")
        .tap("3")
        .tap("Retour au catalogue")
        .tap("Changer d’enfant")
        .tap("Noah")
        .tap(P1_GAME);

    assertTrue(app.visibleTexts().toString(), app.hasText("Jouer"));
    assertFalse(app.hasText("Question 1 sur 3"));
    app.tap("Retour au catalogue").tap("Changer d’enfant").tap("Espace parents").passParentCheck();
    assertTrue(app.hasText("Zoe"));
    assertTrue(app.hasText("Les étoiles à compter — En cours\u00A0: 0/6 · 0/3 éléments"));
  }

  @Test
  public void parentCanResetAnUnfinishedExercise() {
    AppScreens app = new AppScreens(Device.TABLET_100);
    app.launch()
        .addChild("Zoe")
        .tap("Zoe")
        .tap(P1_GAME)
        .tap("Jouer")
        .tap("3")
        .tap("Retour au catalogue")
        .tap("Changer d’enfant")
        .tap("Espace parents")
        .passParentCheck();
    assertTrue(app.hasText("Les étoiles à compter — En cours\u00A0: 0/6 · 0/3 éléments"));

    app.tapStartingWith("Réinitialiser les résultats et la progression").confirmDialog();

    assertTrue(app.hasText("Aucune partie commencée."));
    assertFalse(app.hasText("Les étoiles à compter — En cours\u00A0: 0/6 · 0/3 éléments"));
  }

  @Test
  public void parentSeesBestScoreForACompletedGame() {
    AppScreens app = new AppScreens(Device.TABLET_100);
    app.launch()
        .addChild("Zoe")
        .tap("Zoe")
        .tap(AppScreens.P3_GAME)
        .tap("Jouer")
        .tap("content")
        .tap("heureux")
        .tap("commencer")
        .tap("débuter")
        .tap("joli")
        .tap("beau")
        .tap("Terminer")
        .tap("Retour au catalogue")
        .tap("Changer d’enfant")
        .tap("Espace parents")
        .passParentCheck();

    assertTrue(app.hasText("Les mots de même sens — Meilleur score\u00A0: 6/6"));
  }

  @Test
  public void completedCardKeepsItsSpeakerAndShowsTheScoreApart() {
    AppScreens app = new AppScreens(Device.TABLET_100);
    app.launch().addChild("Zoe").tap("Zoe").tap(AppScreens.P3_GAME).tap("Jouer");
    for (String word : new String[] {"content", "heureux", "commencer", "débuter", "joli", "beau"})
      app.tap(word);
    app.tap("Terminer").tap("Retour au catalogue");

    app.speakerBeside("★ Jeu terminé").speakerBeside("Meilleur score\u00A0: 6/6");
  }

  @Test
  public void matchingFeedbackAndAttemptCountResumeAfterRestart() {
    AppScreens app = new AppScreens(Device.TABLET_100);
    app.launch()
        .addChild("Zoe")
        .tap("Zoe")
        .tap(AppScreens.P3_GAME)
        .tap("Jouer")
        .tap("content")
        .tap("débuter")
        .tap("Retour au catalogue")
        .relaunch()
        .tap("Zoe")
        .tap(AppScreens.P3_GAME);

    assertTrue(app.hasText("Sami est content de gagner. Quel mot dit aussi qu’il a de la joie ?"));
    app.tap("heureux")
        .tap("Retour au catalogue")
        .tap("Changer d’enfant")
        .tap("Espace parents")
        .passParentCheck();
    assertTrue(app.hasText("Les mots de même sens — En cours\u00A0: 1/6 · 1/3 éléments"));
  }

  @Test
  public void threeAttemptsEarnNoPoints() {
    AppScreens app = new AppScreens(Device.TABLET_100);
    app.launch()
        .addChild("Zoe")
        .tap("Zoe")
        .tap(AppScreens.P3_GAME)
        .tap("Jouer")
        .tap("content")
        .tap("débuter")
        .tap("beau")
        .tap("heureux")
        .tap("Retour au catalogue")
        .tap("Changer d’enfant")
        .tap("Espace parents")
        .passParentCheck();

    assertTrue(app.hasText("Les mots de même sens — En cours\u00A0: 0/6 · 1/3 éléments"));
  }

  @Test
  public void aRotationKeepsTheQuestionItsRetryAndItsPoints() {
    AppScreens app = new AppScreens(Device.TABLET_100);
    app.launch().addChild("Zoe").tap("Zoe").tap(P1_GAME).tap("Jouer").tap("3").rotate();

    assertTrue(app.visibleTexts().toString(), app.hasText("Question 1 sur 3"));
    app.tap("4").tap("Suivant").rotate();
    assertTrue(app.visibleTexts().toString(), app.hasText("Question 2 sur 3"));
    app.tap("Retour au catalogue").speakerBeside("En cours\u00A0: 1/6 · 1/3 éléments");
  }

  @Test
  public void aRotationKeepsTheChosenWordOnTheMatchingBoard() {
    AppScreens app = new AppScreens(Device.TABLET_100);
    app.launch()
        .addChild("Zoe")
        .tap("Zoe")
        .tap(AppScreens.P3_GAME)
        .tap("Jouer")
        .tap("content")
        .tap("heureux")
        .tap("commencer")
        .rotate();

    app.tap("débuter").tap("Retour au catalogue");
    app.speakerBeside("En cours\u00A0: 4/6 · 2/3 éléments");
  }
}
