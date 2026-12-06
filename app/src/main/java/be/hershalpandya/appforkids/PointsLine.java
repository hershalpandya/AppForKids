package be.hershalpandya.appforkids;

/**
 * What the points line on a question or matching screen tells the child (#125): the points the
 * current question or pair is still worth, or the points it just won, beside the score so far. The
 * points follow ADR 0007's rule in {@link GameRound#points(int)}.
 */
record PointsLine(Kind kind, int points, int score, int maximum) {
  enum Kind {
    /** No question or pair is in play: only the score. */
    SCORE,
    /** The question or chosen pair is worth {@code points} if the next try is right. */
    AT_STAKE,
    /** The question or pair just answered won {@code points}. */
    WON
  }

  static PointsLine scoreOnly(int score, int maximum) {
    return new PointsLine(Kind.SCORE, 0, score, maximum);
  }

  static PointsLine atStake(int attemptsSoFar, int score, int maximum) {
    return new PointsLine(Kind.AT_STAKE, GameRound.points(attemptsSoFar + 1), score, maximum);
  }

  static PointsLine won(int attempts, int score, int maximum) {
    return new PointsLine(Kind.WON, GameRound.points(attempts), score, maximum);
  }
}
