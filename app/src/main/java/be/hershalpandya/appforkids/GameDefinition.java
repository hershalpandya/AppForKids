package be.hershalpandya.appforkids;

import android.content.Context;
import android.content.res.AssetManager;
import android.content.res.Resources;
import android.text.TextUtils;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

final class GameDefinition {
  enum Type {
    TAP_TO_CHOOSE,
    MATCHING
  }

  final Type type;
  final String id;
  final int revision;
  final String year;
  final String classificationLabel;
  final List<Classification> classifications;
  final String title;
  final String objective;
  final String instructions;
  final String workedExample;
  final GamePresentation workedExamplePresentation;
  final String completionMessage;
  final GamePresentation completionPresentation;
  final List<Question> questions;

  /** Whether each new round asks the questions in a random order. */
  final boolean shuffled;

  /** A picture for the instructions screen, such as the solar system, or null. */
  final GamePicture picture;

  /** An approved clay picture from {@code assets/art} with the words TalkBack reads for it. */
  record GamePicture(String art, String description) {
    String path() {
      return "art/" + art + ".webp";
    }

    static GamePicture load(JSONObject owner, boolean schema2) throws JSONException {
      if (!owner.has("picture")) return null;
      if (!schema2) throw new JSONException("Pictures require schemaVersion 2");
      JSONObject entry = owner.getJSONObject("picture");
      String art = entry.getString("art");
      String description = entry.getString("description");
      if (entry.length() != 2
          || !art.matches("[a-z0-9]+(?:-[a-z0-9]+)*/[a-z0-9]+(?:-[a-z0-9]+)*")
          || description.trim().isEmpty()) {
        throw new JSONException("Invalid picture " + art);
      }
      return new GamePicture(art, description);
    }
  }

  final List<Pair> pairs;

  /** The pairs followed by each alternative set of pairs; a round plays exactly one of them. */
  final List<List<Pair>> pairForms;

  /** The bundled catalogue, with defaults and labels in the app's language. */
  static List<GameDefinition> loadCatalogue(Context context) throws IOException, JSONException {
    AssetManager assets = context.getAssets();
    JSONArray entries = readJson(assets, "catalogue.json").getJSONArray("games");
    List<GameDefinition> games = new ArrayList<>();
    for (int i = 0; i < entries.length(); i++) {
      try (InputStream input = assets.open("games/" + entries.getString(i))) {
        games.add(load(input, context));
      }
    }
    return games;
  }

  private GameDefinition(JSONObject data, JSONObject vocabulary, Resources texts)
      throws JSONException {
    id = data.getString("id");
    revision = data.getInt("revision");
    int schemaVersion = data.getInt("schemaVersion");
    if ((schemaVersion != 1 && schemaVersion != 2) || revision < 1) {
      throw new JSONException("Unsupported definition for " + id);
    }
    String presentationId = schemaVersion == 2 ? id : null;
    Map<String, GamePresentation> gamePresentation =
        GamePresentation.load(data, presentationId, List.of("completionMessage", "workedExample"));
    completionPresentation = GamePresentation.forRole(gamePresentation, "completionMessage");
    workedExamplePresentation = GamePresentation.forRole(gamePresentation, "workedExample");
    List<Classification> resolved = new ArrayList<>();
    classificationLabel =
        classification(data, vocabulary, schemaVersion, id, revision, resolved, texts);
    classifications = Collections.unmodifiableList(resolved);
    year = data.getString("year");
    if (gradeIndex(year) < 0) {
      throw new JSONException("Unsupported year for " + id);
    }
    title = data.getString("title");
    objective = data.getString("objective");
    instructions = data.getString("instructions");
    workedExample = data.getString("workedExample");
    picture = GamePicture.load(data, schemaVersion == 2);
    String order = data.optString("questionOrder", "fixed");
    if (!order.equals("fixed") && !order.equals("shuffled")) {
      throw new JSONException("Unsupported questionOrder for " + id);
    }
    if (order.equals("shuffled") && schemaVersion != 2) {
      throw new JSONException("questionOrder requires schemaVersion 2");
    }
    shuffled = order.equals("shuffled");
    switch (data.getString("type")) {
      case "tap-to-choose":
        type = Type.TAP_TO_CHOOSE;
        completionMessage =
            data.optString("completionMessage", texts.getString(R.string.completion_questions));
        questions = loadQuestions(data.getJSONArray("questions"), presentationId);
        pairs = Collections.emptyList();
        pairForms = Collections.emptyList();
        break;
      case "matching":
        type = Type.MATCHING;
        completionMessage =
            data.optString("completionMessage", texts.getString(R.string.completion_pairs));
        questions = Collections.emptyList();
        pairs = loadPairs(data.getJSONArray("pairs"), presentationId);
        pairForms = loadPairForms(data, pairs, presentationId);
        break;
      default:
        throw new JSONException("Unsupported game type for " + id);
    }
  }

  private static List<Question> loadQuestions(JSONArray entries, String presentationId)
      throws JSONException {
    if (entries.length() == 0) {
      throw new JSONException("At least one question is required");
    }
    List<Question> questions = new ArrayList<>();
    for (int i = 0; i < entries.length(); i++) {
      questions.add(new Question(entries.getJSONObject(i), presentationId));
    }
    return questions;
  }

  private static List<List<Pair>> loadPairForms(
      JSONObject data, List<Pair> base, String presentationId) throws JSONException {
    List<List<Pair>> forms = new ArrayList<>();
    forms.add(base);
    if (data.has("pairVariations")) {
      if (presentationId == null) throw new JSONException("pairVariations require schemaVersion 2");
      JSONArray sets = data.getJSONArray("pairVariations");
      if (sets.length() == 0 || sets.length() > 2) {
        throw new JSONException("A matching game has one or two pair variations");
      }
      for (int i = 0; i < sets.length(); i++) {
        List<Pair> form = loadPairs(sets.getJSONArray(i), presentationId);
        if (form.size() != base.size()) {
          throw new JSONException("Each pair variation needs as many pairs as pairs");
        }
        forms.add(form);
      }
    }
    return Collections.unmodifiableList(forms);
  }

  /** The pairs for a saved form; empty when the saved form does not exist. */
  List<Pair> pairsFor(ExerciseProgress saved) {
    return pairsFor(saved == null || saved.variants.isEmpty() ? 0 : saved.variants.get(0));
  }

  /** The pairs of one form; empty when that form does not exist. */
  List<Pair> pairsFor(int variant) {
    return variant >= 0 && variant < pairForms.size() ? pairForms.get(variant) : List.of();
  }

  private static List<Pair> loadPairs(JSONArray entries, String presentationId)
      throws JSONException {
    if (entries.length() < 2) {
      throw new JSONException("At least two matching pairs are required");
    }
    List<Pair> pairs = new ArrayList<>();
    for (int i = 0; i < entries.length(); i++) {
      pairs.add(new Pair(entries.getJSONObject(i), presentationId));
    }
    return pairs;
  }

  static final class Classification {
    final String subject;
    final List<String> topics;
    final String subjectLabel;
    final List<String> topicLabels;

    Classification(
        String subject, List<String> topics, String subjectLabel, List<String> topicLabels) {
      this.subject = subject;
      this.topics = Collections.unmodifiableList(topics);
      this.subjectLabel = subjectLabel;
      this.topicLabels = Collections.unmodifiableList(topicLabels);
    }
  }

  static final class Pair {
    final String left;
    final String right;
    final String correctFeedback;
    final String retryFeedback;
    private final Map<String, GamePresentation> presentation;

    private Pair(JSONObject data, String presentationId) throws JSONException {
      left = data.getString("left");
      right = data.getString("right");
      correctFeedback = data.getString("correctFeedback");
      retryFeedback = data.getString("retryFeedback");
      presentation =
          GamePresentation.load(
              data, presentationId, List.of("left", "right", "correctFeedback", "retryFeedback"));
    }

    GamePresentation presentation(String role) {
      return GamePresentation.forRole(presentation, role);
    }
  }

  static final class Question {
    final String prompt;
    final List<String> visualRows;
    final List<CakeDiagram> cakeDiagrams;
    final GamePicture picture;
    final List<String> choices;
    final String answer;
    final String correctFeedback;
    final String retryFeedback;
    private final Map<String, GamePresentation> presentation;

    /** Other forms of this question; a round asks one of this and these at random. */
    final List<Question> variations;

    private Question(JSONObject data, String presentationId) throws JSONException {
      this(data, presentationId, true);
    }

    private Question(JSONObject data, String presentationId, boolean allowVariations)
        throws JSONException {
      prompt = data.getString("prompt");
      visualRows = strings(data.getJSONArray("visualRows"));
      cakeDiagrams = CakeDiagram.load(data, presentationId != null);
      picture = GamePicture.load(data, presentationId != null);
      choices = strings(data.getJSONArray("choices"));
      answer = data.getString("answer");
      correctFeedback = data.getString("correctFeedback");
      retryFeedback = data.getString("retryFeedback");
      if (!choices.contains(answer)) {
        throw new JSONException("Answer is missing from choices for " + prompt);
      }
      List<String> roles = new ArrayList<>(List.of("prompt", "correctFeedback", "retryFeedback"));
      for (int i = 0; i < choices.size(); i++) roles.add(choiceRole(i));
      presentation = GamePresentation.load(data, presentationId, roles);
      if (!data.has("variations")) {
        variations = Collections.emptyList();
      } else {
        if (presentationId == null || !allowVariations) {
          throw new JSONException("Variations require schemaVersion 2, on a question only");
        }
        JSONArray entries = data.getJSONArray("variations");
        if (entries.length() == 0 || entries.length() > 2) {
          throw new JSONException("A question has one or two variations");
        }
        List<Question> forms = new ArrayList<>();
        for (int i = 0; i < entries.length(); i++) {
          forms.add(new Question(entries.getJSONObject(i), presentationId, false));
        }
        variations = Collections.unmodifiableList(forms);
      }
    }

    /** This question followed by its variations; a round asks exactly one of them. */
    List<Question> forms() {
      List<Question> forms = new ArrayList<>();
      forms.add(this);
      forms.addAll(variations);
      return forms;
    }

    private static String choiceRole(int index) {
      return "choice-" + (index + 1);
    }

    GamePresentation choicePresentation(int index) {
      return presentation(choiceRole(index));
    }

    GamePresentation presentation(String role) {
      return GamePresentation.forRole(presentation, role);
    }
  }

  /** The grade's place in the app's school system, in catalogue order, or -1 if unsupported. */
  static int gradeIndex(String grade) {
    return AppProfile.GRADES.indexOf(grade);
  }

  private static List<String> strings(JSONArray entries) throws JSONException {
    List<String> values = new ArrayList<>();
    for (int i = 0; i < entries.length(); i++) {
      values.add(entries.getString(i));
    }
    return values;
  }

  static GameDefinition load(InputStream input, Context context) throws IOException, JSONException {
    AssetManager assets = context.getAssets();
    JSONObject data = readJson(input);
    Object version = data.getInt("schemaVersion") == 2 ? data.get("vocabularyVersion") : 1;
    if (!Integer.valueOf(1).equals(version)
        && !Integer.valueOf(2).equals(version)
        && !Integer.valueOf(3).equals(version)
        && !Integer.valueOf(4).equals(version)
        && !Integer.valueOf(5).equals(version)) {
      throw new JSONException("Unsupported vocabularyVersion");
    }
    try (InputStream vocabulary = assets.open("classification-v" + version + ".json")) {
      return new GameDefinition(data, readJson(vocabulary), context.getResources());
    }
  }

  private static String classification(
      JSONObject data,
      JSONObject vocabulary,
      int schema,
      String id,
      int revision,
      List<Classification> resolved,
      Resources texts)
      throws JSONException {
    JSONArray entries;
    if (schema == 1) {
      entries = vocabulary.getJSONObject("legacy").optJSONArray(id + "@" + revision);
      if (entries == null) return texts.getString(R.string.unclassified);
    } else {
      entries = data.getJSONArray("classification");
      if (entries.length() == 0) throw new JSONException("Classification needs a subject");
    }
    JSONObject subjects = vocabulary.getJSONObject("subjects");
    Set<String> seenSubjects = new HashSet<>();
    List<String> labels = new ArrayList<>();
    for (int i = 0; i < entries.length(); i++) {
      JSONObject entry = entries.getJSONObject(i);
      String subject = entry.getString("subject");
      if (!seenSubjects.add(subject) || !subjects.has(subject)) {
        throw new JSONException("Duplicate or unknown subject: " + subject);
      }
      JSONObject definition = subjects.getJSONObject(subject);
      JSONObject knownTopics = definition.getJSONObject("topics");
      JSONArray topics = entry.getJSONArray("topics");
      if (topics.length() == 0) throw new JSONException("Subject needs a topic: " + subject);
      Set<String> seenTopics = new HashSet<>();
      List<String> topicLabels = new ArrayList<>();
      List<String> topicIds = new ArrayList<>();
      for (int j = 0; j < topics.length(); j++) {
        String topic = topics.getString(j);
        if (!seenTopics.add(topic) || !knownTopics.has(topic)) {
          throw new JSONException("Duplicate or unknown topic: " + topic);
        }
        topicIds.add(topic);
        topicLabels.add(knownTopics.getString(topic));
      }
      resolved.add(
          new Classification(subject, topicIds, definition.getString("label"), topicLabels));
      labels.add(
          texts.getString(
              R.string.subject_topics,
              definition.getString("label"),
              TextUtils.join(texts.getString(R.string.topic_separator), topicLabels)));
    }
    return TextUtils.join(texts.getString(R.string.subject_separator), labels);
  }

  private static JSONObject readJson(AssetManager assets, String file)
      throws IOException, JSONException {
    try (InputStream input = assets.open("games/" + file)) {
      return readJson(input);
    }
  }

  static JSONObject readJson(InputStream input) throws IOException, JSONException {
    ByteArrayOutputStream bytes = new ByteArrayOutputStream();
    byte[] buffer = new byte[4096];
    int count;
    while ((count = input.read(buffer)) != -1) {
      bytes.write(buffer, 0, count);
    }
    return new JSONObject(new String(bytes.toByteArray(), StandardCharsets.UTF_8));
  }
}
