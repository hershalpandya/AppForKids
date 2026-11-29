package be.hershalpandya.appforkids;

import static org.robolectric.Shadows.shadowOf;

import android.app.AlertDialog;
import android.app.Dialog;
import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.ListAdapter;
import android.widget.ScrollView;
import android.widget.TextView;
import com.github.takahirom.roborazzi.RoborazziKt;
import com.github.takahirom.roborazzi.RoborazziOptions;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;
import org.robolectric.Robolectric;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.shadows.ShadowDialog;

/**
 * Drives the real {@link MainActivity} the way a child or parent would, then records each screen.
 *
 * <p>Every screen is reached through taps and typed text, never by changing the app, so the
 * screenshots show what the installed app shows.
 */
final class AppScreens {
  /** Goldens live beside the tests; the path is relative to the app module. */
  private static final String GOLDENS = "src/test/screenshots/";

  private final Device device;
  private MainActivity activity;

  AppScreens(Device device) {
    this.device = device;
  }

  /** Sets the screen, text size and system bars, then opens the app. */
  AppScreens launch() {
    RuntimeEnvironment.setQualifiers(device.qualifiers);
    RuntimeEnvironment.setFontScale(device.fontScale);
    SystemBars.simulate(Device.STATUS_BAR_DP, Device.NAVIGATION_BAR_DP);
    activity = Robolectric.buildActivity(MainActivity.class).setup().get();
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

  AppScreens passParentCheck() {
    return type("12").confirmDialog();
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

  /** Picks {@code item} in the list dialog a filter button opened. */
  AppScreens choose(String item) {
    AlertDialog dialog = dialog();
    ListAdapter items = dialog.getListView().getAdapter();
    for (int i = 0; i < items.getCount(); i++) {
      if (item.equals(String.valueOf(items.getItem(i)))) {
        shadowOf(dialog).clickOnItem(i);
        idle();
        return this;
      }
    }
    throw new AssertionError("No « " + item + " » in the open list");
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
    idle();
    View screen = activity.getWindow().getDecorView();
    List<String> problems = new ArrayList<>(LayoutChecks.problems(screen, screen));
    Dialog open = ShadowDialog.getLatestDialog();
    if (open != null && open.isShowing()) {
      problems.addAll(LayoutChecks.problems(open.getWindow().getDecorView(), screen));
    }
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
