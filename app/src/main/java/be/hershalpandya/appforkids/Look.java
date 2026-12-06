package be.hershalpandya.appforkids;

/**
 * One of the app's looks: its colours and corner shape. All looks share the Pâte à modeler pictures
 * in {@code assets/art/argile}. Every look keeps the design rules ({@code
 * docs/proposed-visual-direction.md}): text at 4.5:1 or more, large button text and control edges
 * at 3:1 or more, checked by {@code LookTest}. The pictures are drawn with {@code
 * scripts/game_art.py}.
 */
enum Look {
  BONBON(
      R.string.look_bonbon,
      "bonbon",
      new Palette(
          0xffddf3ff,
          0xffffffff,
          0xffffffff,
          0xff1d2550,
          0xff1d2550,
          0xffe8501f,
          0xffffffff,
          0xffa8360f,
          0xff7e8db8,
          0xfffff7dd,
          0xff23913a,
          0xff16642a,
          0xffe2f8e5,
          0xff145a21,
          0xff7444e6,
          0xffc94f00,
          0xff0b7a90,
          0xff1d2550),
      22,
      6),
  PAPIER(
      R.string.look_papier,
      "papier",
      new Palette(
          0xfffff1d6,
          0xfffffcf5,
          0xfffffcf5,
          0xff3a2a22,
          0xff3a2a22,
          // Mustard paper with brown ink, so each look has its own buttons.
          0xfff2b134,
          0xff3a2a22,
          0xffa8731a,
          0xff3a2a22,
          0xfffbebd0,
          0xff2e8b60,
          0xff1f6544,
          0xffe4f3e8,
          0xff174a32,
          0xff6a3fa0,
          0xff2e7d9e,
          0xff25744f,
          0xff3a2a22),
      14,
      5),
  COSMOS(
      R.string.look_cosmos,
      "cosmos",
      new Palette(
          0xff191c4a,
          0xffffffff,
          0xfff4f2ff,
          0xff1b1e4b,
          0xffffffff,
          0xffffd23f,
          0xff1b1e4b,
          0xffb98a00,
          0xff6c70c4,
          0xfffff5d6,
          0xff178f5a,
          0xff0e6440,
          0xffdff7eb,
          0xff0e5a37,
          0xff0b7a90,
          0xff6a3fe0,
          0xffc8236a,
          0xffffd23f),
      30,
      6),
  ARGILE(
      R.string.look_argile,
      "argile",
      new Palette(
          0xffffe9d9,
          0xfffff9f3,
          0xfffffdf9,
          0xff46323f,
          0xff46323f,
          // Mint like the snail, not the red-orange of the other looks (parent, 29 November).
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
          0xffb8432a),
      30,
      5);

  /** The look a new installation starts with: the family chose Pâte à modeler. */
  static final Look DEFAULT = ARGILE;

  /**
   * A retry hint's card in every look: warm yellow, never red (red reads as « bad » to children).
   */
  static final int ATTENTION = 0xfffff4d6;

  static final int ATTENTION_EDGE = 0xffa35a00;

  /** Its name in the parents' area, from the app's strings. */
  final int label;

  /** Stable key saved in local preferences. */
  final String id;

  final Palette colors;

  /** Corner radius of buttons and tiles, in dp; cards and panels add a little. */
  final int radius;

  /** How far a button stands up from the page, in dp: the darker edge under its face. */
  final int depth;

  Look(int label, String id, Palette colors, int radius, int depth) {
    this.label = label;
    this.id = id;
    this.colors = colors;
    this.radius = radius;
    this.depth = depth;
  }

  /** The look saved under {@code id}, or the default for an unknown or missing one. */
  static Look named(String id) {
    for (Look look : values()) {
      if (look.id.equals(id)) return look;
    }
    return DEFAULT;
  }

  String backdrop() {
    return "art/argile/backdrop.webp";
  }

  String mascot(boolean cheering) {
    return "art/argile" + (cheering ? "/mascot-cheer.webp" : "/mascot.webp");
  }

  String star() {
    return "art/argile/star.webp";
  }

  /** A game's card picture, shared by every look. */
  static String gamePicture(String gameId) {
    return "art/games/" + gameId + ".webp";
  }

  /**
   * The colours of a look. {@code onPage} is for words drawn straight on the backdrop; everything
   * else sits on {@code surface} or {@code task}.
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
