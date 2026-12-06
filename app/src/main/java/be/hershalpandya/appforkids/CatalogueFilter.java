package be.hershalpandya.appforkids;

import androidx.core.util.Function;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * What the child chose to see in the catalogue: one year, subject and topic, each possibly "all".
 * It says which games pass, which choices the games offer, and the read-aloud clip key of every
 * filter button, which must match the recorded clips.
 */
final class CatalogueFilter {
  /** One thing a child can filter by; its key starts its clip keys. */
  enum Facet {
    YEAR("year"),
    SUBJECT("subject"),
    TOPIC("topic");

    final String key;

    Facet(String key) {
      this.key = key;
    }
  }

  static final CatalogueFilter ALL = new CatalogueFilter(null, null, null);

  private final String year;
  private final String subject;
  // A topic is chosen within its subject: "subject\ntopic", as options(TOPIC, …) gives it.
  private final String topic;

  private CatalogueFilter(String year, String subject, String topic) {
    this.year = year;
    this.subject = subject;
    this.topic = topic;
  }

  /** The filter with one facet set to a choice from {@link #options}, or to all when null. */
  CatalogueFilter with(Facet facet, String choice) {
    return switch (facet) {
      case YEAR -> new CatalogueFilter(choice, subject, topic);
      case SUBJECT -> new CatalogueFilter(year, choice, topic);
      case TOPIC -> new CatalogueFilter(year, subject, choice);
    };
  }

  /** The choice made for a facet, or null for all. */
  String chosen(Facet facet) {
    return switch (facet) {
      case YEAR -> year;
      case SUBJECT -> subject;
      case TOPIC -> topic;
    };
  }

  boolean active() {
    return year != null || subject != null || topic != null;
  }

  boolean accepts(GameDefinition game) {
    if (year != null && !year.equals(game.year)) return false;
    boolean subjectMatch = subject == null;
    boolean topicMatch = topic == null;
    for (GameDefinition.Classification classification : game.classifications) {
      if (classification.subject.equals(subject)) subjectMatch = true;
      for (String item : classification.topics) {
        if ((classification.subject + "\n" + item).equals(topic)) topicMatch = true;
      }
    }
    return subjectMatch && topicMatch;
  }

  /** A facet's choices, in order, with the label each shows: the app's grades, or the games'. */
  static Map<String, String> options(Facet facet, List<GameDefinition> games, List<String> grades) {
    Map<String, String> options = new LinkedHashMap<>();
    if (facet == Facet.YEAR) {
      for (String grade : grades) options.put(grade, grade);
      return options;
    }
    for (GameDefinition game : games) {
      for (GameDefinition.Classification item : game.classifications) {
        if (facet == Facet.SUBJECT) {
          options.put(item.subject, item.subjectLabel);
        } else {
          for (int i = 0; i < item.topics.size(); i++) {
            options.put(item.subject + "\n" + item.topics.get(i), item.topicLabels.get(i));
          }
        }
      }
    }
    return options;
  }

  /**
   * The clip key of a choice, such as {@code year-p1} or {@code topic-mathematics-counting}, and
   * {@code year-all} for all; {@code Leerjaar 1} gives {@code year-leerjaar-1}. A worksheet's new
   * value gets a key with no approved clip, and so no 🔊, until it is recorded.
   */
  static String clip(Facet facet, String choice) {
    // Clip keys are [a-z0-9] words joined by "-": "Leerjaar 1" becomes leerjaar-1.
    String part =
        choice == null ? "all" : choice.toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9]+", "-");
    return facet.key + "-" + part;
  }

  /** The clip key of the button that opens a facet's choices, naming the current choice. */
  String buttonClip(Facet facet) {
    return "filter-" + clip(facet, chosen(facet));
  }

  /** The choices to keep in saved instance state, by key; null for all. */
  Map<String, String> saved() {
    String[] parts = topic == null ? null : topic.split("\n", 2);
    Map<String, String> state = new LinkedHashMap<>();
    state.put("year", year);
    state.put("subject", subject);
    state.put("topicSubject", parts == null ? null : parts[0]);
    state.put("topic", parts == null ? null : parts[1]);
    return state;
  }

  /**
   * The filter whose {@link #saved} choices these are; a topic without its subject counts as all.
   */
  static CatalogueFilter restore(Function<String, String> state) {
    String topicSubject = state.apply("topicSubject");
    String topic = state.apply("topic");
    return new CatalogueFilter(
        state.apply("year"),
        state.apply("subject"),
        topicSubject == null || topic == null ? null : topicSubject + "\n" + topic);
  }
}
