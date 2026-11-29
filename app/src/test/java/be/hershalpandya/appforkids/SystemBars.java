package be.hershalpandya.appforkids;

import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import org.robolectric.RuntimeEnvironment;

/**
 * Gives the Robolectric window a status bar on top and a navigation bar at the bottom.
 *
 * <p>Robolectric reports no system bars by default, so a control under a bar would go unnoticed.
 * Its {@code SystemUi} simulation is not public API yet, so this reaches it by reflection. If a
 * Robolectric upgrade renames it, this fails loudly rather than silently testing without bars.
 */
final class SystemBars {
  private static final String SYSTEM_UI = "org.robolectric.shadows.SystemUi";

  private SystemBars() {}

  static void simulate(int statusBarDp, int navigationBarDp) {
    try {
      Class<?> systemUi = Class.forName(SYSTEM_UI);
      Class<?> statusBehavior = Class.forName(SYSTEM_UI + "$StatusBarBehavior");
      Class<?> navigationBehavior = Class.forName(SYSTEM_UI + "$NavigationBarBehavior");
      Class<?> side = Class.forName(SYSTEM_UI + "$SystemBar$Side");
      Method forDefaultDisplay = systemUi.getDeclaredMethod("systemUiForDefaultDisplay");
      forDefaultDisplay.setAccessible(true);
      Method setBehavior =
          systemUi.getDeclaredMethod("setBehavior", statusBehavior, navigationBehavior);
      setBehavior.setAccessible(true);
      setBehavior.invoke(
          forDefaultDisplay.invoke(null),
          bar(statusBehavior, side.getField("TOP").get(null), statusBarDp),
          bar(navigationBehavior, side.getField("BOTTOM").get(null), navigationBarDp));
    } catch (ReflectiveOperationException error) {
      throw new AssertionError("Robolectric's system bar simulation has changed", error);
    }
  }

  private static Object bar(Class<?> behavior, Object side, int sizeDp) {
    return Proxy.newProxyInstance(
        behavior.getClassLoader(),
        new Class<?>[] {behavior},
        (proxy, method, args) -> {
          switch (method.getName()) {
            case "calculateSide":
              return side;
            case "calculateSize":
              float density =
                  RuntimeEnvironment.getApplication().getResources().getDisplayMetrics().density;
              return Math.round(sizeDp * density);
            case "hashCode":
              return System.identityHashCode(proxy);
            case "equals":
              return proxy == args[0];
            case "toString":
              return side + " bar of " + sizeDp + " dp";
            default:
              throw new UnsupportedOperationException(method.getName());
          }
        });
  }
}
