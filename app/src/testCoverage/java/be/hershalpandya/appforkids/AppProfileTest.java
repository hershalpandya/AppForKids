package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35, qualifiers = "en-rUS")
public final class AppProfileTest {
  @Test
  public void activityUsesBelgianFrenchWhenDeviceUsesEnglish() {
    MainActivity activity = Robolectric.setupActivity(MainActivity.class);
    assertEquals(
        "fr-BE", activity.getResources().getConfiguration().getLocales().get(0).toLanguageTag());
    assertEquals("petits-pas", AppProfile.ID);
    assertEquals("be.hershalpandya.appforkids", AppProfile.APPLICATION_ID);
  }
}
