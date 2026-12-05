package be.hershalpandya.appforkids;

import java.util.Locale;
import java.util.Random;

/**
 * An adult-level sum or times-table product for the parent check.
 *
 * <p>It keeps young children from routinely opening the parents' area. It is not security.
 */
final class ParentQuestion {
  final int left;
  final int right;
  final boolean product;

  private ParentQuestion(int left, int right, boolean product) {
    this.left = left;
    this.right = right;
    this.product = product;
  }

  /**
   * Picks a two-digit sum such as 38 + 47 or a product such as 7 × 8, different from {@code
   * previous} (which may be null), whose answer has at least two digits.
   */
  static ParentQuestion next(Random random, ParentQuestion previous) {
    while (true) {
      ParentQuestion question =
          random.nextBoolean()
              ? new ParentQuestion(10 + random.nextInt(90), 10 + random.nextInt(90), false)
              : new ParentQuestion(2 + random.nextInt(8), 2 + random.nextInt(8), true);
      if (question.answer() >= 10 && !question.sameAs(previous)) return question;
    }
  }

  int answer() {
    return product ? left * right : left + right;
  }

  /**
   * The question as the dialog asks it, from the app's {@code parent_question} template: for
   * example « Combien font 7 × 8 ? ». The template takes the left number, × or +, and the right.
   */
  String text(String template) {
    return String.format(Locale.ROOT, template, left, product ? "×" : "+", right);
  }

  private boolean sameAs(ParentQuestion other) {
    return other != null && left == other.left && right == other.right && product == other.product;
  }
}
