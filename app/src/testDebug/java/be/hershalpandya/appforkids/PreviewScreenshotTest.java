package be.hershalpandya.appforkids;

import java.util.Arrays;
import java.util.List;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.ParameterizedRobolectricTestRunner;
import org.robolectric.ParameterizedRobolectricTestRunner.Parameters;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

/** The worksheet preview's first screen, which only the debug build (PREVIEW on) shows. */
@RunWith(ParameterizedRobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 35)
public final class PreviewScreenshotTest {
  @Parameters(name = "{0}")
  public static List<Object[]> devices() {
    return Arrays.stream(Device.values()).map(device -> new Object[] {device}).toList();
  }

  private final Device device;

  public PreviewScreenshotTest(Device device) {
    this.device = device;
  }

  @Test
  public void previewEntryPoint() {
    new AppScreens(device).launch().capture("preview");
  }
}
