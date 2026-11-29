package be.hershalpandya.appforkids;

/** A screen size and text size that every layout screenshot is recorded at. */
enum Device {
  // The family Galaxy Tab A7 in landscape: 2000×1200 px at 240 dpi. Qualifiers take whole dp, so
  // Robolectric renders 1999×1200 px.
  TABLET_100("tablet-100", "fr-w1333dp-h800dp-land-hdpi", 1.0f),
  TABLET_130("tablet-130", "fr-w1333dp-h800dp-land-hdpi", 1.3f),
  TABLET_200("tablet-200", "fr-w1333dp-h800dp-land-hdpi", 2.0f),
  // A common phone in portrait, because the app installs on any API 23+ device.
  PHONE_100("phone-100", "fr-w360dp-h800dp-port-xxhdpi", 1.0f);

  /** Measured on the family tablet: a 24 dp status bar and a 48 dp three-button navigation bar. */
  static final int STATUS_BAR_DP = 24;

  static final int NAVIGATION_BAR_DP = 48;

  final String folder;
  final String qualifiers;
  final float fontScale;

  Device(String folder, String qualifiers, float fontScale) {
    this.folder = folder;
    this.qualifiers = qualifiers;
    this.fontScale = fontScale;
  }

  boolean landscape() {
    return qualifiers.contains("-land-");
  }

  @Override
  public String toString() {
    return folder;
  }
}
