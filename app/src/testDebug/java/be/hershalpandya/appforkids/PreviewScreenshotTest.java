package be.hershalpandya.appforkids;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.ParameterizedRobolectricTestRunner;
import org.robolectric.ParameterizedRobolectricTestRunner.Parameters;
import org.robolectric.RuntimeEnvironment;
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

  @Test
  public void unclassifiedDraft() throws IOException {
    captureDraft("les-jetons-a-reunir.json", "preview-unclassified");
  }

  @Test
  public void multiTopicReplacement() throws IOException {
    captureDraft("les-mots-classifies.json", "preview-multi-topic");
  }

  private void captureDraft(String fixture, String state) throws IOException {
    Path draft =
        RuntimeEnvironment.getApplication().getFilesDir().toPath().resolve("worksheet-draft.json");
    Files.copy(Path.of("..", "tests", "fixtures", fixture), draft);
    try {
      new AppScreens(device).launch().scrollToEnd().capture(state);
    } finally {
      Files.delete(draft);
    }
  }
}
