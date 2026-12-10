package be.hershalpandya.appforkids;

/**
 * One play of one game, whatever its mechanic: a {@link GameRound} of questions or a {@link
 * MatchingRound} of pairs. A round knows its score and turns itself into the saved place a child
 * comes back to, so callers never branch on the mechanic to save, resume, count or score it.
 */
interface Round {
  /** A new round of {@code game}, with its question order and forms or its set of pairs drawn. */
  static Round start(GameDefinition game) {
    return game.type == GameDefinition.Type.MATCHING
        ? MatchingRound.start(game)
        : new GameRound(game);
  }

  /**
   * The round {@code saved} describes, or null when there is nothing to resume: no saved place, a
   * place saved for another revision or mechanic of the game, or one that does not fit it.
   */
  static Round resume(GameDefinition game, ExerciseProgress saved) {
    if (saved == null || saved.revision != game.revision || saved.type != game.type) return null;
    return game.type == GameDefinition.Type.MATCHING
        ? MatchingRound.restore(game, saved)
        : GameRound.restore(game, saved);
  }

  /** Points won so far: 2 for each item right on the first try, 1 on the second (ADR 0007). */
  int score();

  /** Questions answered or pairs matched. */
  int answeredCount();

  /** Questions or pairs in the round. */
  int itemCount();

  /** Whether every question is answered or every pair matched. */
  boolean isComplete();

  /** The saved place this round resumes from, without its play time. */
  ExerciseProgress progress();
}
