package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import be.hershalpandya.appforkids.CatalogueFilter.Facet;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

/** The catalogue filter, through its own interface: choices, matches, clip keys and state. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class CatalogueFilterTest {
  private static final List<String> GRADES = List.of("P1", "P2", "P3");

  @Test
  public void choicesComeFromTheGradesAndTheGames() throws Exception {
    List<GameDefinition> games = games();
    assertEquals(List.of("P1", "P2", "P3"), List.copyOf(options(Facet.YEAR, games).keySet()));
    Map<String, String> subjects = options(Facet.SUBJECT, games);
    assertEquals("Mathématiques", subjects.get("mathematics"));
    assertEquals("Compter", options(Facet.TOPIC, games).get("mathematics\ncounting"));
  }

  @Test
  public void eachFacetNarrowsTheGamesAndAllLetsEveryGameThrough() throws Exception {
    List<GameDefinition> games = games();
    GameDefinition counting = games.get(0);
    GameDefinition synonyms = games.get(1);
    CatalogueFilter all = CatalogueFilter.ALL;
    assertFalse(all.active());
    assertTrue(all.accepts(counting) && all.accepts(synonyms));

    CatalogueFilter p1 = all.with(Facet.YEAR, "P1");
    assertTrue(p1.active());
    assertTrue(p1.accepts(counting));
    assertFalse(p1.accepts(synonyms));

    CatalogueFilter mathematics = all.with(Facet.SUBJECT, "mathematics");
    assertTrue(mathematics.accepts(counting));
    assertFalse(mathematics.accepts(synonyms));

    CatalogueFilter topic = all.with(Facet.TOPIC, "mathematics\ncounting");
    assertTrue(topic.accepts(counting));
    assertFalse(topic.accepts(synonyms));
    assertFalse(topic.with(Facet.YEAR, "P3").accepts(counting));
    assertTrue(topic.with(Facet.TOPIC, null).with(Facet.YEAR, "P3").accepts(synonyms));
  }

  @Test
  public void clipKeysMatchTheRecordedClips() {
    assertEquals("year-p1", CatalogueFilter.clip(Facet.YEAR, "P1"));
    assertEquals("year-leerjaar-1", CatalogueFilter.clip(Facet.YEAR, "Leerjaar 1"));
    assertEquals(
        "topic-mathematics-counting", CatalogueFilter.clip(Facet.TOPIC, "mathematics\ncounting"));
    CatalogueFilter filter = CatalogueFilter.ALL.with(Facet.SUBJECT, "mathematics");
    assertEquals("filter-year-all", filter.buttonClip(Facet.YEAR));
    assertEquals("filter-subject-mathematics", filter.buttonClip(Facet.SUBJECT));
  }

  @Test
  public void savedChoicesComeBackAfterTheActivityIsRecreated() {
    CatalogueFilter filter =
        CatalogueFilter.ALL.with(Facet.YEAR, "P1").with(Facet.TOPIC, "mathematics\ncounting");
    Map<String, String> state = filter.saved();
    assertEquals("mathematics", state.get("topicSubject"));
    CatalogueFilter restored = CatalogueFilter.restore(state::get);
    assertEquals("P1", restored.chosen(Facet.YEAR));
    assertEquals("mathematics\ncounting", restored.chosen(Facet.TOPIC));
    assertFalse(CatalogueFilter.restore(new HashMap<String, String>()::get).active());
  }

  private static Map<String, String> options(Facet facet, List<GameDefinition> games) {
    return CatalogueFilter.options(facet, games, GRADES);
  }

  private static List<GameDefinition> games() throws Exception {
    return List.of(game("compter-les-etoiles"), game("les-mots-de-meme-sens"));
  }

  private static GameDefinition game(String id) throws Exception {
    Path source = Path.of("..", "tests", "fixtures", "starter-catalogue", id + ".json");
    try (InputStream input = Files.newInputStream(source)) {
      return GameDefinition.load(input, RuntimeEnvironment.getApplication());
    }
  }
}
