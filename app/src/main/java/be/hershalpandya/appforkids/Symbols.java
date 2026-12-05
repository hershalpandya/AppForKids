package be.hershalpandya.appforkids;

/**
 * The OpenMoji symbols a game may name, shared by every app. Worksheet presentations name them in
 * game definitions; subject cards show a subject's own symbol.
 */
final class Symbols {
  private Symbols() {}

  /** The drawable for a symbol name, or 0 when no symbol has that name. */
  static int named(String name) {
    return switch (name) {
      case "game" -> R.drawable.symbol_game;
      case "mathematics" -> R.drawable.symbol_mathematics;
      case "language" -> R.drawable.symbol_language;
      case "finish" -> R.drawable.symbol_finish;
      case "replay" -> R.drawable.symbol_replay;
      default -> 0;
    };
  }

  /** A subject's own symbol, or the puzzle piece for a subject without one. */
  static int forSubject(String subject) {
    String kind = kind(subject);
    int symbol = kind.equals("mathematics") || kind.equals("language") ? named(kind) : 0;
    return symbol == 0 ? R.drawable.symbol_game : symbol;
  }

  /**
   * The shared kind of a subject ID: {@code language} is the app's own language, whatever the app.
   * Petits Pas's approved vocabularies (v1 to v4) name it {@code french}; they are frozen, so that
   * ID stays an alias instead of being rewritten.
   */
  static String kind(String subject) {
    return subject.equals("french") ? "language" : subject;
  }
}
