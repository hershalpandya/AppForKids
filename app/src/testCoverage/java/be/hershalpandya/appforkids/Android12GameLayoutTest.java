package be.hershalpandya.appforkids;

import java.util.List;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.ParameterizedRobolectricTestRunner;
import org.robolectric.ParameterizedRobolectricTestRunner.Parameters;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

/**
 * The game screens on Android 12, the family tablet's version, at the tablet size and text sizes.
 *
 * <p>Android 14 and later scale large text less than the font scale (a 34sp heading grows about 1.3
 * times at 200%), so the SDK 35 goldens understate the tablet, where text grows the full 2 times.
 * These checks have no goldens: they fail on layout faults and on a game control that needs
 * scrolling to reach.
 */
@RunWith(ParameterizedRobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 31)
public final class Android12GameLayoutTest {
  private static final String P1_GAME = "Les étoiles à compter";
  private static final String P3_GAME = "Les mots de même sens";
  private static final String[] P3_TILES = {
    "content", "commencer", "joli", "heureux", "débuter", "beau"
  };

  @Parameters(name = "{0}")
  public static List<Object[]> devices() {
    return List.of(
        new Object[] {Device.TABLET_100},
        new Object[] {Device.TABLET_130},
        new Object[] {Device.TABLET_200});
  }

  private final AppScreens app;

  public Android12GameLayoutTest(Device device) {
    app = new AppScreens(device);
  }

  @Before
  public void open() {
    app.launch().addChild("Zoe").tap("Zoe");
  }

  @Test
  public void p1Game() {
    app.tap(P1_GAME).onFirstScreen("Jouer").checkLayout("p1-instructions");
    app.tap("Jouer").onFirstScreen("3", "4", "5").checkLayout("p1-round");
    app.tap("4").onFirstScreen("Suivant").checkLayout("p1-right-answer");
    app.tap("Suivant").tap("5").onFirstScreen("5", "7", "6").checkLayout("p1-wrong-answer");
    app.tap("6").tap("Suivant").tap("8").onFirstScreen("Terminer").checkLayout("p1-last");
    app.tap("Terminer").onFirstScreen("Rejouer").checkLayout("results");
  }

  @Test
  public void p3Game() {
    app.tap(P3_GAME).onFirstScreen("Jouer").checkLayout("p3-instructions");
    app.tap("Jouer").onFirstScreen(P3_TILES).checkLayout("p3-round");
    app.tap("content").onFirstScreen(P3_TILES).checkLayout("p3-selected-tile");
    app.tap("débuter").onFirstScreen(P3_TILES).checkLayout("p3-wrong-match");
    app.tap("heureux").tap("commencer").tap("débuter").tap("joli").tap("beau");
    app.onFirstScreen("Terminer").checkLayout("p3-all-matched");
    app.tap("Terminer").onFirstScreen("Rejouer").checkLayout("results");
  }
}
