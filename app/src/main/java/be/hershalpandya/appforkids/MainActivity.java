package be.hershalpandya.appforkids;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.LayerDrawable;
import android.graphics.drawable.RippleDrawable;
import android.graphics.drawable.StateListDrawable;
import android.os.Build;
import android.os.Bundle;
import android.text.InputType;
import android.util.Log;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageButton;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;
import androidx.core.graphics.Insets;
import androidx.core.util.Consumer;
import androidx.core.util.Function;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import org.json.JSONException;

public final class MainActivity extends Activity {
  private int paper, ink, primary, palePurple, paleGreen, starInk, edge;

  private void loadDesignColors() {
    paper = getColor(R.color.surface);
    ink = getColor(R.color.text_primary);
    primary = getColor(R.color.primary);
    palePurple = getColor(R.color.primary_light);
    paleGreen = getColor(R.color.instruction_surface);
    starInk = getColor(R.color.star_ink);
    edge = getColor(R.color.control_edge);
  }

  private enum Screen {
    CHOOSER,
    PARENTS,
    HOME,
    CATALOGUE,
    FILTERS,
    FILTER_YEAR,
    FILTER_SUBJECT,
    FILTER_TOPIC,
    INSTRUCTIONS,
    ROUND,
    COMPLETE;

    /** A screen of one game, from its instructions to its end. */
    boolean isGame() {
      return this == INSTRUCTIONS || this == ROUND || this == COMPLETE;
    }
  }

  private List<GameDefinition> games;
  private String previewMessage;
  private Screen screen = Screen.CATALOGUE;
  private String year;
  private String subject;
  private String topicSubject;
  private String topic;
  private GameDefinition game;
  private GameRound round;
  private MatchingRound matchingRound;
  private ScrollView scroll;
  private LocalData localData;
  private ReadAloudPlayer readAloud;
  private ReadAloudSpeakers speakers;
  private LocalData.Child selectedChild;

  /** Replaced by screenshot tests so the parent check asks a known question. */
  static Random parentQuestions = new Random();

  private ParentQuestion parentQuestion;

  @Override
  protected void onCreate(Bundle savedState) {
    super.onCreate(savedState);
    readAloud = new ReadAloudPlayer(getAssets());
    speakers =
        new ReadAloudSpeakers(readAloud, readAloudRing(), readAloudBand(), this::placeSpeaker);
    localData = new LocalData(getPreferences(MODE_PRIVATE));
    loadDesignColors();
    configureSystemBars();
    try {
      games = GameDefinition.loadCatalogue(getAssets());
    } catch (IOException | JSONException error) {
      Log.e("AppForKids", "Could not open the bundled catalogue", error);
      heading(page(Width.READING), "Les jeux ne sont pas disponibles.", 28);
      return;
    }

    loadWorksheetPreview();
    if (!BuildConfig.PREVIEW) {
      localData.loadChildren();
      screen = Screen.CHOOSER;
    }
    if (savedState != null) {
      if (BuildConfig.PREVIEW) {
        restoreScreen(savedState);
      } else if (getLastNonConfigurationInstance() != null) {
        String childId = savedState.getString("childId");
        for (LocalData.Child child : localData.children()) {
          if (child.id.equals(childId)) selectedChild = child;
        }
        if (!localData.profilesDamaged()
            && (selectedChild != null
                || Screen.CHOOSER.name().equals(savedState.getString("screen"))
                || Screen.PARENTS.name().equals(savedState.getString("screen")))) {
          restoreScreen(savedState);
        }
      }
    }
    render();
  }

  @Override
  public Object onRetainNonConfigurationInstance() {
    // A configuration change can resume the round, but a fresh process starts at the chooser.
    return Boolean.TRUE;
  }

  private void restoreScreen(Bundle state) {
    screen = Screen.valueOf(state.getString("screen", Screen.CATALOGUE.name()));
    year = state.getString("year");
    subject = state.getString("subject");
    topicSubject = state.getString("topicSubject");
    topic = state.getString("topic");
    if (screen == Screen.CHOOSER
        || screen == Screen.PARENTS
        || screen == Screen.HOME
        || screen == Screen.CATALOGUE
        || screen == Screen.FILTERS
        || screen == Screen.FILTER_YEAR
        || screen == Screen.FILTER_SUBJECT
        || screen == Screen.FILTER_TOPIC) {
      return;
    }

    String gameId = state.getString("game");
    for (GameDefinition entry : games) {
      if (entry.id.equals(gameId)) {
        game = entry;
        break;
      }
    }
    if (game == null) {
      screen = Screen.CATALOGUE;
      return;
    }
    if (screen == Screen.INSTRUCTIONS) {
      return;
    }

    // Older saved rounds predate revision metadata. Only resume their starter revision.
    String oldType =
        state.containsKey("matches")
            ? GameDefinition.Type.MATCHING.name()
            : GameDefinition.Type.TAP_TO_CHOOSE.name();
    if (game.revision != state.getInt("gameRevision", 1)
        || !game.type.name().equals(state.getString("gameType", oldType))) {
      screen = Screen.INSTRUCTIONS;
      return;
    }
    if (game.type == GameDefinition.Type.MATCHING) {
      matchingRound =
          MatchingRound.restore(
              game.pairs,
              state.getIntegerArrayList("matches"),
              state.getInt("selectedPair", MatchingRound.NO_SELECTION),
              state.getString("matchingFeedback"));
      if (matchingRound == null || (screen == Screen.COMPLETE && !matchingRound.isComplete())) {
        screen = Screen.INSTRUCTIONS;
      }
    } else {
      int question = state.getInt("question");
      if (question < 0 || question >= game.questions.size()) {
        screen = Screen.INSTRUCTIONS;
        return;
      }
      String feedback = state.getString("feedback", GameRound.Feedback.NONE.name());
      round = new GameRound(game, question, GameRound.Feedback.valueOf(feedback));
    }
  }

  @Override
  protected void onSaveInstanceState(Bundle state) {
    super.onSaveInstanceState(state);
    state.putString("screen", screen.name());
    if (selectedChild != null) state.putString("childId", selectedChild.id);
    state.putString("year", year);
    state.putString("subject", subject);
    state.putString("topicSubject", topicSubject);
    state.putString("topic", topic);
    if (game != null) {
      state.putString("game", game.id);
      state.putInt("gameRevision", game.revision);
      state.putString("gameType", game.type.name());
    }
    if (round != null) {
      state.putInt("question", round.questionIndex());
      state.putString("feedback", round.feedback().name());
    }
    if (matchingRound != null) {
      state.putIntegerArrayList("matches", matchingRound.matchedPairs());
      state.putInt("selectedPair", matchingRound.selected());
      state.putString("matchingFeedback", matchingRound.feedbackMessage());
    }
  }

  @Override
  @SuppressWarnings("deprecation")
  public void onBackPressed() {
    if (screen == Screen.CHOOSER || (BuildConfig.PREVIEW && screen == Screen.CATALOGUE)) {
      super.onBackPressed();
    } else if (screen == Screen.PARENTS) {
      show(Screen.CHOOSER);
    } else if (screen == Screen.FILTERS) {
      show(Screen.CATALOGUE);
    } else if (screen == Screen.FILTER_YEAR
        || screen == Screen.FILTER_SUBJECT
        || screen == Screen.FILTER_TOPIC) {
      show(Screen.FILTERS);
    } else if (screen == Screen.HOME || screen == Screen.CATALOGUE) {
      changeChild();
    } else {
      show(Screen.CATALOGUE);
    }
  }

  private void loadWorksheetPreview() {
    if (!BuildConfig.PREVIEW) {
      return;
    }

    previewMessage = "Aperçu du brouillon";
    File draft = getFileStreamPath("worksheet-draft.json");
    if (!draft.exists()) {
      return;
    }

    try (InputStream input = openFileInput(draft.getName())) {
      GameDefinition candidate = GameDefinition.load(input, getAssets());
      for (int index = 0; index < games.size(); index++) {
        if (games.get(index).id.equals(candidate.id)) {
          games.set(index, candidate);
          return;
        }
      }
      games.add(candidate);
    } catch (IOException | JSONException error) {
      previewMessage = "Impossible d’ouvrir le brouillon.";
    }
  }

  /**
   * Draws behind the system bars on every supported Android version, as Android 15 requires, so
   * each screen gets the same insets from {@link #page(Width)}.
   */
  private void configureSystemBars() {
    android.view.Window window = getWindow();
    WindowCompat.setDecorFitsSystemWindows(window, false);
    window.setStatusBarColor(Color.TRANSPARENT);
    // Dark navigation icons need Android 8 (API 26); before that, keep a dark bar for white icons.
    window.setNavigationBarColor(Build.VERSION.SDK_INT >= 26 ? Color.TRANSPARENT : ink);
    WindowInsetsControllerCompat bars =
        WindowCompat.getInsetsController(window, window.getDecorView());
    bars.setAppearanceLightStatusBars(true);
    bars.setAppearanceLightNavigationBars(true);
  }

  private void show(Screen next) {
    screen = next;
    render();
    if (next == Screen.INSTRUCTIONS) {
      playAutomatically(gameClip(game, "instructions"), game.instructions);
    }
  }

  private void playAutomatically(String key, String text) {
    if (localData.automaticAudioEnabled()) {
      readAloud.play(new ReadAloudPlayer.Clip(key, text));
    }
  }

  private void readAnswer(
      boolean correct, int itemIndex, String feedback, GamePresentation presentation) {
    if (hasApprovedClip(presentation, feedback)) {
      playAutomatically(presentation.clip(), feedback);
    } else if (correct) {
      playAutomatically("bravo", "Bravo\u202F!");
    } else {
      playAutomatically(gameClip(game, "retry-" + (itemIndex + 1)), feedback);
    }
  }

  private void render() {
    render(false);
  }

  private void render(boolean announceFeedback) {
    LinearLayout content = screen.isGame() ? page(Width.GAME) : page(Width.READING);
    // Only on the game list: during a game, a stray tap here would lose the round.
    if (!BuildConfig.PREVIEW
        && selectedChild != null
        && (screen == Screen.HOME || screen == Screen.CATALOGUE)) {
      body(content, "Pour " + selectedChild.name);
      speakers.add(
          button(
              content,
              "Changer d’enfant",
              20,
              false,
              R.drawable.symbol_change_child,
              this::changeChild),
          "change-child");
    }
    switch (screen) {
      case CHOOSER:
        speakers.add(heading(content, "Qui va jouer\u202F?", 42), "who-plays");
        body(
            content,
            "Les profils restent sur cet appareil. Effacer les données ou désinstaller"
                + " l’application les supprime. Les sauvegardes et transferts dépendent de"
                + " l’appareil.");
        if (localData.profilesDamaged()) {
          body(
              content,
              "Impossible de lire les profils. Ferme et rouvre l’application. Les données n’ont pas"
                  + " été remplacées.");
          button(
              content,
              "Effacer les profils endommagés",
              20,
              false,
              () ->
                  parentCheck(
                      () ->
                          new AlertDialog.Builder(this)
                              .setTitle("Effacer tous les profils\u202F?")
                              .setMessage(
                                  "Tous les profils et leur progression locale seront perdus.")
                              .setNegativeButton("Annuler", null)
                              .setPositiveButton(
                                  "Effacer",
                                  (d, w) -> {
                                    if (localData.eraseDamagedProfiles()) render();
                                  })
                              .show()));
          break;
        }
        if (!localData.resultsReadable()) recoveryButton(content);
        if (localData.children().isEmpty())
          speakers.add(
              body(content, "Demande à un parent d’ajouter un enfant."), "ask-parent-to-add-child");
        for (LocalData.Child child : localData.children()) {
          button(
              content,
              child.name,
              30,
              true,
              R.drawable.symbol_child,
              () -> {
                selectedChild = child;
                show(Screen.CATALOGUE);
              });
        }
        speakers.add(
            button(content, "Ajouter un enfant", 24, false, () -> parentCheck(this::addChild)),
            "add-child");
        speakers.add(parentsButton(content), "parents-area");
        break;
      case PARENTS:
        heading(content, "Espace parents", 38);
        Switch automaticAudio = new Switch(this);
        automaticAudio.setText(R.string.automatic_audio);
        automaticAudio.setTextSize(20);
        automaticAudio.setMinHeight(dp(48));
        automaticAudio.setSwitchPadding(dp(12));
        automaticAudio.setChecked(localData.automaticAudioEnabled());
        automaticAudio.setOnCheckedChangeListener(
            (button, enabled) -> localData.setAutomaticAudioEnabled(enabled));
        add(content, automaticAudio, 12);
        if (localData.children().isEmpty()) body(content, "Aucun profil enfant.");
        for (LocalData.Child child : localData.children()) {
          LinearLayout card = card(content, Color.WHITE);
          heading(card, child.name, 28);
          button(card, "Supprimer " + child.name, 20, false, () -> confirmDeletion(child));
          button(
              card,
              "Réinitialiser les résultats " + of(child.name),
              20,
              false,
              () -> confirmReset(child));
        }
        body(content, getString(R.string.symbols_credit));
        button(content, "Retour", 20, false, () -> show(Screen.CHOOSER));
        break;
      case HOME:

      case CATALOGUE:
        speakers.add(heading(content, "Les jeux", 38), "games");
        if (selectedChild != null) {
          if (!localData.resultsReadable()) recoveryButton(content);
        }
        speakers.add(
            button(
                content,
                "Filtres",
                20,
                false,
                R.drawable.symbol_filters,
                () -> show(Screen.FILTERS)),
            "filters");
        int count = 0;
        for (GameDefinition entry : games) {
          if (matchesFilters(entry)) {
            count++;
            LinearLayout card = card(content, Color.WHITE);
            speakers.add(
                button(
                    card,
                    entry.title,
                    26,
                    true,
                    gamePicture(entry),
                    () -> {
                      game = entry;
                      round = null;
                      matchingRound = null;
                      show(Screen.INSTRUCTIONS);
                    }),
                gameClip(entry, "title"));
            body(card, entry.year);
            body(card, entry.objective);
            body(card, entry.classificationLabel);
            showResult(card, entry);
          }
        }
        if (count == 0) {
          speakers.add(body(content, "Aucun jeu pour ce choix."), "no-games");
          speakers.add(
              button(
                  content,
                  "Effacer les filtres",
                  20,
                  false,
                  R.drawable.symbol_clear_filters,
                  this::clearFilters),
              "clear-filters");
        }
        break;
      case FILTERS:
      case FILTER_YEAR:
      case FILTER_SUBJECT:
      case FILTER_TOPIC:
        renderFilters(content);
        break;
      case INSTRUCTIONS:
        Panes instructions = panes(content, 3, 2);
        speakers.add(heading(instructions.start, game.title, 38), gameClip(game, "title"));
        LinearLayout example = card(instructions.start, paleGreen);
        speakers.add(body(example, game.instructions), gameClip(game, "instructions"));
        heading(example, game.workedExample, 28);
        speakers.add(
            button(instructions.end, "Jouer", 26, true, R.drawable.symbol_play, this::startRound),
            "play");
        catalogueButton(instructions.end);
        break;
      case ROUND:
        if (game.type == GameDefinition.Type.MATCHING) {
          new MatchingBoard(content);
        } else {
          renderRound(content, announceFeedback);
        }
        break;
      case COMPLETE:
        Panes complete = panes(content, 3, 2);
        speakers.add(heading(complete.start, "Partie terminée\u202F!", 42), "game-over");
        present(body(complete.start, game.completionMessage), game.completionPresentation);
        speakers.add(
            button(complete.end, "Rejouer", 26, true, R.drawable.symbol_replay, this::startRound),
            "replay");
        catalogueButton(complete.end);
        break;
    }
    speakers.refresh();
  }

  private void changeChild() {
    selectedChild = null;
    game = null;
    round = null;
    matchingRound = null;
    show(Screen.CHOOSER);
  }

  /**
   * A smaller control at the end of the chooser, set apart from the name buttons so a child does
   * not open it by mistake.
   */
  private Button parentsButton(LinearLayout content) {
    Button parents = makeButton("Espace parents", 18, false, () -> parentCheck(this::openParents));
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-2, -2);
    params.topMargin = dp(56);
    params.gravity = Gravity.END;
    content.addView(parents, params);
    return parents;
  }

  private void openParents() {
    show(Screen.PARENTS);
  }

  private LinearLayout dialogInput(EditText input, TextView error) {
    LinearLayout content = new LinearLayout(this);
    content.setOrientation(LinearLayout.VERTICAL);
    content.setPadding(dp(24), 0, dp(24), 0);
    content.addView(input, new LinearLayout.LayoutParams(-1, -2));
    error.setVisibility(View.GONE);
    input.addTextChangedListener(
        new android.text.TextWatcher() {
          @Override
          public void beforeTextChanged(CharSequence text, int start, int count, int after) {}

          @Override
          public void onTextChanged(CharSequence text, int start, int before, int count) {
            error.setVisibility(View.GONE);
          }

          @Override
          public void afterTextChanged(android.text.Editable text) {}
        });
    content.addView(error, new LinearLayout.LayoutParams(-1, -2));
    return content;
  }

  private void showDialogError(TextView error, String message) {
    error.setText(message);
    error.setVisibility(View.VISIBLE);
    error.announceForAccessibility(message);
  }

  /**
   * Opens a one-field dialog ready to type: field focused and keyboard up, near the top of the
   * screen so a docked or floating keyboard lower down cannot cover the field.
   */
  private void showForInput(AlertDialog dialog, EditText input) {
    android.view.Window window = dialog.getWindow();
    window.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_VISIBLE);
    window.setGravity(Gravity.TOP | Gravity.CENTER_HORIZONTAL);
    WindowManager.LayoutParams position = window.getAttributes();
    position.y = dp(24);
    window.setAttributes(position);
    input.requestFocus();
    dialog.show();
  }

  private void parentCheck(Runnable passed) {
    ParentQuestion question = ParentQuestion.next(parentQuestions, parentQuestion);
    parentQuestion = question;
    EditText answer = new EditText(this);
    answer.setInputType(InputType.TYPE_CLASS_NUMBER);
    TextView error = text("", 18, ink);
    AlertDialog dialog =
        new AlertDialog.Builder(this)
            .setTitle("Vérification pour les parents")
            .setMessage(question.text())
            .setView(dialogInput(answer, error))
            .setNegativeButton("Annuler", null)
            .setPositiveButton("Vérifier", null)
            .create();
    dialog.setOnShowListener(
        ignored ->
            dialog
                .getButton(AlertDialog.BUTTON_POSITIVE)
                .setOnClickListener(
                    v -> {
                      if (!answer.getText().toString().equals(String.valueOf(question.answer()))) {
                        // Clear first: editing the field hides the error message.
                        answer.setText("");
                        showDialogError(error, "Essaie encore.");
                        return;
                      }
                      dialog.dismiss();
                      passed.run();
                    }));
    showForInput(dialog, answer);
  }

  private void addChild() {
    EditText name = new EditText(this);
    name.setSingleLine(true);
    name.setHint("Prénom ou surnom");
    TextView error = text("", 18, ink);
    AlertDialog dialog =
        new AlertDialog.Builder(this)
            .setTitle("Ajouter un enfant")
            .setMessage("Un prénom ou surnom suffit.")
            .setView(dialogInput(name, error))
            .setNegativeButton("Annuler", null)
            .setPositiveButton("Ajouter", null)
            .create();
    dialog.setOnShowListener(
        ignored ->
            dialog
                .getButton(AlertDialog.BUTTON_POSITIVE)
                .setOnClickListener(
                    v -> {
                      LocalData.AddResult result = localData.addChild(name.getText().toString());
                      if (result == LocalData.AddResult.INVALID) {
                        showDialogError(error, "Saisis un nom de 1 à 40 caractères.");
                        return;
                      }
                      if (result == LocalData.AddResult.DUPLICATE) {
                        showDialogError(
                            error, "Ce nom existe déjà. Choisis un autre prénom ou surnom.");
                        return;
                      }
                      if (result == LocalData.AddResult.FAILED) {
                        showDialogError(error, "Enregistrement impossible. Réessaie.");
                        return;
                      }
                      dialog.dismiss();
                      render();
                    }));
    showForInput(dialog, name);
  }

  private void confirmDeletion(LocalData.Child child) {
    new AlertDialog.Builder(this)
        .setTitle("Supprimer " + child.name + "\u202F?")
        .setMessage(
            "Son profil et sa progression locale seront supprimés de cet appareil. Les autres"
                + " enfants et les jeux restent disponibles.")
        .setNegativeButton("Annuler", null)
        .setPositiveButton(
            "Supprimer",
            (dialog, which) -> {
              LocalData.DeleteResult result = localData.deleteChild(child);
              if (result == LocalData.DeleteResult.UNREADABLE) {
                new AlertDialog.Builder(this)
                    .setMessage("Impossible de lire les résultats. Réessaie.")
                    .setPositiveButton("OK", null)
                    .show();
                return;
              }
              if (result == LocalData.DeleteResult.FAILED) {
                new AlertDialog.Builder(this)
                    .setMessage("Suppression impossible. Réessaie.")
                    .setPositiveButton("OK", null)
                    .show();
                return;
              }
              render();
            })
        .show();
  }

  private void recoveryButton(LinearLayout content) {
    button(
        content,
        "Réparer les résultats endommagés",
        20,
        false,
        () -> parentCheck(this::confirmResultsRecovery));
  }

  private void confirmResultsRecovery() {
    LocalData.Recovery recovery = localData.prepareRecovery();
    String message =
        recovery.unreadable
            ? "Tous les résultats enregistrés seront perdus."
            : "Les résultats endommagés seront perdus. Les résultats lisibles seront conservés, y"
                + " compris ceux du même enfant.";
    new AlertDialog.Builder(this)
        .setTitle("Réparer les résultats\u202F?")
        .setMessage(message)
        .setNegativeButton("Annuler", null)
        .setPositiveButton(
            "Réparer",
            (dialog, which) -> {
              if (localData.recoverResults(recovery)) {
                render();
              } else {
                new AlertDialog.Builder(this)
                    .setMessage("Réparation impossible. Réessaie.")
                    .setPositiveButton("OK", null)
                    .show();
              }
            })
        .show();
  }

  private void showResult(LinearLayout card, GameDefinition entry) {
    if (selectedChild == null) return; // Worksheet preview has no profile or progress.
    LocalData.ResultStatus status = localData.resultStatus(selectedChild, entry.id, entry.revision);
    if (status == LocalData.ResultStatus.UNREADABLE)
      speakers.add(
          body(card, "Impossible de lire les résultats enregistrés."), "results-unreadable");
    else if (status == LocalData.ResultStatus.CURRENT)
      speakers.add(body(card, "★ Jeu terminé"), "game-done");
    else if (status == LocalData.ResultStatus.PREVIOUS)
      speakers.add(body(card, "★ Ancienne version terminée"), "game-previous-done");
  }

  private void finishRound() {
    if (selectedChild == null) {
      show(Screen.COMPLETE);
      return;
    }
    int count =
        game.type == GameDefinition.Type.MATCHING
            ? matchingRound.matchedCount()
            : round.questionCount();
    if (localData.finishRound(selectedChild, game.id, game.revision, count)) {
      show(Screen.COMPLETE);
      return;
    }
    new AlertDialog.Builder(this)
        .setMessage(
            "Impossible d’enregistrer le résultat. Retourne au catalogue pour réparer les résultats"
                + " avec un parent.")
        .setPositiveButton("OK", null)
        .show();
  }

  private void confirmReset(LocalData.Child child) {
    new AlertDialog.Builder(this)
        .setTitle("Réinitialiser les résultats " + of(child.name) + "\u202F?")
        .setMessage(
            "Tous ses résultats enregistrés seront effacés. Les autres enfants et les jeux restent"
                + " disponibles.")
        .setNegativeButton("Annuler", null)
        .setPositiveButton(
            "Réinitialiser",
            (dialog, which) -> {
              if (localData.resetResults(child)) {
                render();
                return;
              }
              new AlertDialog.Builder(this)
                  .setMessage("Réinitialisation impossible. Réessaie.")
                  .setPositiveButton("OK", null)
                  .show();
            })
        .show();
  }

  /** « de Bob » but « d’Alice »: French elides « de » before a vowel. */
  static String of(String name) {
    boolean vowel =
        !name.isEmpty()
            && "aàâäeéèêëiîïoôöuùûüyÿœæ".indexOf(Character.toLowerCase(name.charAt(0))) >= 0;
    return (vowel ? "d’" : "de ") + name;
  }

  private boolean matchesFilters(GameDefinition entry) {
    if (year != null && !year.equals(entry.year)) return false;
    boolean subjectMatch = subject == null;
    boolean topicMatch = topic == null;
    for (GameDefinition.Classification classification : entry.classifications) {
      if (classification.subject.equals(subject)) subjectMatch = true;
      if (classification.subject.equals(topicSubject) && classification.topics.contains(topic)) {
        topicMatch = true;
      }
    }
    return subjectMatch && topicMatch;
  }

  private void renderFilters(LinearLayout content) {
    Map<String, String> subjects = new LinkedHashMap<>();
    Map<String, String> topics = new LinkedHashMap<>();
    for (GameDefinition entry : games) {
      for (GameDefinition.Classification item : entry.classifications) {
        subjects.put(item.subject, item.subjectLabel);
        for (int i = 0; i < item.topics.size(); i++) {
          topics.put(item.subject + "\n" + item.topics.get(i), item.topicLabels.get(i));
        }
      }
    }

    switch (screen) {
      case FILTERS:
        speakers.add(heading(content, "Filtres", 38), "filters");
        speakers.add(
            button(
                content,
                "Année\u00A0: " + (year == null ? "Toutes" : year),
                22,
                false,
                R.drawable.symbol_year,
                () -> show(Screen.FILTER_YEAR)),
            "filter-year-" + clipPart(year));
        speakers.add(
            button(
                content,
                "Matière\u00A0: " + (subject == null ? "Toutes" : subjects.get(subject)),
                22,
                false,
                R.drawable.symbol_subject,
                () -> show(Screen.FILTER_SUBJECT)),
            "filter-subject-" + clipPart(subject));
        speakers.add(
            button(
                content,
                "Sujet\u00A0: "
                    + (topic == null ? "Tous" : topics.get(topicSubject + "\n" + topic)),
                22,
                false,
                R.drawable.symbol_topic,
                () -> show(Screen.FILTER_TOPIC)),
            "filter-topic-" + clipPart(topic == null ? null : topicSubject + "-" + topic));
        if (year != null || subject != null || topic != null) {
          speakers.add(
              button(
                  content,
                  "Effacer les filtres",
                  20,
                  false,
                  R.drawable.symbol_clear_filters,
                  this::clearFilters),
              "clear-filters");
        }
        catalogueButton(content);
        break;
      case FILTER_YEAR:
        speakers.add(heading(content, "Année", 38), "year");
        Map<String, String> years = new LinkedHashMap<>();
        years.put("P1", "P1");
        years.put("P3", "P3");
        filterChoices(
            content,
            new FilterChoice("Toutes les années", "all-years", R.drawable.symbol_year),
            years.keySet(),
            value ->
                new FilterChoice(
                    years.get(value), "year-" + clipPart(value), R.drawable.symbol_year),
            value -> year = value);
        break;
      case FILTER_SUBJECT:
        speakers.add(heading(content, "Matière", 38), "subject");
        filterChoices(
            content,
            new FilterChoice("Toutes les matières", "all-subjects", R.drawable.symbol_subject),
            subjects.keySet(),
            value ->
                new FilterChoice(
                    subjects.get(value), "subject-" + clipPart(value), subjectPicture(value)),
            value -> subject = value);
        break;
      case FILTER_TOPIC:
        speakers.add(heading(content, "Sujet", 38), "topic");
        filterChoices(
            content,
            new FilterChoice("Tous les sujets", "all-topics", R.drawable.symbol_topic),
            topics.keySet(),
            value ->
                new FilterChoice(
                    topics.get(value),
                    "topic-" + clipPart(value.replace('\n', '-')),
                    R.drawable.symbol_topic),
            value -> {
              String[] parts = value == null ? null : value.split("\n", 2);
              topicSubject = parts == null ? null : parts[0];
              topic = parts == null ? null : parts[1];
            });
        break;
      default:
        throw new IllegalStateException("Expected a filter screen");
    }
  }

  /** One button on a filter choice screen: its words, its clip and its symbol. */
  private record FilterChoice(String label, String clip, int symbol) {}

  /**
   * The part of a filter's clip key for a chosen value, such as {@code p1} or {@code all}. A
   * worksheet's new value gets a key with no approved clip, and so no 🔊, until it is recorded.
   */
  private static String clipPart(String value) {
    return value == null ? "all" : value.toLowerCase(Locale.ROOT);
  }

  private void filterChoices(
      LinearLayout content,
      FilterChoice all,
      Iterable<String> options,
      Function<String, FilterChoice> describe,
      Consumer<String> select) {
    choiceButton(content, all, () -> select.accept(null));
    for (String option : options) {
      choiceButton(content, describe.apply(option), () -> select.accept(option));
    }
    speakers.add(
        button(
            content,
            "Retour aux filtres",
            20,
            false,
            R.drawable.symbol_back,
            () -> show(Screen.FILTERS)),
        "back-to-filters");
  }

  private void choiceButton(LinearLayout content, FilterChoice choice, Runnable select) {
    speakers.add(
        button(
            content,
            choice.label(),
            22,
            false,
            choice.symbol(),
            () -> {
              select.run();
              show(Screen.CATALOGUE);
            }),
        choice.clip());
  }

  private void clearFilters() {
    year = null;
    subject = null;
    topicSubject = null;
    topic = null;
    show(Screen.CATALOGUE);
  }

  private void startRound() {
    if (game.type == GameDefinition.Type.MATCHING) {
      matchingRound = new MatchingRound(game.pairs);
    } else {
      round = new GameRound(game);
    }
    show(Screen.ROUND);
  }

  private void renderRound(LinearLayout content, boolean announceFeedback) {
    GameDefinition.Question question = round.question();
    // The objects to count on one side, the answers on the other, and the way out under the
    // objects, away from the answers.
    Panes panes = panes(content, 1, 1);
    LinearLayout task = panes.start;
    LinearLayout answers = panes.end;
    body(
        task,
        getString(R.string.question_progress, round.questionIndex() + 1, round.questionCount()));
    present(heading(task, question.prompt, 34), question.presentation("prompt"));
    LinearLayout visual = card(task, paleGreen);
    for (String row : question.visualRows) {
      TextView symbols = text(row, 38, starInk);
      symbols.setGravity(Gravity.CENTER);
      visual.addView(symbols);
    }

    if (!round.isAnswered()) {
      LinearLayout choices = new LinearLayout(this);
      boolean stacked = false;
      for (int i = 0; i < question.choices.size(); i++) {
        GamePresentation presentation = question.choicePresentation(i);
        if (presentation.symbol() != 0 || hasApprovedClip(presentation, question.choices.get(i))) {
          stacked = true;
          break;
        }
      }
      choices.setOrientation(stacked ? LinearLayout.VERTICAL : LinearLayout.HORIZONTAL);
      add(answers, choices, 14);
      for (int i = 0; i < question.choices.size(); i++) {
        String choice = question.choices.get(i);
        Button button =
            makeButton(
                choice,
                32,
                false,
                () -> {
                  round.answer(choice);
                  render(true);
                  readAnswer(
                      round.isAnswered(),
                      round.questionIndex(),
                      round.feedbackMessage(),
                      question.presentation(feedbackRole(round.isAnswered())));
                });
        if (stacked) {
          add(choices, button, i == 0 ? 0 : 24);
        } else {
          LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -2, 1);
          if (i > 0) params.setMarginStart(dp(24));
          choices.addView(button, params);
        }
        present(button, question.choicePresentation(i));
      }
    }

    renderFeedback(
        answers,
        round.feedbackMessage(),
        question.presentation(feedbackRole(round.isAnswered())),
        announceFeedback);
    if (round.isAnswered()) {
      boolean last = round.isLastQuestion();
      speakers.add(
          button(
              answers,
              last ? "Terminer" : "Suivant",
              26,
              true,
              last ? R.drawable.symbol_finish : R.drawable.symbol_next,
              () -> {
                if (round.advanceToNextQuestion()) show(Screen.ROUND);
                else finishRound();
              }),
          last ? "finish" : "next");
    }
    catalogueButton(task);
  }

  private final class MatchingBoard {
    private final TextView progress;
    private final TextView selection;
    private final LinearLayout feedbackCard;
    private final TextView feedback;
    private final Button finish;
    private final Button[] leftTiles = new Button[game.pairs.size()];
    private final Button[] rightTiles = new Button[game.pairs.size()];

    MatchingBoard(LinearLayout content) {
      // The words on one side; what the child chose, feedback and the way out on the other.
      Panes panes = panes(content, 2, 3);
      LinearLayout status = panes.start;
      heading(status, game.title, 34);
      progress = body(status, "");
      selection = body(status, "");
      // Read when it shows « Touche un mot à gauche. »; a chosen word has no clip.
      speakers.add(selection, "pick-left-word");

      LinearLayout board = new LinearLayout(MainActivity.this);
      board.setOrientation(LinearLayout.HORIZONTAL);
      // The French instructions refer to the physical left and right columns.
      board.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);
      add(panes.end, board, 6);
      LinearLayout left = column(board, "À gauche", 8);
      LinearLayout right = column(board, "À droite", 0);
      for (int i = 0; i < leftTiles.length; i++) {
        int leftIndex = i;
        GameDefinition.Pair leftPair = game.pairs.get(leftIndex);
        leftTiles[leftIndex] = makeButton(leftPair.left, 26, false, () -> select(leftIndex));
        add(left, leftTiles[leftIndex], 8);
        presentTile(leftTiles[leftIndex], leftPair.left, leftPair.presentation("left"));

        // Offset the answers so the halves of a pair start on different rows.
        int rightIndex = (i + 1) % rightTiles.length;
        GameDefinition.Pair rightPair = game.pairs.get(rightIndex);
        rightTiles[rightIndex] = makeButton(rightPair.right, 26, false, () -> match(rightIndex));
        add(right, rightTiles[rightIndex], 8);
        presentTile(rightTiles[rightIndex], rightPair.right, rightPair.presentation("right"));
      }
      keepWordsWhole(board);
      feedbackCard = card(status, palePurple);
      feedback = body(feedbackCard, "");
      speakers.add(
          feedback,
          () -> {
            String clip = matchingRound.feedbackPresentation().clip();
            return clip == null
                ? null
                : new ReadAloudPlayer.Clip(clip, feedback.getText().toString());
          });
      finish =
          withSymbol(
              makeButton("Terminer", 26, true, MainActivity.this::finishRound),
              R.drawable.symbol_finish);
      add(status, finish, 12);
      speakers.add(finish, "finish");
      catalogueButton(status);
      refresh();
    }

    /**
     * Shrinks every tile together, a step at a time, while a word would break across two lines («
     * commence-r » on a phone). It checks after every layout of the board, so the « ● » on a chosen
     * word is fitted too. The text stays at least 16sp.
     */
    private void keepWordsWhole(LinearLayout board) {
      List<Button> tiles = new ArrayList<>(List.of(leftTiles));
      tiles.addAll(List.of(rightTiles));
      board.addOnLayoutChangeListener(
          (view, left, top, right, bottom, oldLeft, oldTop, oldRight, oldBottom) -> {
            float size = tiles.get(0).getTextSize() / getResources().getDisplayMetrics().density;
            boolean split = false;
            for (Button tile : tiles) split |= splitsWord(tile);
            if (split && size > 16 * getResources().getConfiguration().fontScale) {
              // After this layout pass: changing the size asks for another one.
              board.post(
                  () -> {
                    for (Button tile : tiles)
                      tile.setTextSize(TypedValue.COMPLEX_UNIT_DIP, size - 2);
                  });
            }
          });
    }

    private LinearLayout column(LinearLayout board, String label, int endMargin) {
      LinearLayout column = new LinearLayout(MainActivity.this);
      column.setOrientation(LinearLayout.VERTICAL);
      LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -2, 1);
      params.setMarginEnd(dp(endMargin));
      board.addView(column, params);
      heading(column, label, 20);
      return column;
    }

    private void select(int index) {
      matchingRound.select(index);
      refresh();
      selection.announceForAccessibility(selection.getText());
    }

    private void match(int index) {
      boolean hadKeyboardFocus = rightTiles[index].hasFocus();
      int selected = matchingRound.selected();
      if (!matchingRound.match(index)) return;
      boolean correct = matchingRound.isMatched(index);
      refresh();
      if (hadKeyboardFocus && correct) {
        moveKeyboardFocus();
      }
      feedback.announceForAccessibility(feedback.getText());
      readAnswer(
          correct, selected, matchingRound.feedbackMessage(), matchingRound.feedbackPresentation());
    }

    private void moveKeyboardFocus() {
      if (matchingRound.isComplete()) {
        finish.requestFocus();
        return;
      }
      for (Button tile : leftTiles) {
        if (tile.isEnabled() && tile.requestFocus()) {
          return;
        }
      }
    }

    private void refresh() {
      int selected = matchingRound.selected();
      boolean complete = matchingRound.isComplete();
      progress.setText(
          getString(R.string.pair_progress, matchingRound.matchedCount(), leftTiles.length));
      selection.setText(
          selected == MatchingRound.NO_SELECTION
              ? "Touche un mot à gauche."
              : getString(R.string.chosen_word, game.pairs.get(selected).left));
      selection.setVisibility(complete ? View.GONE : View.VISIBLE);
      for (int i = 0; i < leftTiles.length; i++) {
        boolean matched = matchingRound.isMatched(i);
        refreshTile(leftTiles[i], game.pairs.get(i).left, matched, i == selected, true);
        refreshTile(
            rightTiles[i],
            game.pairs.get(i).right,
            matched,
            false,
            selected != MatchingRound.NO_SELECTION);
      }
      String message = matchingRound.feedbackMessage();
      feedback.setText(message);
      setSymbol(feedback, matchingRound.feedbackPresentation().symbol());
      feedbackCard.setVisibility(message == null ? View.GONE : View.VISIBLE);
      finish.setVisibility(complete ? View.VISIBLE : View.GONE);
      speakers.refresh();
    }

    private void refreshTile(
        Button tile, String label, boolean matched, boolean selected, boolean available) {
      tile.setEnabled(available && !matched);
      tile.setFocusable(available && !matched);
      if (tile.isSelected() != selected) {
        tile.setSelected(selected);
        styleButton(tile, selected);
        // A shape as well as the colour shows the chosen word. Its accessible name stays the word,
        // and the selected state carries the choice.
        tile.setText(selected ? "● " + label : label);
        tile.setContentDescription(selected ? label : null);
      }
      if (matched && tile.getContentDescription() == null) {
        tile.setText("✓ " + label);
        tile.setContentDescription(getString(R.string.matched_word, label));
      }
    }
  }

  private static String feedbackRole(boolean correct) {
    return correct ? "correctFeedback" : "retryFeedback";
  }

  private boolean hasApprovedClip(GamePresentation presentation, String text) {
    return presentation.clip() != null
        && readAloud.canPlay(List.of(new ReadAloudPlayer.Clip(presentation.clip(), text)));
  }

  private void present(TextView text, GamePresentation presentation) {
    if (presentation.symbol() != 0) setSymbol(text, presentation.symbol());
    if (presentation.clip() != null) speakers.add(text, presentation.clip());
  }

  private void presentTile(Button tile, String label, GamePresentation presentation) {
    if (presentation.symbol() != 0) setSymbol(tile, presentation.symbol());
    if (presentation.clip() != null) {
      ReadAloudPlayer.Clip clip = new ReadAloudPlayer.Clip(presentation.clip(), label);
      speakers.add(
          tile,
          () -> clip,
          (text, play) ->
              placeSpeaker(text, play, getResources().getConfiguration().screenWidthDp < 900));
    }
  }

  private static boolean splitsWord(TextView view) {
    android.text.Layout layout = view.getLayout();
    if (layout == null) return false;
    CharSequence text = layout.getText();
    for (int line = 0; line < layout.getLineCount() - 1; line++) {
      int end = layout.getLineEnd(line);
      if (Character.isLetter(text.charAt(end - 1)) && Character.isLetter(text.charAt(end))) {
        return true;
      }
    }
    return false;
  }

  private void renderFeedback(
      LinearLayout content,
      String message,
      GamePresentation presentation,
      boolean announceFeedback) {
    if (message != null) {
      present(body(card(content, palePurple), message), presentation);
      if (announceFeedback) {
        scroll.announceForAccessibility(message);
      }
    }
  }

  /** The way out of a game, set well apart from the answers above it (R5). */
  private void catalogueButton(LinearLayout content) {
    Button back = makeButton("Retour au catalogue", 20, false, () -> show(Screen.CATALOGUE));
    add(content, withSymbol(back, R.drawable.symbol_back), 40);
    speakers.add(back, "back-to-catalogue");
  }

  /**
   * The picture on a game card (R9): its first subject's symbol, or a puzzle piece for a new
   * subject or an unclassified worksheet draft.
   */
  private static int gamePicture(GameDefinition entry) {
    if (entry.classifications.isEmpty()) return R.drawable.symbol_game;
    return subjectPicture(entry.classifications.get(0).subject);
  }

  /** A subject's own picture, or the puzzle piece for a subject without one. */
  private static int subjectPicture(String subject) {
    switch (subject) {
      case "mathematics":
        return R.drawable.symbol_mathematics;
      case "french":
        return R.drawable.symbol_french;
      default:
        return R.drawable.symbol_game;
    }
  }

  /**
   * A landscape tablet is wide but short, so game screens there use the width: {@link #panes} puts
   * the task and the answers side by side instead of under each other.
   */
  private boolean wideScreen() {
    return getResources().getConfiguration().screenWidthDp >= 840;
  }

  /**
   * Two columns side by side on a wide screen. Elsewhere both are {@code content}, so views added
   * in reading order stay in that order in one column.
   */
  /** Where a game screen puts its views: side by side on a wide screen, else one column. */
  private static final class Panes {
    final LinearLayout start;
    final LinearLayout end;

    Panes(LinearLayout start, LinearLayout end) {
      this.start = start;
      this.end = end;
    }
  }

  private Panes panes(LinearLayout content, float startWeight, float endWeight) {
    if (!wideScreen()) return new Panes(content, content);
    LinearLayout row = new LinearLayout(this);
    row.setOrientation(LinearLayout.HORIZONTAL);
    row.setBaselineAligned(false);
    add(content, row, 0);
    return new Panes(pane(row, startWeight, 40), pane(row, endWeight, 0));
  }

  private LinearLayout pane(LinearLayout row, float weight, int endMargin) {
    LinearLayout pane = new LinearLayout(this);
    pane.setOrientation(LinearLayout.VERTICAL);
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -2, weight);
    params.setMarginEnd(dp(endMargin));
    row.addView(pane, params);
    return pane;
  }

  /** How wide a page may grow: a readable column, or the full tablet width for a game. */
  private enum Width {
    READING,
    GAME
  }

  @Override
  protected void onPause() {
    readAloud.stop();
    super.onPause();
  }

  /**
   * Any tap stops the read-aloud, so a control's action never overlaps the audio. A 🔊 then starts
   * its own clip when the tap ends.
   */
  @Override
  public boolean dispatchTouchEvent(MotionEvent event) {
    if (event.getActionMasked() == MotionEvent.ACTION_DOWN) readAloud.stop();
    return super.dispatchTouchEvent(event);
  }

  /** The ring over the step being read: thicker than the focus ring and in another colour. */
  private Drawable readAloudRing() {
    GradientDrawable ring = new GradientDrawable();
    ring.setColor(Color.TRANSPARENT);
    ring.setCornerRadius(dp(18));
    ring.setStroke(dp(6), getColor(R.color.star_ink));
    return ring;
  }

  /**
   * The mark over plain text being read: a light highlighter tint the words stay readable under,
   * and a solid underline in the ring's colour so the mark stands out from the page.
   */
  private Drawable readAloudBand() {
    GradientDrawable tint = new GradientDrawable();
    tint.setColor(getColor(R.color.read_aloud_band));
    tint.setCornerRadius(dp(8));
    GradientDrawable underline = new GradientDrawable();
    underline.setColor(getColor(R.color.star_ink));
    underline.setCornerRadius(dp(2));
    LayerDrawable band = new LayerDrawable(new Drawable[] {tint, underline});
    band.setLayerGravity(1, Gravity.BOTTOM | Gravity.FILL_HORIZONTAL);
    band.setLayerHeight(1, dp(4));
    return band;
  }

  /** A game's own clip key, such as {@code game-compter-les-etoiles-title}. */
  private static String gameClip(GameDefinition entry, String part) {
    return "game-" + entry.id + "-" + part;
  }

  /**
   * Puts a 🔊 after {@code text} on its row, outside it, so tapping 🔊 never presses a button
   * (#75). The row takes the text's place and margins.
   */
  private View placeSpeaker(TextView text, Runnable play) {
    return placeSpeaker(text, play, false);
  }

  private View placeSpeaker(TextView text, Runnable play, boolean stack) {
    LinearLayout parent = (LinearLayout) text.getParent();
    int index = parent.indexOfChild(text);
    LinearLayout.LayoutParams params = (LinearLayout.LayoutParams) text.getLayoutParams();
    // A full-width button keeps the rest of the row. Plain text keeps its own width, so the 🔊
    // sits just after the words, and a longer text wraps before the 🔊.
    boolean fullWidth =
        text instanceof Button && params.width == LinearLayout.LayoutParams.MATCH_PARENT;
    parent.removeViewAt(index);
    LinearLayout row = new LinearLayout(this);
    row.setOrientation(stack ? LinearLayout.VERTICAL : LinearLayout.HORIZONTAL);
    row.setGravity(stack ? Gravity.CENTER_HORIZONTAL : Gravity.CENTER_VERTICAL);
    row.setBaselineAligned(false);
    if (stack) {
      // Keep the full column for the word and its symbol on narrow matching boards.
      row.addView(text, new LinearLayout.LayoutParams(-1, -2));
    } else {
      row.addView(text, new LinearLayout.LayoutParams(fullWidth ? 0 : -2, -2, 1));
    }
    ImageButton speaker = new ImageButton(this);
    speaker.setImageResource(R.drawable.symbol_listen);
    speaker.setScaleType(ImageView.ScaleType.FIT_CENTER);
    speaker.setPadding(dp(8), dp(8), dp(8), dp(8));
    GradientDrawable edge = rounded(palePurple, 18);
    edge.setStroke(dp(2), primary);
    speaker.setBackground(new RippleDrawable(ColorStateList.valueOf(0x335630a5), edge, null));
    speaker.setOnClickListener(view -> play.run());
    LinearLayout.LayoutParams speakerParams = new LinearLayout.LayoutParams(dp(64), dp(64));
    if (stack) speakerParams.topMargin = dp(8);
    else speakerParams.setMarginStart(dp(16));
    row.addView(speaker, speakerParams);
    LinearLayout.LayoutParams rowParams = new LinearLayout.LayoutParams(params);
    if (!fullWidth) rowParams.width = LinearLayout.LayoutParams.WRAP_CONTENT;
    parent.addView(row, index, rowParams);
    return speaker;
  }

  private LinearLayout page(Width allowed) {
    speakers.clear();
    scroll = new ScrollView(this);
    scroll.setBackgroundColor(paper);
    scroll.setFillViewport(true);
    ViewCompat.setOnApplyWindowInsetsListener(
        scroll,
        (view, insets) -> {
          Insets safeArea =
              insets.getInsets(
                  WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout());
          view.setPadding(safeArea.left, safeArea.top, safeArea.right, safeArea.bottom);
          return insets;
        });

    FrameLayout frame = new FrameLayout(this);
    scroll.addView(frame, new ScrollView.LayoutParams(-1, -2));
    LinearLayout content = new LinearLayout(this);
    content.setOrientation(LinearLayout.VERTICAL);
    content.setPadding(dp(20), dp(24), dp(20), dp(24));
    int width =
        Math.min(
            getResources().getConfiguration().screenWidthDp,
            allowed == Width.GAME && wideScreen() ? 1200 : 720);
    frame.addView(content, new FrameLayout.LayoutParams(dp(width), -2, Gravity.CENTER_HORIZONTAL));
    setContentView(scroll);
    ImageView landscape = new ImageView(this);
    landscape.setImageResource(R.drawable.petits_pas_landscape);
    landscape.setScaleType(ImageView.ScaleType.FIT_CENTER);
    landscape.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
    content.addView(landscape, new LinearLayout.LayoutParams(-1, dp(56)));
    TextView identity = text(getString(R.string.app_name), 20, primary);
    identity.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
    add(content, identity, 4);
    if (BuildConfig.PREVIEW) {
      body(content, previewMessage);
    }
    return content;
  }

  private LinearLayout card(LinearLayout parent, int color) {
    LinearLayout card = new LinearLayout(this);
    card.setOrientation(LinearLayout.VERTICAL);
    GradientDrawable background = rounded(color, 24);
    background.setStroke(dp(2), edge);
    card.setBackground(background);
    card.setPadding(dp(18), dp(12), dp(18), dp(14));
    add(parent, card, 14);
    return card;
  }

  private TextView heading(LinearLayout parent, String label, int size) {
    TextView heading = text(label, size, ink);
    heading.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
    if (Build.VERSION.SDK_INT >= 28) {
      heading.setAccessibilityHeading(true);
    }
    add(parent, heading, 6);
    return heading;
  }

  private TextView body(LinearLayout parent, String label) {
    TextView body = text(label, 22, ink);
    add(parent, body, 4);
    return body;
  }

  private TextView text(String label, int size, int color) {
    TextView view = new TextView(this);
    view.setText(label);
    view.setTextSize(size);
    view.setTextColor(color);
    return view;
  }

  private Button button(
      LinearLayout parent, String label, int size, boolean main, Runnable action) {
    Button button = makeButton(label, size, main, action);
    add(parent, button, 12);
    return button;
  }

  private Button button(
      LinearLayout parent, String label, int size, boolean main, int symbol, Runnable action) {
    Button button = withSymbol(makeButton(label, size, main, action), symbol);
    add(parent, button, 12);
    return button;
  }

  /**
   * Puts an OpenMoji symbol at the start of a control, on a white disc so it stands out on both
   * button colours (R6). The symbol is decorative: the French words stay, and they remain the
   * accessible name.
   */
  private Button withSymbol(Button button, int symbol) {
    setSymbol(button, symbol);
    return button;
  }

  private void setSymbol(TextView text, int symbol) {
    if (symbol == 0) {
      if (text.getCompoundDrawablesRelative()[0] != null) {
        text.setCompoundDrawablesRelative(null, null, null, null);
        text.setCompoundDrawablePadding(0);
      }
      return;
    }
    GradientDrawable disc = new GradientDrawable();
    disc.setShape(GradientDrawable.OVAL);
    disc.setColor(Color.WHITE);
    LayerDrawable badge = new LayerDrawable(new Drawable[] {disc, getDrawable(symbol)});
    badge.setLayerInset(1, dp(2), dp(2), dp(2), dp(2));
    badge.setBounds(0, 0, dp(48), dp(48));
    text.setCompoundDrawablesRelative(badge, null, null, null);
    text.setCompoundDrawablePadding(dp(10));
  }

  private Button makeButton(String label, int size, boolean main, Runnable action) {
    Button button = new Button(this);
    button.setText(label);
    button.setTextSize(size);
    button.setAllCaps(false);
    button.setMinHeight(dp(64));
    button.setPadding(dp(10), dp(8), dp(10), dp(8));
    styleButton(button, main);
    button.setOnClickListener(view -> action.run());
    return button;
  }

  private void styleButton(Button button, boolean main) {
    button.setTextColor(
        new ColorStateList(
            new int[][] {new int[] {-android.R.attr.state_enabled}, new int[] {}},
            new int[] {ink, main ? Color.WHITE : primary}));
    int ripple = main ? 0x55ffffff : 0x335630a5;
    StateListDrawable states = new StateListDrawable();
    GradientDrawable disabled = rounded(0xffe2e5eb, 18);
    disabled.setStroke(dp(2), 0xff737c8f);
    states.addState(new int[] {-android.R.attr.state_enabled}, disabled);
    // Every enabled button shows its edge at 3:1 or more against the page: the main colour
    // itself, or a purple outline. Keyboard focus adds a thicker dark ring.
    GradientDrawable focused = rounded(main ? primary : palePurple, 18);
    focused.setStroke(dp(4), ink);
    states.addState(new int[] {android.R.attr.state_focused}, focused);
    GradientDrawable normal = rounded(main ? primary : palePurple, 18);
    if (!main) normal.setStroke(dp(2), primary);
    states.addState(new int[] {}, normal);
    button.setBackground(new RippleDrawable(ColorStateList.valueOf(ripple), states, null));
  }

  private GradientDrawable rounded(int color, int radius) {
    GradientDrawable shape = new GradientDrawable();
    shape.setColor(color);
    shape.setCornerRadius(dp(radius));
    return shape;
  }

  private void add(LinearLayout parent, View child, int topMargin) {
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
    params.topMargin = dp(topMargin);
    parent.addView(child, params);
  }

  private int dp(int value) {
    return Math.round(value * getResources().getDisplayMetrics().density);
  }
}
