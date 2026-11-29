package be.hershalpandya.appforkids;

import java.util.Collections;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;
import org.json.JSONException;
import org.json.JSONObject;

/** Optional approved artwork and clip key for one piece of worksheet text. */
record GamePresentation(int symbol, String clip) {
  static final GamePresentation NONE = new GamePresentation(0, null);

  static GamePresentation forRole(Map<String, GamePresentation> presentation, String role) {
    GamePresentation entry = presentation.get(role);
    return entry == null ? NONE : entry;
  }

  static Map<String, GamePresentation> load(JSONObject owner, String gameId, List<String> roles)
      throws JSONException {
    if (!owner.has("presentation")) return Collections.emptyMap();
    if (gameId == null) throw new JSONException("Presentation requires schemaVersion 2");
    JSONObject presentation = owner.getJSONObject("presentation");
    String clipPattern = Pattern.quote("game-" + gameId + "-") + "[a-z0-9]+(?:-[a-z0-9]+)*";
    Map<String, GamePresentation> result = new HashMap<>();
    for (Iterator<String> keys = presentation.keys(); keys.hasNext(); ) {
      String role = keys.next();
      if (!roles.contains(role)) throw new JSONException("Unknown presentation role: " + role);
      JSONObject entry = presentation.getJSONObject(role);
      int symbol = entry.has("symbol") ? drawable(entry.getString("symbol")) : 0;
      String clip = entry.has("clip") ? entry.getString("clip") : null;
      if (entry.length() != (symbol == 0 ? 0 : 1) + (clip == null ? 0 : 1)
          || (symbol == 0 && clip == null)
          || (clip != null && !clip.matches(clipPattern))) {
        throw new JSONException("Invalid presentation for " + role);
      }
      result.put(role, new GamePresentation(symbol, clip));
    }
    return result;
  }

  private static int drawable(String name) throws JSONException {
    return switch (name) {
      case "game" -> R.drawable.symbol_game;
      case "mathematics" -> R.drawable.symbol_mathematics;
      case "french" -> R.drawable.symbol_french;
      case "finish" -> R.drawable.symbol_finish;
      case "replay" -> R.drawable.symbol_replay;
      default -> throw new JSONException("Unknown worksheet symbol: " + name);
    };
  }
}
