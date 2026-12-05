package be.hershalpandya.appforkids;

import static be.hershalpandya.appforkids.AppScreens.P1_GAME;
import static be.hershalpandya.appforkids.AppScreens.P3_GAME;
import static be.hershalpandya.appforkids.AppScreens.P3_TILES;
import static org.junit.Assert.assertEquals;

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
        .fullyVisible("Lecture audio automatique")
        .capture("parents-area");
  }

  @Test
  public void catalogueTop() {
    openCatalogue().fullyVisible(P1_GAME).capture("catalogue-top");
  }

  @Test
  public void catalogueEnd() {
    openCatalogue().scrollToEnd().capture("catalogue-end");
  }

  @Test
  public void catalogueFilters() {
    openCatalogue().tap("Filtres").capture("catalogue-filters");
  }

  @Test
  public void yearChoices() {
    openCatalogue().tap("Filtres").tapStartingWith("Année").capture("catalogue-year-choices");
  }

  @Test
  public void subjectChoices() {
    openCatalogue().tap("Filtres").tapStartingWith("Matière").capture("catalogue-subject-choices");
  }

  @Test
  public void topicChoices() {
    openCatalogue().tap("Filtres").tapStartingWith("Sujet").capture("catalogue-topic-choices");
  }

  @Test
  public void catalogueWithYearFilter() {
    openCatalogue()
        .tap("Filtres")
        .tapStartingWith("Année")
        .tap("P1")
        .capture("catalogue-filter-year");
  }

  @Test
  public void everyGradeCanBeFilteredIncludingEmptyOnes() {
    AppScreens catalogue = openCatalogue();
    for (String grade : AppProfile.GRADES) {
      catalogue.tap("Filtres").tapStartingWith("Année").tap(grade);
      boolean hasGames = grade.equals("P1") || grade.equals("P3");
      assertEquals(!hasGames, catalogue.hasText("Aucun jeu pour ce choix."));
    }
  }

  @Test
  public void catalogueWithSubjectFilter() {
    openCatalogue()
        .tap("Filtres")
        .tapStartingWith("Matière")
        .tap("Français")
        .fullyVisible(P3_GAME)
        .capture("catalogue-filter-subject");
  }

  @Test
  public void catalogueWithTopicFilter() {
    openCatalogue()
        .tap("Filtres")
        .tapStartingWith("Sujet")
        .tap("Compter")
        .fullyVisible(P1_GAME)
        .capture("catalogue-filter-topic");
  }

  @Test
  public void catalogueWithNoMatchingGame() {
    AppScreens catalogue =
        openCatalogue()
            .tap("Filtres")
            .tapStartingWith("Année")
            .tap("P1")
            .tap("Filtres")
            .tapStartingWith("Matière")
            .tap("Français");
    catalogue.fullyVisible("Effacer les filtres").capture("catalogue-empty");
    catalogue.tap("Effacer les filtres").fullyVisible(P1_GAME);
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
