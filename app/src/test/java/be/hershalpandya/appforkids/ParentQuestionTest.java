package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotEquals;
import static org.junit.Assert.assertTrue;

import java.util.HashSet;
import java.util.Random;
import java.util.Set;
import org.junit.Test;

public final class ParentQuestionTest {
  /** Petits Pas's parent_question string. */
  private static final String TEMPLATE = "Combien font %1$d\u00A0%2$s %3$d\u202F?";

  @Test
  public void neverAsksTheSameQuestionTwiceInARow() {
    Random random = new Random(1);
    ParentQuestion previous = null;
    for (int i = 0; i < 10_000; i++) {
      ParentQuestion question = ParentQuestion.next(random, previous);
      if (previous != null) assertNotEquals(previous.text(TEMPLATE), question.text(TEMPLATE));
      previous = question;
    }
  }

  @Test
  public void everyAnswerHasAtLeastTwoDigits() {
    Random random = new Random(2);
    for (int i = 0; i < 10_000; i++) {
      assertTrue(ParentQuestion.next(random, null).answer() >= 10);
    }
  }

  @Test
  public void asksBothSumsAndProducts() {
    Random random = new Random(3);
    Set<Boolean> kinds = new HashSet<>();
    for (int i = 0; i < 100; i++) kinds.add(ParentQuestion.next(random, null).product);
    assertEquals(2, kinds.size());
  }

  @Test
  public void sumsUseTwoDigitNumbersAndProductsTheTimesTables() {
    Random random = new Random(4);
    for (int i = 0; i < 10_000; i++) {
      ParentQuestion question = ParentQuestion.next(random, null);
      int low = question.product ? 2 : 10;
      int high = question.product ? 9 : 99;
      assertTrue(question.left >= low && question.left <= high);
      assertTrue(question.right >= low && question.right <= high);
    }
  }

  @Test
  public void writesTheQuestionInFrench() {
    Random random = new Random(5);
    for (int i = 0; i < 100; i++) {
      ParentQuestion question = ParentQuestion.next(random, null);
      String sign = question.product ? "×" : "+";
      assertEquals(
          "Combien font " + question.left + " " + sign + " " + question.right + " ?",
          question.text(TEMPLATE));
    }
  }

  @Test
  public void elidesDeBeforeAVowel() {
    assertEquals("d’Alice", of("Alice"));
    assertEquals("d’Émile", of("Émile"));
    assertEquals("de Bob", of("Bob"));
    assertEquals("of Ann", new LanguageText("of %s", "of %s", "", "Verb").of("Ann"));
  }

  @Test
  public void recognisesTheVerbCueWithAnySpaceBeforeTheColon() {
    LanguageText french = new LanguageText("de %1$s", "d’%1$s", "aeiou", "Verbe");
    assertTrue(french.isVerbCue("Verbe : aller"));
    assertTrue(french.isVerbCue("Verbe\u202F: finir"));
    assertTrue(french.isVerbCue("Verbe: être"));
    assertFalse(french.isVerbCue("Le verbe : aller"));
    assertFalse(french.isVerbCue("Verbes : aller"));
  }

  /** Petits Pas's forms, from app/src/petitsPas/res/values/strings.xml. */
  private static String of(String name) {
    return new LanguageText("de %1$s", "d’%1$s", "aàâäeéèêëiîïoôöuùûüyÿœæ", "Verbe").of(name);
  }
}
