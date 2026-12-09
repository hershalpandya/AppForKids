package be.hershalpandya.appforkids;

import static org.robolectric.Shadows.shadowOf;

import android.app.AlertDialog;
import android.app.Dialog;
import android.graphics.Rect;
import android.os.Looper;
import android.os.SystemClock;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.ScrollView;
import android.widget.TextView;
import com.github.takahirom.roborazzi.RoborazziKt;
import com.github.takahirom.roborazzi.RoborazziOptions;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.function.Predicate;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.robolectric.Robolectric;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.shadows.ShadowDialog;

/**
 * Drives the real {@link MainActivity} the way a child or parent would, then records each screen.
 *
 * <p>Every screen is reached through taps and typed text, never by changing the app, so the
 * screenshots show what the installed app shows.
 */
final class AppScreens {
  static final String P1_GAME = "Les étoiles à compter";
  static final String P3_GAME = "Les mots de même sens";

  /** The start of each 🔊's accessible name, before what it reads. */
  static final String SPEAKER = "Écouter\u00A0: ";

  /** Every word of the P3 starter, left column first. */
  static final String[] P3_TILES = {"content", "commencer", "joli", "heureux", "débuter", "beau"};

  /** Goldens live beside the tests; the path is relative to the app module. */
  private static final String GOLDENS = "src/test/screenshots/";

  private static final Pattern PARENT_QUESTION =
      Pattern.compile("Combien font (\\d+)\u00A0([+×]) (\\d+)\u202F\\?");

  private final Device device;
  private ActivityController<MainActivity> controller;
  private MainActivity activity;

  AppScreens(Device device) {
    this.device = device;
  }

  /** Sets the screen, text size and system bars, then opens the app. */
  AppScreens launch() {
    RuntimeEnvironment.setQualifiers(device.qualifiers);
    RuntimeEnvironment.setFontScale(device.fontScale);
    SystemBars.simulate(Device.STATUS_BAR_DP, Device.NAVIGATION_BAR_DP);
    // A fixed seed keeps the parent check's question, and so its screenshot, the same each run.
    MainActivity.parentQuestions = new Random(52);
    controller = Robolectric.buildActivity(MainActivity.class).setup();
    activity = controller.get();
    idle();
    return this;
  }

  /** Recreates the activity as a rotation does, carrying its saved state. */
  AppScreens rotate() {
    controller.recreate();
    activity = controller.get();
    idle();
    return this;
  }

  /**
   * Closes and recreates the activity without carrying activity state, retaining app preferences.
   */
  AppScreens relaunch() {
    activity.finish();
    idle();
    controller = Robolectric.buildActivity(MainActivity.class).setup();
    activity = controller.get();
    idle();
    return this;
  }

  /** Taps the on-screen control whose label is exactly {@code label}. */
  AppScreens tap(String label) {
    return tapWhere(label, text -> text.equals(label));
  }

  /** Taps the on-screen control whose label starts with {@code prefix}, such as a filter. */
  AppScreens tapStartingWith(String prefix) {
    return tapWhere(prefix + "…", text -> text.startsWith(prefix));
  }

  private AppScreens tapWhere(String description, Predicate<String> label) {
    View control = findControl(activity.getWindow().getDecorView(), label);
    if (control == null) throw new AssertionError("No control « " + description + " » on screen");
    control.performClick();
    idle();
    return this;
  }

  /** Adds a profile through the parent check and the name dialog. */
  AppScreens addChild(String name) {
    tap("Ajouter un enfant").passParentCheck();
    return type(name).confirmDialog();
  }

  /** Answers the question the open parent check asks, as a parent would. */
  AppScreens passParentCheck() {
    TextView message = dialog().findViewById(android.R.id.message);
    Matcher asked = PARENT_QUESTION.matcher(message.getText());
    if (!asked.matches()) throw new AssertionError("Not a parent check: " + message.getText());
    int left = Integer.parseInt(asked.group(1));
    int right = Integer.parseInt(asked.group(3));
    int answer = asked.group(2).equals("×") ? left * right : left + right;
    return type(String.valueOf(answer)).confirmDialog();
  }

  /** Types into the text field of the open dialog. */
  AppScreens type(String text) {
    View field = find(dialog().getWindow().getDecorView(), view -> view instanceof EditText);
    if (field == null) throw new AssertionError("The open dialog has no text field");
    ((EditText) field).setText(text);
    idle();
    return this;
  }

  AppScreens confirmDialog() {
    dialog().getButton(AlertDialog.BUTTON_POSITIVE).performClick();
    idle();
    return this;
  }

  /**
   * What each 🔊 on screen reads, in screen order, from its accessible name « Écouter : … » (#75).
   */
  List<String> speakers() {
    idle();
    List<String> labels = new ArrayList<>();
    collect(activity.getWindow().getDecorView(), labels);
    return labels;
  }

  boolean hasText(String label) {
    idle();
    return find(
            activity.getWindow().getDecorView(),
            view ->
                view instanceof TextView && label.equals(((TextView) view).getText().toString()))
        != null;
  }

  /** Whether a shown view, such as a picture, has this TalkBack description. */
  boolean hasDescription(String description) {
    idle();
    return find(
            activity.getWindow().getDecorView(),
            view ->
                view.isShown()
                    && view.getContentDescription() != null
                    && description.equals(view.getContentDescription().toString()))
        != null;
  }

  List<String> visibleTexts() {
    idle();
    List<String> labels = new ArrayList<>();
    collectTexts(activity.getWindow().getDecorView(), labels);
    return labels;
  }

  private static void collectTexts(View view, List<String> labels) {
    if (!view.isShown()) return;
    if (view instanceof TextView) labels.add(((TextView) view).getText().toString());
    if (view instanceof ViewGroup) {
      ViewGroup group = (ViewGroup) view;
      for (int i = 0; i < group.getChildCount(); i++) collectTexts(group.getChildAt(i), labels);
    }
  }

  private static void collect(View view, List<String> labels) {
    if (!view.isShown()) return;
    CharSequence name = view.getContentDescription();
    if (view.isClickable() && name != null && name.toString().startsWith(SPEAKER)) {
      labels.add(name.toString().substring(SPEAKER.length()));
    }
    if (view instanceof ViewGroup) {
      ViewGroup group = (ViewGroup) view;
      for (int i = 0; i < group.getChildCount(); i++) collect(group.getChildAt(i), labels);
    }
  }

  /**
   * Fails unless the 🔊 for {@code label} is at least 48 dp square, on the same row as the text or
   * control it reads, after it and clear of it.
   */
  AppScreens speakerBeside(String label) {
    View speaker = speaker(label);
    View read =
        find(
            activity.getWindow().getDecorView(),
            view ->
                view instanceof TextView && ((TextView) view).getText().toString().equals(label));
    if (read == null) throw new AssertionError("No « " + label + " » on screen");
    Rect speakerArea = LayoutChecks.onScreen(speaker);
    Rect readArea = LayoutChecks.onScreen(read);
    int minimum = Math.round(48 * activity.getResources().getDisplayMetrics().density);
    if (speakerArea.width() < minimum || speakerArea.height() < minimum) {
      throw new AssertionError(
          "The 🔊 for « " + label + " » is smaller than 48 dp: " + speakerArea);
    }
    if (Rect.intersects(speakerArea, readArea)
        || speakerArea.left < readArea.right
        || speakerArea.top >= readArea.bottom
        || speakerArea.bottom <= readArea.top) {
      throw new AssertionError(
          "The 🔊 for « "
              + label
              + " » is not after it on its row: "
              + speakerArea
              + " vs "
              + readArea);
    }
    return this;
  }

  /** A real tap, down and up, at the centre of the 🔊 for {@code label}. */
  AppScreens tapSpeaker(String label) {
    Rect area = LayoutChecks.onScreen(speaker(label));
    long now = SystemClock.uptimeMillis();
    for (int action : new int[] {MotionEvent.ACTION_DOWN, MotionEvent.ACTION_UP}) {
      MotionEvent event = MotionEvent.obtain(now, now, action, area.centerX(), area.centerY(), 0);
      activity.dispatchTouchEvent(event);
      event.recycle();
    }
    idle();
    return this;
  }

  AppScreens noDialogOpen() {
    Dialog open = ShadowDialog.getLatestDialog();
    if (open != null && open.isShowing()) throw new AssertionError("A dialog opened");
    return this;
  }

  View speaker(String label) {
    idle();
    View speaker =
        find(
            activity.getWindow().getDecorView(),
            view ->
                view.isClickable()
                    && (SPEAKER + label).equals(String.valueOf(view.getContentDescription())));
    if (speaker == null) throw new AssertionError("No 🔊 for « " + label + " » on screen");
    return speaker;
  }

  /**
   * Fails unless the counting row described {@code description} is whole on screen and every one of
   * its stars lies inside it, so none is cut off by its card or the screen.
   */
  AppScreens starsWhole(String description) {
    idle();
    View described =
        find(
            activity.getWindow().getDecorView(),
            view ->
                view instanceof StarFrame
                    && view.getContentDescription() != null
                    && description.equals(view.getContentDescription().toString()));
    if (described == null) throw new AssertionError("No stars described « " + description + " »");
    StarFrame stars = (StarFrame) described;
    Rect visible = new Rect();
    if (!stars.getGlobalVisibleRect(visible)
        || visible.width() != stars.getWidth()
        || visible.height() != stars.getHeight()) {
      throw new AssertionError("« " + description + " » is cut off on " + device + ": " + visible);
    }
    Rect frame = new Rect(0, 0, stars.getWidth(), stars.getHeight());
    for (Rect star : stars.starBounds()) {
      if (!frame.contains(star)) {
        throw new AssertionError(
            "A star of « " + description + " » is outside its row on " + device + ": " + star);
      }
    }
    return this;
  }

  AppScreens fullyVisible(String label) {
    View control = findControl(activity.getWindow().getDecorView(), label::equals);
    Rect visible = new Rect();
    if (control == null
        || !control.getGlobalVisibleRect(visible)
        || visible.height() != control.getHeight()
        || visible.width() != control.getWidth()) {
      throw new AssertionError("Expected the entire « " + label + " » button on the first screen");
    }
    return this;
  }

  /**
   * On the tablet, fails unless every control labelled in {@code labels} is fully on the first
   * screen, so a child reaches it without scrolling. The phone may scroll.
   */
  AppScreens onFirstScreen(String... labels) {
    if (!device.landscape()) return this;
    idle();
    View root = activity.getWindow().getDecorView();
    ViewGroup content = activity.findViewById(android.R.id.content);
    View scroll = content.getChildAt(0);
    // The scroll view's padding keeps its content clear of the system bars.
    Rect firstScreen = new Rect();
    scroll.getGlobalVisibleRect(firstScreen);
    firstScreen.top += scroll.getPaddingTop();
    firstScreen.bottom -= scroll.getPaddingBottom();
    List<String> missing = new ArrayList<>();
    for (String label : labels) {
      View control = findControl(root, text -> text.equals(label) || text.endsWith(" " + label));
      Rect visible = new Rect();
      if (control == null) {
        missing.add("« " + label + " » is not on screen");
      } else if (!control.getGlobalVisibleRect(visible)
          || visible.height() < control.getHeight()
          || visible.width() < control.getWidth()
          || !firstScreen.contains(visible)) {
        missing.add("« " + label + " » needs scrolling: visible " + visible);
      }
    }
    if (!missing.isEmpty()) {
      throw new AssertionError(
          "Not on the first screen of " + device + ":\n  " + String.join("\n  ", missing));
    }
    return this;
  }

  AppScreens scrollToEnd() {
    ViewGroup content = activity.findViewById(android.R.id.content);
    ScrollView scroll = (ScrollView) content.getChildAt(0);
    scroll.scrollTo(0, scroll.getChildAt(0).getHeight());
    idle();
    return this;
  }

  /**
   * Records or verifies the screenshot of every open window, then fails with the layout faults in
   * words, so a failure says why and not only that the image changed.
   */
  void capture(String state) {
    List<String> problems = layoutProblems();
    AssertionError imageChanged = null;
    try {
      RoborazziKt.captureScreenRoboImage(
          GOLDENS + state + "-" + device.folder + ".png", new RoborazziOptions());
    } catch (AssertionError error) {
      imageChanged = error;
    }
    if (!problems.isEmpty()) {
      AssertionError fault =
          new AssertionError(
              state + " on " + device + " has layout faults:\n  " + String.join("\n  ", problems));
      if (imageChanged != null) fault.addSuppressed(imageChanged);
      throw fault;
    }
    if (imageChanged != null) throw imageChanged;
  }

  /**
   * Fails with the layout faults in words, without an image: for Android versions whose rendering
   * the goldens do not record.
   */
  void checkLayout(String state) {
    List<String> problems = layoutProblems();
    if (!problems.isEmpty()) {
      throw new AssertionError(
          state + " on " + device + " has layout faults:\n  " + String.join("\n  ", problems));
    }
  }

  private List<String> layoutProblems() {
    idle();
    View screen = activity.getWindow().getDecorView();
    List<String> problems = new ArrayList<>(LayoutChecks.problems(screen, screen));
    Dialog open = ShadowDialog.getLatestDialog();
    if (open != null && open.isShowing()) {
      problems.addAll(LayoutChecks.problems(open.getWindow().getDecorView(), screen));
    }
    return problems;
  }

  private AlertDialog dialog() {
    Dialog open = ShadowDialog.getLatestDialog();
    if (!(open instanceof AlertDialog) || !open.isShowing()) {
      throw new AssertionError("No dialog is open");
    }
    return (AlertDialog) open;
  }

  private static View find(View view, Predicate<View> match) {
    if (view.isShown() && match.test(view)) return view;
    if (view instanceof ViewGroup) {
      ViewGroup group = (ViewGroup) view;
      for (int i = 0; i < group.getChildCount(); i++) {
        View found = find(group.getChildAt(i), match);
        if (found != null) return found;
      }
    }
    return null;
  }

  private static View findControl(View root, Predicate<String> label) {
    return find(
        root,
        view ->
            view instanceof TextView
                && view.isClickable()
                && label.test(((TextView) view).getText().toString()));
  }

  private static void idle() {
    shadowOf(Looper.getMainLooper()).idle();
  }
}
