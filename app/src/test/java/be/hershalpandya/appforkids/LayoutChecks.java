package be.hershalpandya.appforkids;

import android.graphics.Rect;
import android.text.Layout;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import java.util.ArrayList;
import java.util.List;

/**
 * Explains, in words, the layout faults a screenshot only shows: a tappable control under a system
 * bar, past the screen edge or overlapping another one, such as a 🔊 over its button (#75), and
 * text cut off inside its view or split mid-word.
 */
final class LayoutChecks {
  private LayoutChecks() {}

  /** Returns one line per fault in the window that {@code root} belongs to. */
  static List<String> problems(View root, View screenRoot) {
    List<String> problems = new ArrayList<>();
    WindowInsetsCompat insets = ViewCompat.getRootWindowInsets(screenRoot);
    if (insets == null) {
      problems.add("the window has no insets");
      return problems;
    }
    Insets bars =
        insets.getInsets(
            WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout());
    if (bars.top == 0 || bars.bottom == 0) {
      problems.add("the simulated system bars are missing: " + bars);
    }
    int[] screenOrigin = new int[2];
    screenRoot.getLocationOnScreen(screenOrigin);
    Rect safeArea =
        new Rect(
            screenOrigin[0] + bars.left,
            screenOrigin[1] + bars.top,
            screenOrigin[0] + screenRoot.getWidth() - bars.right,
            screenOrigin[1] + screenRoot.getHeight() - bars.bottom);
    check(root, safeArea, problems);
    List<View> tappable = new ArrayList<>();
    collectTappable(root, tappable);
    for (int i = 0; i < tappable.size(); i++) {
      for (int j = i + 1; j < tappable.size(); j++) {
        if (Rect.intersects(onScreen(tappable.get(i)), onScreen(tappable.get(j)))) {
          problems.add(
              describe(tappable.get(i))
                  + " overlaps "
                  + describe(tappable.get(j))
                  + ", so a tap meant for one can press the other");
        }
      }
    }
    return problems;
  }

  private static void collectTappable(View view, List<View> tappable) {
    if (!view.isShown()) return;
    if (view.isClickable()) tappable.add(view);
    if (view instanceof ViewGroup) {
      ViewGroup group = (ViewGroup) view;
      for (int i = 0; i < group.getChildCount(); i++)
        collectTappable(group.getChildAt(i), tappable);
    }
  }

  /** Where {@code view} sits on the screen, in pixels. */
  static Rect onScreen(View view) {
    int[] origin = new int[2];
    view.getLocationOnScreen(origin);
    return new Rect(
        origin[0], origin[1], origin[0] + view.getWidth(), origin[1] + view.getHeight());
  }

  private static void check(View view, Rect safeArea, List<String> problems) {
    if (!view.isShown()) return;
    Rect visible = new Rect();
    if (view.getGlobalVisibleRect(visible)) {
      int[] origin = new int[2];
      view.getLocationOnScreen(origin);
      // Global visible rects are window coordinates; move them to the screen.
      int[] windowOrigin = new int[2];
      view.getRootView().getLocationOnScreen(windowOrigin);
      visible.offset(windowOrigin[0], windowOrigin[1]);
      if (view.isClickable()) {
        if (!safeArea.contains(visible)) {
          problems.add(describe(view) + " is under a system bar: visible at " + visible);
        }
        if (origin[0] < safeArea.left || origin[0] + view.getWidth() > safeArea.right) {
          problems.add(
              describe(view)
                  + " runs off the screen: x "
                  + origin[0]
                  + " to "
                  + (origin[0] + view.getWidth())
                  + ", screen "
                  + safeArea.left
                  + " to "
                  + safeArea.right);
        }
      }
      if (view instanceof TextView) checkText((TextView) view, problems);
    }
    if (view instanceof ViewGroup) {
      ViewGroup group = (ViewGroup) view;
      for (int i = 0; i < group.getChildCount(); i++) {
        check(group.getChildAt(i), safeArea, problems);
      }
    }
  }

  private static void checkText(TextView view, List<String> problems) {
    Layout layout = view.getLayout();
    if (layout == null) return;
    int needed =
        layout.getHeight() + view.getCompoundPaddingTop() + view.getCompoundPaddingBottom();
    if (needed > view.getHeight()) {
      problems.add(
          describe(view)
              + " cuts off its text: needs "
              + needed
              + " px of height, has "
              + view.getHeight());
    }
    CharSequence text = layout.getText();
    for (int line = 0; line < layout.getLineCount(); line++) {
      if (layout.getEllipsisCount(line) > 0) {
        problems.add(describe(view) + " shortens its text with an ellipsis");
        return;
      }
      int end = layout.getLineEnd(line);
      if (end > 0
          && end < text.length()
          && Character.isLetter(text.charAt(end - 1))
          && Character.isLetter(text.charAt(end))) {
        problems.add(describe(view) + " splits a word across two lines");
        return;
      }
    }
  }

  private static String describe(View view) {
    String kind = view.getClass().getSimpleName();
    if (view instanceof TextView) {
      CharSequence text = ((TextView) view).getText();
      if (text.length() == 0) text = ((TextView) view).getHint();
      return kind + " « " + text + " »";
    }
    if (view.getContentDescription() != null) {
      return kind + " « " + view.getContentDescription() + " »";
    }
    return kind;
  }
}
