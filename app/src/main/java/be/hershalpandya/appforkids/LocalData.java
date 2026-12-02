package be.hershalpandya.appforkids;

import android.content.SharedPreferences;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** Profiles and completed results share one local store so deletion can commit atomically. */
final class LocalData {
  private static final String PROFILES = "children";
  private static final String RESULTS = "results";
  private static final String PROGRESS = "progress";
  private static final String AUTOMATIC_AUDIO = "automaticAudio";
  private static final String LOOK = "look";
  private final SharedPreferences preferences;
  private final List<Child> children = new ArrayList<>();
  private boolean profilesDamaged;

  static final class Child {
    final String id, name;

    Child(String id, String name) {
      this.id = id;
      this.name = name;
    }
  }

  enum AddResult {
    ADDED,
    INVALID,
    DUPLICATE,
    FAILED
  }

  enum DeleteResult {
    DELETED,
    UNREADABLE,
    FAILED
  }

  enum ResultStatus {
    NONE,
    CURRENT,
    PREVIOUS,
    UNREADABLE
  }

  static final class Result {
    final int revision, count, score, maximum;
    final boolean scored;

    /** Seconds the best game took; 0 when it was not timed. */
    final int seconds;

    Result(int revision, int count, int score, int maximum, boolean scored, int seconds) {
      this.revision = revision;
      this.count = count;
      this.score = score;
      this.maximum = maximum;
      this.scored = scored;
      this.seconds = seconds;
    }
  }

  static final class Recovery {
    final boolean unreadable;
    final boolean progressUnreadable;
    private final JSONObject results;
    private final JSONObject progress;

    Recovery(
        boolean unreadable, boolean progressUnreadable, JSONObject results, JSONObject progress) {
      this.unreadable = unreadable;
      this.progressUnreadable = progressUnreadable;
      this.results = results;
      this.progress = progress;
    }
  }

  LocalData(SharedPreferences preferences) {
    this.preferences = preferences;
  }

  boolean automaticAudioEnabled() {
    return preferences.getBoolean(AUTOMATIC_AUDIO, true);
  }

  void setAutomaticAudioEnabled(boolean enabled) {
    preferences.edit().putBoolean(AUTOMATIC_AUDIO, enabled).apply();
  }

  /** The look the parent chose, for the whole tablet rather than per child. */
  Look look() {
    return Look.named(preferences.getString(LOOK, null));
  }

  void setLook(Look look) {
    preferences.edit().putString(LOOK, look.id).apply();
  }

  List<Child> children() {
    return Collections.unmodifiableList(children);
  }

  boolean profilesDamaged() {
    return profilesDamaged;
  }

  void loadChildren() {
    children.clear();
    profilesDamaged = false;
    try {
      JSONArray list = new JSONArray(preferences.getString(PROFILES, "[]"));
      for (int i = 0; i < list.length(); i++) {
        JSONObject item = list.getJSONObject(i);
        String id = item.getString("id"), name = item.getString("name");
        if (id.isEmpty() || name.isEmpty()) throw new JSONException("Invalid profile");
        for (Child existing : children) {
          if (existing.id.equals(id) || sameName(existing.name, name))
            throw new JSONException("Duplicate profile");
        }
        children.add(new Child(id, name));
      }
    } catch (JSONException | ClassCastException error) {
      children.clear();
      profilesDamaged = true;
    }
  }

  private static boolean sameName(String first, String second) {
    return first.toLowerCase(Locale.ROOT).equals(second.toLowerCase(Locale.ROOT));
  }

  AddResult addChild(String input) {
    String value = input.trim();
    if (value.isEmpty() || value.length() > 40) return AddResult.INVALID;
    for (int i = 0; i < value.length(); i++)
      if (Character.isISOControl(value.charAt(i))) return AddResult.INVALID;
    for (Child child : children) if (sameName(child.name, value)) return AddResult.DUPLICATE;
    List<Child> updated = new ArrayList<>(children);
    updated.add(new Child(UUID.randomUUID().toString(), value));
    return saveChildren(updated, null, null) ? AddResult.ADDED : AddResult.FAILED;
  }

  boolean eraseDamagedProfiles() {
    if (!saveChildren(new ArrayList<>(), new JSONObject(), new JSONObject())) return false;
    profilesDamaged = false;
    return true;
  }

  DeleteResult deleteChild(Child child) {
    JSONObject results = readResults();
    JSONObject progress = storedProgress();
    if (results == null) return DeleteResult.UNREADABLE;
    List<Child> updated = new ArrayList<>(children);
    updated.remove(child);
    results.remove(child.id);
    progress.remove(child.id);
    return saveChildren(updated, results, progress) ? DeleteResult.DELETED : DeleteResult.FAILED;
  }

  private boolean saveChildren(List<Child> updated, JSONObject results, JSONObject progress) {
    JSONArray list = new JSONArray();
    try {
      for (Child child : updated) {
        JSONObject item = new JSONObject();
        item.put("id", child.id);
        item.put("name", child.name);
        list.put(item);
      }
    } catch (JSONException error) {
      return false;
    }
    SharedPreferences.Editor editor = preferences.edit().putString(PROFILES, list.toString());
    if (results != null) editor.putString(RESULTS, results.toString());
    if (progress != null) editor.putString(PROGRESS, progress.toString());
    if (!editor.commit()) return false;
    children.clear();
    children.addAll(updated);
    return true;
  }

  private static boolean validGameResult(JSONObject result) {
    if (result == null) return false;
    try {
      int revision = result.getInt("revision"), count = result.getInt("count");
      boolean hasScore = result.has("score"), hasMaximum = result.has("maximum");
      if (result.optInt("seconds", 0) < 0) return false;
      if (hasScore != hasMaximum) return false;
      if (!hasScore) return revision >= 1 && count >= 1;
      int score = result.getInt("score"), maximum = result.getInt("maximum");
      return revision >= 1 && count >= 1 && maximum >= 2 && score >= 0 && score <= maximum;
    } catch (JSONException error) {
      return false;
    }
  }

  private JSONObject readResults() {
    try {
      JSONObject results = new JSONObject(preferences.getString(RESULTS, "{}"));
      java.util.Iterator<String> ids = results.keys();
      while (ids.hasNext()) {
        JSONObject games = results.optJSONObject(ids.next());
        if (games == null) return null;
        java.util.Iterator<String> gameIds = games.keys();
        while (gameIds.hasNext())
          if (!validGameResult(games.optJSONObject(gameIds.next()))) return null;
      }
      return results;
    } catch (JSONException | ClassCastException error) {
      return null;
    }
  }

  /** Saved places are a convenience: an unreadable entry is skipped, never a reason to block. */
  private record ProgressScan(JSONObject readable, boolean damaged) {}

  private ProgressScan scanProgress() {
    JSONObject stored;
    try {
      stored = new JSONObject(preferences.getString(PROGRESS, "{}"));
    } catch (JSONException | ClassCastException error) {
      return new ProgressScan(new JSONObject(), true);
    }
    JSONObject readable = new JSONObject();
    boolean damaged = false;
    for (java.util.Iterator<String> ids = stored.keys(); ids.hasNext(); ) {
      String id = ids.next();
      JSONObject games = stored.optJSONObject(id);
      if (games == null) {
        damaged = true;
        continue;
      }
      JSONObject validGames = new JSONObject();
      for (java.util.Iterator<String> gameIds = games.keys(); gameIds.hasNext(); ) {
        String gameId = gameIds.next();
        JSONObject item = games.optJSONObject(gameId);
        try {
          if (item == null) throw new JSONException("Invalid game progress");
          ExerciseProgress.fromJson(item);
          validGames.put(gameId, item);
        } catch (JSONException | IllegalArgumentException error) {
          damaged = true;
        }
      }
      try {
        if (validGames.length() > 0) readable.put(id, validGames);
      } catch (JSONException error) {
        damaged = true;
      }
    }
    return new ProgressScan(readable, damaged);
  }

  private JSONObject readProgress() {
    return scanProgress().readable();
  }

  /**
   * The stored places as they are, for writing. Unreadable entries stay until the parent repairs
   * them, so only the repair loses data. A store that is not JSON at all has nothing to keep.
   */
  private JSONObject storedProgress() {
    try {
      return new JSONObject(preferences.getString(PROGRESS, "{}"));
    } catch (JSONException | ClassCastException error) {
      return new JSONObject();
    }
  }

  boolean progressReadable() {
    return !scanProgress().damaged();
  }

  ExerciseProgress progress(Child child, String gameId) {
    JSONObject games = readProgress().optJSONObject(child.id);
    JSONObject value = games == null ? null : games.optJSONObject(gameId);
    if (value == null) return null;
    try {
      return ExerciseProgress.fromJson(value);
    } catch (JSONException | IllegalArgumentException error) {
      return null;
    }
  }

  boolean saveProgress(Child child, String gameId, ExerciseProgress value) {
    JSONObject progress = storedProgress();
    try {
      JSONObject games = progress.optJSONObject(child.id);
      if (games == null) {
        games = new JSONObject();
        progress.put(child.id, games);
      }
      games.put(gameId, value.toJson());
      return preferences.edit().putString(PROGRESS, progress.toString()).commit();
    } catch (JSONException error) {
      return false;
    }
  }

  private static void clearProgress(JSONObject progress, String childId, String gameId) {
    JSONObject games = progress.optJSONObject(childId);
    if (games != null) {
      games.remove(gameId);
      if (games.length() == 0) progress.remove(childId);
    }
  }

  /**
   * Forgets saved places that can no longer resume: a game no longer in the catalogue, or an older
   * revision. Results are kept, since the catalogue still shows « ★ Ancienne version terminée ».
   */
  void dropStaleProgress(java.util.Map<String, Integer> currentRevisions) {
    JSONObject readable = readProgress();
    JSONObject progress = storedProgress();
    boolean changed = false;
    List<String> childIds = new ArrayList<>();
    for (java.util.Iterator<String> ids = readable.keys(); ids.hasNext(); )
      childIds.add(ids.next());
    for (String childId : childIds) {
      JSONObject games = readable.optJSONObject(childId);
      List<String> gameIds = new ArrayList<>();
      for (java.util.Iterator<String> ids = games.keys(); ids.hasNext(); ) gameIds.add(ids.next());
      for (String gameId : gameIds) {
        Integer revision = currentRevisions.get(gameId);
        if (revision == null || games.optJSONObject(gameId).optInt("revision") != revision) {
          clearProgress(progress, childId, gameId);
          changed = true;
        }
      }
    }
    if (changed) preferences.edit().putString(PROGRESS, progress.toString()).apply();
  }

  boolean resultsReadable() {
    return readResults() != null;
  }

  Recovery prepareRecovery() {
    JSONObject recovered = new JSONObject();
    boolean unreadable = false;
    try {
      JSONObject stored = new JSONObject(preferences.getString(RESULTS, "{}"));
      java.util.Iterator<String> ids = stored.keys();
      while (ids.hasNext()) {
        String id = ids.next();
        JSONObject games = stored.optJSONObject(id);
        if (games == null) continue;
        JSONObject validGames = new JSONObject();
        java.util.Iterator<String> gameIds = games.keys();
        while (gameIds.hasNext()) {
          String gameId = gameIds.next();
          JSONObject result = games.optJSONObject(gameId);
          if (validGameResult(result)) validGames.put(gameId, result);
        }
        recovered.put(id, validGames);
      }
    } catch (JSONException | ClassCastException error) {
      unreadable = true;
      recovered = new JSONObject();
    }
    ProgressScan progress = scanProgress();
    return new Recovery(unreadable, progress.damaged(), recovered, progress.readable());
  }

  boolean recoverResults(Recovery recovery) {
    return preferences
        .edit()
        .putString(RESULTS, recovery.results.toString())
        .putString(PROGRESS, recovery.progress.toString())
        .commit();
  }

  ResultStatus resultStatus(Child child, String gameId, int revision) {
    JSONObject results = readResults();
    if (results == null) return ResultStatus.UNREADABLE;
    JSONObject games = results.optJSONObject(child.id);
    JSONObject result = games == null ? null : games.optJSONObject(gameId);
    if (result == null) return ResultStatus.NONE;
    return result.optInt("revision") == revision ? ResultStatus.CURRENT : ResultStatus.PREVIOUS;
  }

  Result result(Child child, String gameId, int revision) {
    JSONObject results = readResults();
    if (results == null) return null;
    JSONObject games = results.optJSONObject(child.id);
    JSONObject value = games == null ? null : games.optJSONObject(gameId);
    if (value == null || value.optInt("revision") != revision) return null;
    return new Result(
        value.optInt("revision"),
        value.optInt("count"),
        value.optInt("score"),
        value.optInt("maximum"),
        value.has("score") && value.has("maximum"),
        Math.max(0, value.optInt("seconds", 0)));
  }

  boolean finishRound(Child child, String gameId, int revision, int count, int score, int maximum) {
    return finishRound(child, gameId, revision, count, score, maximum, 0);
  }

  /**
   * Saves a finished game. A higher score replaces the best; an equal score replaces it only when
   * this game was timed and was faster (or the best was not timed), so the time shown goes with the
   * best score.
   */
  boolean finishRound(
      Child child, String gameId, int revision, int count, int score, int maximum, int seconds) {
    JSONObject results = readResults();
    JSONObject progress = storedProgress();
    if (results == null) return false;
    try {
      JSONObject games = results.optJSONObject(child.id);
      if (games == null) {
        games = new JSONObject();
        results.put(child.id, games);
      }
      JSONObject old = games.optJSONObject(gameId);
      boolean replace =
          old == null
              || old.getInt("revision") != revision
              || !old.has("score")
              || score > old.getInt("score")
              || (score == old.getInt("score")
                  && seconds > 0
                  && (old.optInt("seconds", 0) <= 0 || seconds < old.optInt("seconds", 0)));
      if (replace) {
        JSONObject result = new JSONObject();
        result.put("revision", revision);
        result.put("count", count);
        result.put("score", score);
        result.put("maximum", maximum);
        if (seconds > 0) result.put("seconds", seconds);
        games.put(gameId, result);
      }
      clearProgress(progress, child.id, gameId);
      return preferences
          .edit()
          .putString(RESULTS, results.toString())
          .putString(PROGRESS, progress.toString())
          .commit();
    } catch (JSONException error) {
      return false;
    }
  }

  boolean resetResults(Child child) {
    JSONObject results = readResults();
    JSONObject progress = storedProgress();
    if (results == null) return false;
    results.remove(child.id);
    progress.remove(child.id);
    return preferences
        .edit()
        .putString(RESULTS, results.toString())
        .putString(PROGRESS, progress.toString())
        .commit();
  }
}
