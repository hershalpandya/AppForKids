package be.hershalpandya.appforkids;

import java.util.Arrays;
import java.util.List;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.ParameterizedRobolectricTestRunner;
import org.robolectric.ParameterizedRobolectricTestRunner.Parameters;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

/**
 * Every child and parent screen of the release app, at the family tablet's size with 100%, 130% and
 * 200% text, and on a phone. Profiles use synthetic names.
 */
@RunWith(ParameterizedRobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 35)
public final class LayoutScreenshotTest {
  private static final String P1_GAME = "Les étoiles à compter";
  private static final String P3_GAME = "Les mots de même sens";
  private static final String[] P3_TILES = {
    "content", "commencer", "joli", "heureux", "débuter", "beau"
  };

  @Parameters(name = "{0}")
  public static List<Object[]> devices() {
    return Arrays.stream(Device.values()).map(device -> new Object[] {device}).toList();
  }

  private final AppScreens app;

  public LayoutScreenshotTest(Device device) {
    app = new AppScreens(device);
  }

  @Before
  public void open() {
    app.launch();
  }

  @Test
  public void chooserWithOneProfile() {
    app.addChild("Zoe").capture("chooser-one-profile");
  }

  @Test
  public void chooserWithSeveralProfiles() {
    app.addChild("Zoe").addChild("Noah").addChild("Lina").capture("chooser-several-profiles");
  }

  @Test
  public void parentCheck() {
    app.tap("Ajouter un enfant").capture("parent-check");
  }

  @Test
  public void nameEntry() {
    app.tap("Ajouter un enfant").passParentCheck().capture("name-entry");
  }

  @Test
  public void parentsArea() {
    app.addChild("Zoe")
        .addChild("Noah")
        .tap("Espace parents")
        .passParentCheck()
        .capture("parents-area");
  }

  @Test
  public void catalogueTop() {
    openCatalogue().capture("catalogue-top");
  }

  @Test
  public void catalogueEnd() {
    openCatalogue().scrollToEnd().capture("catalogue-end");
  }

  @Test
  public void catalogueWithYearFilter() {
    openCatalogue().tapStartingWith("Année").choose("P1").capture("catalogue-filter-year");
  }

  @Test
  public void catalogueWithNoMatchingGame() {
    openCatalogue()
        .tapStartingWith("Année")
        .choose("P1")
        .tapStartingWith("Matière")
        .choose("Français")
        .capture("catalogue-empty");
  }

  @Test
  public void instructions() {
    openCatalogue().tap(P1_GAME).onFirstScreen("Jouer").capture("p1-instructions");
  }

  @Test
  public void p1Round() {
    openCatalogue().tap(P1_GAME).tap("Jouer").onFirstScreen("3", "4", "5").capture("p1-round");
  }

  @Test
  public void p1RightAnswer() {
    openCatalogue()
        .tap(P1_GAME)
        .tap("Jouer")
        .tap("4")
        .onFirstScreen("Suivant")
        .capture("p1-right-answer");
  }

  @Test
  public void p1TwoRowsWrongAnswer() {
    openCatalogue()
        .tap(P1_GAME)
        .tap("Jouer")
        .tap("4")
        .tap("Suivant")
        .tap("5")
        .onFirstScreen("5", "7", "6")
        .capture("p1-wrong-answer");
  }

  @Test
  public void p3Round() {
    openCatalogue().tap(P3_GAME).tap("Jouer").onFirstScreen(P3_TILES).capture("p3-round");
  }

  @Test
  public void p3SelectedTile() {
    openCatalogue()
        .tap(P3_GAME)
        .tap("Jouer")
        .tap("content")
        .onFirstScreen(P3_TILES)
        .capture("p3-selected-tile");
  }

  @Test
  public void results() {
    openCatalogue()
        .tap(P3_GAME)
        .tap("Jouer")
        .tap("content")
        .tap("heureux")
        .tap("commencer")
        .tap("débuter")
        .tap("joli")
        .tap("beau")
        .onFirstScreen("Terminer")
        .tap("Terminer")
        .onFirstScreen("Rejouer")
        .capture("results");
  }

  private AppScreens openCatalogue() {
    return app.addChild("Zoe").tap("Zoe");
  }
}
