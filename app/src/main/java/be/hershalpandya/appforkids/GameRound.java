package be.hershalpandya.appforkids;

import java.util.ArrayList;
import java.util.List;

final class GameRound {
  enum Feedback {
    NONE,
    RETRY,
    CORRECT
  }

  private final GameDefinition game;
  private int questionIndex;
  private Feedback feedback;
  private final int[] attempts;

  GameRound(GameDefinition game) {
    this(game, 0, Feedback.NONE, new int[game.questions.size()]);
  }

  private GameRound(GameDefinition game, int questionIndex, Feedback feedback, int[] attempts) {
    this.game = game;
    this.questionIndex = questionIndex;
    this.feedback = feedback;
    this.attempts = attempts;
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
    return new GameRound(game, progress.questionIndex, feedback, attempts);
  }

  GameDefinition.Question question() {
    return game.questions.get(questionIndex);
  }

  int questionIndex() {
    return questionIndex;
  }

  int questionCount() {
    return game.questions.size();
  }

  Feedback feedback() {
    return feedback;
  }

  List<Integer> attemptCounts() {
    List<Integer> counts = new ArrayList<>();
    for (int attempt : attempts) counts.add(attempt);
    return counts;
  }

  int answeredCount() {
    return questionIndex + (isAnswered() ? 1 : 0);
  }

  int score() {
    int solved = answeredCount();
    int score = 0;
    for (int i = 0; i < solved; i++) score += points(attempts[i]);
    return score;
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
