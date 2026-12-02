package be.hershalpandya.appforkids;

/**
 * Counts the seconds a child spends on one exercise. It runs only while the exercise is on screen,
 * so the catalogue, a closed app and a night away from the tablet add nothing (#107).
 */
final class PlayTimer {
  /** Caps a stuck clock or a tablet left open on a question, so one value cannot look absurd. */
  static final long MAX_SECONDS = 24L * 60 * 60;

  private long carriedMillis;
  private long startedAt = -1;

  /** Begins a new count, or resumes a saved one. */
  void reset(int savedSeconds) {
    carriedMillis = Math.max(0, savedSeconds) * 1000L;
    startedAt = -1;
  }

  void start(long nowMillis) {
    if (startedAt < 0) startedAt = nowMillis;
  }

  void stop(long nowMillis) {
    if (startedAt >= 0) carriedMillis += Math.max(0, nowMillis - startedAt);
    startedAt = -1;
  }

  boolean running() {
    return startedAt >= 0;
  }

  int seconds(long nowMillis) {
    long total = carriedMillis;
    if (startedAt >= 0) total += Math.max(0, nowMillis - startedAt);
    return (int) Math.min(MAX_SECONDS, total / 1000);
  }

  /** « 45 s », « 2 min 05 s » or « 1 h 03 min ». */
  static String format(int seconds) {
    if (seconds < 60) return seconds + " s";
    if (seconds < 3600) return seconds / 60 + " min " + twoDigits(seconds % 60) + " s";
    return seconds / 3600 + " h " + twoDigits(seconds % 3600 / 60) + " min";
  }

  private static String twoDigits(int value) {
    return (value < 10 ? "0" : "") + value;
  }
}
