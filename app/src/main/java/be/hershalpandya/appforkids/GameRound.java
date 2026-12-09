package be.hershalpandya.appforkids;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;

final class GameRound implements Round {
  enum Feedback {
    NONE,
    RETRY,
    CORRECT
  }

  /** Shuffles a game's questions when it asks for it; tests replace it for a fixed order. */
  static Random shuffler = new Random();

  private final GameDefinition game;
  private int questionIndex;
  private Feedback feedback;
  private final int[] attempts;

  /** Which of the game's questions comes at each step of this round. */
  private final int[] order;

  /** Which form of each question this round asks: 0 is the question itself, then its variations. */
  private final int[] variants;

  GameRound(GameDefinition game) {
    this(game, 0, Feedback.NONE, new int[game.questions.size()], newOrder(game), newVariants(game));
  }

  private GameRound(
      GameDefinition game,
      int questionIndex,
      Feedback feedback,
      int[] attempts,
      int[] order,
      int[] variants) {
    this.variants = variants;
    this.game = game;
    this.questionIndex = questionIndex;
    this.feedback = feedback;
    this.attempts = attempts;
    this.order = order;
  }

  private static int[] newOrder(GameDefinition game) {
    int[] order = identity(game.questions.size());
    if (!game.shuffled) return order;
    for (int i = order.length - 1; i > 0; i--) {
      int j = shuffler.nextInt(i + 1);
      int swap = order[i];
      order[i] = order[j];
      order[j] = swap;
    }
    return order;
  }

  private static int[] newVariants(GameDefinition game) {
    int[] variants = new int[game.questions.size()];
    for (int i = 0; i < variants.length; i++) {
      int forms = game.questions.get(i).variations.size() + 1;
      variants[i] = forms == 1 ? 0 : shuffler.nextInt(forms);
    }
    return variants;
  }

  private static int[] identity(int size) {
    int[] order = new int[size];
    for (int i = 0; i < size; i++) order[i] = i;
    return order;
  }

  static GameRound restore(GameDefinition game, ExerciseProgress progress) {
    if (progress == null
        || progress.type != GameDefinition.Type.TAP_TO_CHOOSE
        || progress.attempts.size() != game.questions.size()
        || progress.questionIndex < 0
        || progress.questionIndex >= game.questions.size()) return null;
    int[] attempts = new int[progress.attempts.size()];
    for (int i = 0; i < attempts.length; i++) {
      attempts[i] = progress.attempts.get(i);
      if (attempts[i] < 0 || (i < progress.questionIndex && attempts[i] == 0)) return null;
      if (i > progress.questionIndex && attempts[i] != 0) return null;
    }
    Feedback feedback = progress.questionFeedback;
    if ((feedback == Feedback.NONE && attempts[progress.questionIndex] != 0)
        || (feedback != Feedback.NONE && attempts[progress.questionIndex] == 0)) return null;
    int[] order = identity(attempts.length);
    if (!progress.order.isEmpty()) {
      if (progress.order.size() != attempts.length) return null;
      boolean[] seen = new boolean[attempts.length];
      for (int i = 0; i < order.length; i++) {
        int index = progress.order.get(i);
        if (index < 0 || index >= order.length || seen[index]) return null;
        seen[index] = true;
        order[i] = index;
      }
    }
    int[] variants = new int[attempts.length];
    if (!progress.variants.isEmpty()) {
      if (progress.variants.size() != attempts.length) return null;
      for (int i = 0; i < variants.length; i++) {
        variants[i] = progress.variants.get(i);
        if (variants[i] < 0 || variants[i] > game.questions.get(i).variations.size()) return null;
      }
    }
    return new GameRound(game, progress.questionIndex, feedback, attempts, order, variants);
  }

  GameDefinition.Question question() {
    int slot = order[questionIndex];
    return game.questions.get(slot).forms().get(variants[slot]);
  }

  /** The form chosen for each question, saved so a resumed round asks the same ones. */
  List<Integer> variants() {
    List<Integer> values = new ArrayList<>();
    for (int variant : variants) values.add(variant);
    return values;
  }

  /** The play order, saved so a resumed round asks the same questions in the same order. */
  List<Integer> order() {
    List<Integer> values = new ArrayList<>();
    for (int index : order) values.add(index);
    return values;
  }

  int questionIndex() {
    return questionIndex;
  }

  int questionCount() {
    return game.questions.size();
  }

  @Override
  public int itemCount() {
    return questionCount();
  }

  @Override
  public boolean isComplete() {
    return isLastQuestion() && isAnswered();
  }

  @Override
  public ExerciseProgress progress() {
    return ExerciseProgress.questions(
        game.revision, questionIndex, feedback, attemptCounts(), order(), variants());
  }

  Feedback feedback() {
    return feedback;
  }

  List<Integer> attemptCounts() {
    List<Integer> counts = new ArrayList<>();
    for (int attempt : attempts) counts.add(attempt);
    return counts;
  }

  @Override
  public int answeredCount() {
    return questionIndex + (isAnswered() ? 1 : 0);
  }

  @Override
  public int score() {
    int solved = answeredCount();
    int score = 0;
    for (int i = 0; i < solved; i++) score += points(attempts[i]);
    return score;
  }

  /** The points line under « Question n sur m »: this question's value, or what it just won. */
  PointsLine pointsLine() {
    int attemptsSoFar = attempts[questionIndex];
    int maximum = maximum(questionCount());
    return isAnswered()
        ? PointsLine.won(attemptsSoFar, score(), maximum)
        : PointsLine.atStake(attemptsSoFar, score(), maximum);
  }

  /** A game's maximum score: 2 points for each question or pair (ADR 0007). */
  static int maximum(int items) {
    return 2 * items;
  }

  static int points(int attempts) {
    if (attempts <= 0 || attempts >= 3) return 0;
    return attempts == 1 ? 2 : 1;
  }

  void answer(String choice) {
    if (isAnswered()) return;
    attempts[questionIndex]++;
    feedback = question().answer.equals(choice) ? Feedback.CORRECT : Feedback.RETRY;
  }

  String feedbackMessage() {
    switch (feedback) {
      case RETRY:
        return question().retryFeedback;
      case CORRECT:
        return question().correctFeedback;
      default:
        return null;
    }
  }

  boolean isAnswered() {
    return feedback == Feedback.CORRECT;
  }

  boolean isLastQuestion() {
    return questionIndex + 1 == questionCount();
  }

  boolean advanceToNextQuestion() {
    if (!isAnswered()) {
      throw new IllegalStateException("Answer the question before moving on");
    }
    if (isLastQuestion()) {
      return false;
    }
    questionIndex++;
    feedback = Feedback.NONE;
    return true;
  }
}
