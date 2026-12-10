package be.hershalpandya.appforkids;

/**
 * The app's one look, Pâte à modeler (ADR 0009): its colours, corner shape and the clay pictures in
 * {@code assets/art/argile}. It keeps the design rules ({@code docs/proposed-visual-direction.md}):
 * text at 4.5:1 or more, large button text and control edges at 3:1 or more, checked by {@code
 * LookTest}. The pictures are drawn with {@code scripts/game_art.py}.
 */
final class Look {
  /** A retry hint's card: warm yellow, never red (red reads as « bad » to children). */
  static final int ATTENTION = 0xfffff4d6;

  static final int ATTENTION_EDGE = 0xffa35a00;

  /** The look's colours. */
  static final Palette COLORS =
      new Palette(
          0xffffe9d9,
          0xfffff9f3,
          0xfffffdf9,
          0xff46323f,
          0xff46323f,
          // Mint like the snail, not red-orange (parent, 29 November).
          0xff2f7f74,
          0xffffffff,
          0xff1d5750,
          0xff8a7680,
          0xfffff3df,
          0xff2e8a56,
          0xff1e6640,
          0xffe3f5ea,
          0xff185234,
          0xffa8436a,
          0xffc2410c,
          0xff6a57a8,
          0xffb8432a);

  /** Corner radius of buttons and tiles, in dp; cards and panels add a little. */
  static final int RADIUS = 30;

  /** How far a button stands up from the page, in dp: the darker edge under its face. */
  static final int DEPTH = 5;

  private Look() {}

  static String backdrop() {
    return "art/argile/backdrop.webp";
  }

  static String mascot(boolean cheering) {
    return "art/argile" + (cheering ? "/mascot-cheer.webp" : "/mascot.webp");
  }

  static String star() {
    return "art/argile/star.webp";
  }

  /** A game's card picture. */
  static String gamePicture(String gameId) {
    return "art/games/" + gameId + ".webp";
  }

  /**
   * The look's colours. {@code onPage} is for words drawn straight on the backdrop; everything else
   * sits on {@code surface} or {@code task}.
   */
  record Palette(
      int page,
      int surface,
      int task,
      int ink,
      int onPage,
      int primary,
      int onPrimary,
      int primaryDepth,
      int edge,
      int waiting,
      int good,
      int goodDepth,
      int goodSoft,
      int goodInk,
      int selection,
      int mathematics,
      int language,
      int brand) {

    /** A subject's colour, behind white words and its game pictures. */
    int subject(String subject) {
      switch (Symbols.kind(subject)) {
        case "mathematics":
          return mathematics;
        case "language":
          return language;
        default:
          return selection;
      }
    }
  }

  /** WCAG contrast ratio between two opaque colours. */
  static double contrast(int first, int second) {
    double a = luminance(first);
    double b = luminance(second);
    return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
  }

  private static double luminance(int color) {
    return 0.2126 * channel(color >> 16) + 0.7152 * channel(color >> 8) + 0.0722 * channel(color);
  }

  private static double channel(int value) {
    double c = (value & 0xff) / 255.0;
    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  }
}
