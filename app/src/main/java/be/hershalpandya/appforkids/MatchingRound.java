package be.hershalpandya.appforkids;

import java.util.ArrayList;
import java.util.List;

final class MatchingRound {
  static final int NO_SELECTION = -1;

  private final List<GameDefinition.Pair> pairs;
  private final ArrayList<Integer> matched;
  private final int[] attempts;
  private int selected;
  private String feedback;

  /** Which set of pairs this round plays: 0 is the game's pairs, then its pair variations. */
  private final int variant;

  MatchingRound(List<GameDefinition.Pair> pairs) {
    this(pairs, 0);
  }

  MatchingRound(List<GameDefinition.Pair> pairs, int variant) {
    this(pairs, new ArrayList<>(), new int[pairs.size()], NO_SELECTION, null, variant);
  }

  /** Starts a round on one set of the game's pairs, chosen at random. */
  static MatchingRound start(GameDefinition game) {
    int forms = game.pairForms.size();
    int variant = forms == 1 ? 0 : GameRound.shuffler.nextInt(forms);
    return new MatchingRound(game.pairForms.get(variant), variant);
  }

  List<GameDefinition.Pair> pairs() {
    return pairs;
  }

  int variant() {
    return variant;
  }

  private MatchingRound(
      List<GameDefinition.Pair> pairs,
      ArrayList<Integer> matched,
      int[] attempts,
      int selected,
      String feedback,
      int variant) {
    this.variant = variant;
    this.pairs = pairs;
    this.matched = matched;
    this.attempts = attempts;
    this.selected = selected;
    this.feedback = feedback;
  }

  static MatchingRound restore(
      List<GameDefinition.Pair> pairs,
      ArrayList<Integer> matched,
      ArrayList<Integer> savedAttempts,
      int selected,
      String feedback,
      int variant) {
    if (matched == null
        || savedAttempts == null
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
    return new MatchingRound(pairs, restored, attempts, selected, feedback, variant);
  }

  static MatchingRound restore(List<GameDefinition.Pair> pairs, ExerciseProgress progress) {
    if (progress == null
        || progress.type != GameDefinition.Type.MATCHING
        || progress.attempts.size() != pairs.size()) return null;
    return restore(
        pairs,
        new ArrayList<>(progress.matchedPairs),
        new ArrayList<>(progress.attempts),
        progress.selectedPair,
        progress.matchingFeedback,
        progress.variants.isEmpty() ? 0 : progress.variants.get(0));
  }

  ArrayList<Integer> attemptCounts() {
    ArrayList<Integer> counts = new ArrayList<>();
    for (int attempt : attempts) counts.add(attempt);
    return counts;
  }

  int score() {
    int score = 0;
    for (int index : matched) score += GameRound.points(attempts[index]);
    return score;
  }

  /**
   * The points line on the board: the chosen word's pair and its value, the pair just matched and
   * what it won, or only the score while no word is chosen.
   */
  PointsLine pointsLine() {
    int maximum = 2 * pairs.size();
    if (selected != NO_SELECTION) return PointsLine.atStake(attempts[selected], score(), maximum);
    if (feedback != null && !matched.isEmpty())
      return PointsLine.won(attempts[matched.get(matched.size() - 1)], score(), maximum);
    return new PointsLine(PointsLine.Kind.SCORE, 0, score(), maximum);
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

  boolean isMatched(int pair) {
    return matched.contains(pair);
  }

  boolean isComplete() {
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
