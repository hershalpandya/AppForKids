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
      case "french" -> R.drawable.symbol_french;
      case "finish" -> R.drawable.symbol_finish;
      case "replay" -> R.drawable.symbol_replay;
      default -> 0;
    };
  }

  /** A subject's own symbol, or the puzzle piece for a subject without one. */
  static int forSubject(String subject) {
    int symbol = subject.equals("mathematics") || subject.equals("french") ? named(subject) : 0;
    return symbol == 0 ? R.drawable.symbol_game : symbol;
  }
}
