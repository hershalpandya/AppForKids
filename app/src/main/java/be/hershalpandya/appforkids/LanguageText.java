package be.hershalpandya.appforkids;

import android.content.res.Resources;
import java.util.Locale;
import java.util.regex.Pattern;

/**
 * The app language's rules for text built at run time, read from the app's own strings: how to say
 * « of » before a child's name, and how a worksheet row names a verb to conjugate.
 */
final class LanguageText {
  private final String of;
  private final String ofElided;
  private final String elisionLetters;
  private final Pattern verbCue;

  LanguageText(Resources texts) {
    this(
        texts.getString(R.string.of_name),
        texts.getString(R.string.of_name_elided),
        texts.getString(R.string.elision_letters),
        texts.getString(R.string.verb_cue));
  }

  LanguageText(String of, String ofElided, String elisionLetters, String verbCue) {
    this.of = of;
    this.ofElided = ofElided;
    this.elisionLetters = elisionLetters;
    this.verbCue = Pattern.compile("^" + Pattern.quote(verbCue) + "[   ]*:");
  }

  /** The child's name after « of »: « de Bob » but « d’Alice » in French. */
  String of(String name) {
    boolean elide =
        !name.isEmpty() && elisionLetters.indexOf(Character.toLowerCase(name.charAt(0))) >= 0;
    return String.format(Locale.ROOT, elide ? ofElided : of, name);
  }

  /** Whether a worksheet row names the verb to conjugate, such as « Verbe : aller ». */
  boolean isVerbCue(String row) {
    return verbCue.matcher(row).find();
  }
}
