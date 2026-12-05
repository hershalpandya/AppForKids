package be.hershalpandya.appforkids;

import static be.hershalpandya.appforkids.AppScreens.P1_GAME;
import static be.hershalpandya.appforkids.AppScreens.P3_GAME;

import java.util.ArrayList;
import java.util.List;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.ParameterizedRobolectricTestRunner;
import org.robolectric.ParameterizedRobolectricTestRunner.Parameters;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

/**
 * Each look a parent can choose, on the family tablet at 100% and 200% text: the game list, a
 * counting answer, a matching board and the end of a game. The default look is also covered by
 * {@link LayoutScreenshotTest} on every device.
 */
@RunWith(ParameterizedRobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 35)
public final class LookScreenshotTest {

  @Parameters(name = "{0}-{1}")
  public static List<Object[]> looks() {
    List<Object[]> cases = new ArrayList<>();
    for (Look look : Look.values()) {
      for (Device device : new Device[] {Device.TABLET_100, Device.TABLET_200}) {
        cases.add(new Object[] {look, device});
      }
    }
    return cases;
  }

  private final Look look;
  private final AppScreens app;

  public LookScreenshotTest(Look look, Device device) {
    this.look = look;
    app = new AppScreens(device);
  }

  @Before
  public void open() {
    app.launch().addChild("Zoe").tap("Espace parents").passParentCheck();
    // The chosen look reads « ● Pâte à modeler »; a new installation starts with the default.
    if (look != Look.DEFAULT) app.tap(RuntimeEnvironment.getApplication().getString(look.label));
    app.tap("Retour").tap("Zoe");
  }

  @Test
  public void catalogue() {
    app.fullyVisible(P1_GAME).capture("look-" + look.id + "-catalogue");
  }

  @Test
  public void countingAnswer() {
    app.tap(P1_GAME)
        .tap("Jouer")
        .tap("4")
        .onFirstScreen("Suivant")
        .capture("look-" + look.id + "-p1-right-answer");
  }

  @Test
  public void matchingBoard() {
    app.tap(P3_GAME)
        .tap("Jouer")
        .tap("content")
        .tap("heureux")
        .tap("joli")
        .capture("look-" + look.id + "-p3-board");
  }

  @Test
  public void endOfGame() {
    app.tap(P1_GAME)
        .tap("Jouer")
        .tap("4")
        .tap("Suivant")
        .tap("6")
        .tap("Suivant")
        .tap("8")
        .tap("Terminer")
        .onFirstScreen("Rejouer")
        .capture("look-" + look.id + "-complete");
  }
}
