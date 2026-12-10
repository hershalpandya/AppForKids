package be.hershalpandya.appforkids;

import java.util.ArrayList;
import java.util.List;

final class MatchingRound implements Round {
  static final int NO_SELECTION = -1;

  private final List<GameDefinition.Pair> pairs;

  /** The game revision these pairs come from, saved with the round's place. */
  private final int revision;

  private final ArrayList<Integer> matched;
  private final int[] attempts;
  private int selected;
  private String feedback;

  /** Which set of pairs this round plays: 0 is the game's pairs, then its pair variations. */
  private final int variant;

  /** Starts a round on one set of the game's pairs, chosen at random. */
  static MatchingRound start(GameDefinition game) {
    int forms = game.pairForms.size();
    int variant = forms == 1 ? 0 : GameRound.shuffler.nextInt(forms);
    List<GameDefinition.Pair> pairs = game.pairForms.get(variant);
    return new MatchingRound(
        game.revision,
        pairs,
        new ArrayList<>(),
        new int[pairs.size()],
        NO_SELECTION,
        null,
        variant);
  }

  List<GameDefinition.Pair> pairs() {
    return pairs;
  }

  int variant() {
    return variant;
  }

  private MatchingRound(
      int revision,
      List<GameDefinition.Pair> pairs,
      ArrayList<Integer> matched,
      int[] attempts,
      int selected,
      String feedback,
      int variant) {
    this.revision = revision;
    this.variant = variant;
    this.pairs = pairs;
    this.matched = matched;
    this.attempts = attempts;
    this.selected = selected;
    this.feedback = feedback;
  }

  /** The round {@code progress} saved for {@code game}, or null when it does not fit the game. */
  static MatchingRound restore(GameDefinition game, ExerciseProgress progress) {
    if (progress == null || progress.type != GameDefinition.Type.MATCHING) return null;
    int variant = progress.variants.isEmpty() ? 0 : progress.variants.get(0);
    return restore(
        progress.revision,
        game.pairsFor(variant),
        progress.matchedPairs,
        progress.attempts,
        progress.selectedPair,
        progress.matchingFeedback,
        variant);
  }

  private static MatchingRound restore(
      int revision,
      List<GameDefinition.Pair> pairs,
      List<Integer> matched,
      List<Integer> savedAttempts,
      int selected,
      String feedback,
      int variant) {
    if (pairs.isEmpty()
        || savedAttempts.size() != pairs.size()
        || selected < NO_SELECTION
        || selected >= pairs.size()) {
      return null;
    }
    ArrayList<Integer> restored = new ArrayList<>();
    int[] attempts = new int[pairs.size()];
    for (int i = 0; i < attempts.length; i++) {
      attempts[i] = savedAttempts.get(i);
      if (attempts[i] < 0) return null;
    }
    for (Integer index : matched) {
      if (index == null
          || index < 0
          || index >= pairs.size()
          || index == selected
          || restored.contains(index)) {
        return null;
      }
      restored.add(index);
    }
    for (int index : restored) if (attempts[index] == 0) return null;
    if (selected != NO_SELECTION && restored.contains(selected)) {
      return null;
    }
    if (feedback != null) {
      String expected =
          selected != NO_SELECTION
              ? pairs.get(selected).retryFeedback
              : restored.isEmpty()
                  ? null
                  : pairs.get(restored.get(restored.size() - 1)).correctFeedback;
      if (!feedback.equals(expected)) return null;
      if (selected != NO_SELECTION && attempts[selected] == 0) return null;
    }
    return new MatchingRound(revision, pairs, restored, attempts, selected, feedback, variant);
  }

  @Override
  public ExerciseProgress progress() {
    return ExerciseProgress.matching(
        revision, matchedPairs(), attemptCounts(), selected, feedback, variant);
  }

  ArrayList<Integer> attemptCounts() {
    ArrayList<Integer> counts = new ArrayList<>();
    for (int attempt : attempts) counts.add(attempt);
    return counts;
  }

  @Override
  public int score() {
    int score = 0;
    for (int index : matched) score += GameRound.points(attempts[index]);
    return score;
  }

  /**
   * The points line on the board: the chosen word's pair and its value, the pair just matched and
   * what it won, or only the score while no word is chosen.
   */
  PointsLine pointsLine() {
    int maximum = GameRound.maximum(pairs.size());
    if (selected != NO_SELECTION) return PointsLine.atStake(attempts[selected], score(), maximum);
    if (feedback != null && !matched.isEmpty())
      return PointsLine.won(attempts[matched.get(matched.size() - 1)], score(), maximum);
    return PointsLine.scoreOnly(score(), maximum);
  }

  int selected() {
    return selected;
  }

  ArrayList<Integer> matchedPairs() {
    return new ArrayList<>(matched);
  }

  int matchedCount() {
    return matched.size();
  }

  @Override
  public int answeredCount() {
    return matchedCount();
  }

  @Override
  public int itemCount() {
    return pairs.size();
  }

  boolean isMatched(int pair) {
    return matched.contains(pair);
  }

  @Override
  public boolean isComplete() {
    return matched.size() == pairs.size();
  }

  String feedbackMessage() {
    return feedback;
  }

  GamePresentation feedbackPresentation() {
    if (feedback == null) return GamePresentation.NONE;
    if (selected != NO_SELECTION) return pairs.get(selected).presentation("retryFeedback");
    if (matched.isEmpty()) return GamePresentation.NONE;
    return pairs.get(matched.get(matched.size() - 1)).presentation("correctFeedback");
  }

  void select(int pair) {
    if (!isMatched(pair)) {
      selected = pair;
      feedback = null;
    }
  }

  boolean match(int pair) {
    if (selected == NO_SELECTION || isMatched(pair)) {
      return false;
    }

    GameDefinition.Pair expected = pairs.get(selected);
    attempts[selected]++;
    if (selected == pair) {
      matched.add(pair);
      selected = NO_SELECTION;
      feedback = expected.correctFeedback;
    } else {
      feedback = expected.retryFeedback;
    }
    return true;
  }
}
