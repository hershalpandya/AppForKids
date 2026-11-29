package be.hershalpandya.appforkids;

import static be.hershalpandya.appforkids.AppScreens.P1_GAME;
import static be.hershalpandya.appforkids.AppScreens.P3_GAME;
import static org.junit.Assert.assertEquals;

import java.util.List;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

/**
 * A 🔊 beside each play-loop text and control that has an approved clip, outside the control, so a
 * non-reader can hear one button at a time (#75).
 */
@RunWith(RobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 35)
public final class ReadAloudSpeakersTest {
  private final AppScreens app = new AppScreens(Device.TABLET_100);

  @Before
  public void open() {
    app.launch();
  }

  @Test
  public void chooserHasOneSpeakerPerApprovedText() {
    assertEquals(
        List.of(
            "Qui va jouer\u202F?",
            "Demande à un parent d’ajouter un enfant.",
            "Ajouter un enfant",
            "Espace parents"),
        app.speakers());
    app.speakerBeside("Ajouter un enfant").speakerBeside("Qui va jouer\u202F?");
  }

  @Test
  public void tappingASpeakerNeverPressesItsButton() {
    app.tapSpeaker("Ajouter un enfant").noDialogOpen().tapSpeaker("Espace parents").noDialogOpen();
  }

  @Test
  public void childNamesAndUnrecordedTextsHaveNoSpeaker() {
    app.addChild("Zoe");
    assertEquals(
        List.of("Qui va jouer\u202F?", "Ajouter un enfant", "Espace parents"), app.speakers());
    app.tap("Zoe");
    assertEquals(
        List.of("Changer d’enfant", "Les jeux", "Filtres", P1_GAME, P3_GAME), app.speakers());
    app.speakerBeside(P1_GAME);
  }

  @Test
  public void instructionsAndRound() {
    app.addChild("Zoe").tap("Zoe").tap(P1_GAME);
    assertEquals(
        List.of(
            P1_GAME, "Compte les étoiles. Touche le bon nombre.", "Jouer", "Retour au catalogue"),
        app.speakers());
    app.speakerBeside("Jouer").tap("Jouer");
    assertEquals(List.of("Retour au catalogue"), app.speakers());
    app.tap("4");
    // The way out is in the left pane on the tablet, the answers in the right one.
    assertEquals(List.of("Retour au catalogue", "Suivant"), app.speakers());
  }

  @Test
  public void matchingSpeakersFollowTheBoard() {
    app.addChild("Zoe").tap("Zoe").tap(P3_GAME).tap("Jouer");
    assertEquals(List.of("Touche un mot à gauche.", "Retour au catalogue"), app.speakers());
    app.tap("content");
    assertEquals(List.of("Retour au catalogue"), app.speakers());
    app.tap("heureux").tap("commencer").tap("débuter").tap("joli").tap("beau");
    assertEquals(List.of("Terminer", "Retour au catalogue"), app.speakers());
    app.tap("Terminer");
    assertEquals(
        List.of("Partie terminée\u202F!", "Rejouer", "Retour au catalogue"), app.speakers());
  }

  @Test
  public void filterScreensShowASpeakerOnlyForRecordedTexts() {
    app.addChild("Zoe").tap("Zoe").tap("Filtres");
    // Only « Filtres » and « Retour au catalogue » have approved clips so far (#71).
    assertEquals(List.of("Filtres", "Retour au catalogue"), app.speakers());
    app.speakerBeside("Filtres");
  }
}
