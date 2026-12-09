package be.hershalpandya.appforkids;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.res.ColorStateList;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.LayerDrawable;
import android.graphics.drawable.RippleDrawable;
import android.graphics.drawable.StateListDrawable;
import android.os.Build;
import android.os.Bundle;
import android.os.SystemClock;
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
import androidx.core.util.Function;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import be.hershalpandya.appforkids.CatalogueFilter.Facet;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import org.json.JSONException;

public final class MainActivity extends Activity {

  /**
   * From the third school year (P3, Leerjaar 3, Class 3) a game's 🔊 buttons wait a moment, so the
   * child tries reading first. Every app lists its grades from the first year, so this is index 2.
   */
  private static final int FIRST_READ_FIRST_GRADE = 2;

  /** The look the parent chose, and its colours ({@link Look}). */
  private Look look;

  private Look.Palette c;
  private Pictures pictures;

  /** The current page's own column: words added straight to it sit on the backdrop. */
  private LinearLayout pageRoot;

  private void loadDesign() {
    look = localData.look();
    c = look.colors;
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
  private CatalogueFilter filter = CatalogueFilter.ALL;
  private GameDefinition game;
  private GameRound round;
  private MatchingRound matchingRound;
  private final PlayTimer timer = new PlayTimer();
  private ScrollView scroll;
  private LocalData localData;
  private ReadAloudPlayer readAloud;
  private ReadAloudSpeakers speakers;
  private LocalData.Child selectedChild;

  /** Replaced by screenshot tests so the parent check asks a known question. */
  static Random parentQuestions = new Random();

  private ParentQuestion parentQuestion;

  @Override
  // Language splitting is disabled in the bundle: the profile's locale is always installed.
  @SuppressLint("AppBundleLocaleChanges")
  protected void attachBaseContext(Context base) {
    Locale locale = Locale.forLanguageTag(AppProfile.LOCALE);
    Configuration configuration = new Configuration(base.getResources().getConfiguration());
    configuration.setLocale(locale);
    super.attachBaseContext(base.createConfigurationContext(configuration));
  }

  @Override
  protected void onCreate(Bundle savedState) {
    super.onCreate(savedState);
    readAloud = new ReadAloudPlayer(getAssets());
    speakers =
        new ReadAloudSpeakers(
            readAloud, readAloudRing(), readAloudBand(), this::placeSpeaker, dp(4));
    localData = new LocalData(getPreferences(MODE_PRIVATE));
    pictures = new Pictures(getAssets());
    // The preview has no parents' area: scripts/preview-worksheet.sh --look picks the look.
    String askedLook = getIntent().getStringExtra("look");
    if (BuildConfig.PREVIEW && askedLook != null) localData.setLook(Look.named(askedLook));
    loadDesign();
    configureSystemBars();
    try {
      games = GameDefinition.loadCatalogue(this);
    } catch (IOException | JSONException error) {
      Log.e("AppForKids", "Could not open the bundled catalogue", error);
      heading(page(Width.READING), getString(R.string.games_unavailable), 28);
      return;
    }

    loadWorksheetPreview();
    if (!BuildConfig.PREVIEW) {
      localData.loadChildren();
      localData.dropStaleProgress(currentRevisions());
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
    resumeTimer();
    startSpeakerScreen();
    render();
  }

  /** After a rotation the round comes back from its saved place, so the time does too. */
  private void resumeTimer() {
    ExerciseProgress saved =
        selectedChild != null && game != null ? localData.progress(selectedChild, game.id) : null;
    timer.reset(saved != null && saved.revision == game.revision ? saved.seconds : 0);
  }

  /** An approved clay picture, centred and whole; nothing if the APK lacks it. */
  private void picture(LinearLayout parent, GameDefinition.GamePicture picture, int heightDp) {
    android.graphics.Bitmap bitmap = pictures.get(picture.path());
    if (bitmap == null) return;
    ImageView view = new ImageView(this);
    view.setImageBitmap(bitmap);
    view.setScaleType(ImageView.ScaleType.FIT_CENTER);
    view.setContentDescription(picture.description());
    parent.addView(
        view, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(heightDp)));
  }

  private static List<Integer> orderOrNone(ArrayList<Integer> order) {
    return order == null ? List.of() : order;
  }

  private Map<String, Integer> currentRevisions() {
    Map<String, Integer> revisions = new HashMap<>();
    for (GameDefinition entry : games) revisions.put(entry.id, entry.revision);
    return revisions;
  }

  @Override
  public Object onRetainNonConfigurationInstance() {
    // A configuration change can resume the round, but a fresh process starts at the chooser.
    return Boolean.TRUE;
  }

  private void restoreScreen(Bundle state) {
    screen = Screen.valueOf(state.getString("screen", Screen.CATALOGUE.name()));
    filter = CatalogueFilter.restore(state::getString);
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
              game.pairsFor(state.getInt("variant", 0)),
              state.getIntegerArrayList("matches"),
              state.getIntegerArrayList("attempts"),
              state.getInt("selectedPair", MatchingRound.NO_SELECTION),
              state.getString("matchingFeedback"),
              state.getInt("variant", 0));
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
      // Every build that scores first tries saves the attempts; without them, start over.
      ArrayList<Integer> attempts = state.getIntegerArrayList("attempts");
      if (attempts == null) {
        screen = Screen.INSTRUCTIONS;
        return;
      }
      round =
          GameRound.restore(
              game,
              ExerciseProgress.questions(
                  game.revision,
                  question,
                  GameRound.Feedback.valueOf(feedback),
                  attempts,
                  orderOrNone(state.getIntegerArrayList("order")),
                  orderOrNone(state.getIntegerArrayList("variants"))));
      if (round == null) screen = Screen.INSTRUCTIONS;
    }
  }

  @Override
  protected void onSaveInstanceState(Bundle state) {
    super.onSaveInstanceState(state);
    state.putString("screen", screen.name());
    if (selectedChild != null) state.putString("childId", selectedChild.id);
    for (Map.Entry<String, String> choice : filter.saved().entrySet()) {
      state.putString(choice.getKey(), choice.getValue());
    }
    if (game != null) {
      state.putString("game", game.id);
      state.putInt("gameRevision", game.revision);
      state.putString("gameType", game.type.name());
    }
    if (round != null) {
      state.putInt("question", round.questionIndex());
      state.putString("feedback", round.feedback().name());
      state.putIntegerArrayList("attempts", new ArrayList<>(round.attemptCounts()));
      state.putIntegerArrayList("order", new ArrayList<>(round.order()));
      state.putIntegerArrayList("variants", new ArrayList<>(round.variants()));
    }
    if (matchingRound != null) {
      state.putIntegerArrayList("matches", matchingRound.matchedPairs());
      state.putIntegerArrayList("attempts", matchingRound.attemptCounts());
      state.putInt("selectedPair", matchingRound.selected());
      state.putInt("variant", matchingRound.variant());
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

    previewMessage = getString(R.string.preview_draft);
    String token = getIntent().getStringExtra("worksheetPreviewToken");
    if (token != null && !token.matches("[a-zA-Z0-9]{6,32}")) {
      previewMessage = getString(R.string.preview_draft_failed);
      return;
    }
    String filename = token == null ? "worksheet-draft.json" : "worksheet-draft-" + token + ".json";
    File draft = getFileStreamPath(filename);
    if (!draft.exists()) {
      return;
    }

    try (InputStream input = openFileInput(draft.getName())) {
      GameDefinition candidate = GameDefinition.load(input, this);
      if (token != null) {
        try (java.io.FileOutputStream acknowledgment =
            openFileOutput("worksheet-loaded-" + token, MODE_PRIVATE)) {
          acknowledgment.write(1);
        }
      }
      for (int index = 0; index < games.size(); index++) {
        if (games.get(index).id.equals(candidate.id)) {
          games.set(index, candidate);
          return;
        }
      }
      games.add(candidate);
    } catch (IOException | JSONException error) {
      previewMessage = getString(R.string.preview_draft_failed);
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
    window.setNavigationBarColor(Build.VERSION.SDK_INT >= 26 ? Color.TRANSPARENT : c.ink());
    WindowInsetsControllerCompat bars =
        WindowCompat.getInsetsController(window, window.getDecorView());
    // Dark icons on a light backdrop, light icons on the night sky.
    boolean lightBackdrop =
        Look.contrast(c.page(), Color.BLACK) > Look.contrast(c.page(), Color.WHITE);
    bars.setAppearanceLightStatusBars(lightBackdrop);
    bars.setAppearanceLightNavigationBars(lightBackdrop);
  }

  private void startSpeakerScreen() {
    speakers.startScreen(readFirst());
  }

  /**
   * P3 and later games ask the child to read first: each 🔊 waits before it can be tapped, and
   * nothing is read by itself (#124, #191).
   */
  private boolean readFirst() {
    return screen.isGame()
        && game != null
        && GameDefinition.gradeIndex(game.year) >= FIRST_READ_FIRST_GRADE;
  }

  private void show(Screen next) {
    // Leaving a game for the catalogue keeps the seconds played since the last answer.
    boolean leavingRound =
        screen == Screen.ROUND
            && next != Screen.ROUND
            && timer.running()
            && (round != null || matchingRound != null);
    screen = next;
    if (next == Screen.ROUND) timer.start(SystemClock.elapsedRealtime());
    else timer.stop(SystemClock.elapsedRealtime());
    if (leavingRound) saveProgress();
    startSpeakerScreen();
    render();
    if (next == Screen.INSTRUCTIONS) {
      playAutomatically(gameClip(game, "instructions"), game.instructions);
    }
  }

  private void playAutomatically(String key, String text) {
    if (localData.automaticAudioEnabled() && !readFirst()) {
      readAloud.play(new ReadAloudPlayer.Clip(key, text));
    }
  }

  /**
   * Reads a retry hint aloud by itself, so a child who is stuck hears what to try. A right answer
   * stays quiet (the parent, 29 November 2026): its words are on screen and its \uD83D\uDD0A still
   * reads them.
   */
  private void readAnswer(
      boolean correct, int itemIndex, String feedback, GamePresentation presentation) {
    if (correct) return;
    if (hasApprovedClip(presentation, feedback)) {
      playAutomatically(presentation.clip(), feedback);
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
      body(content, getString(R.string.playing_for, selectedChild.name));
      speakers.add(
          button(
              content,
              getString(R.string.change_child),
              20,
              false,
              R.drawable.symbol_change_child,
              this::changeChild),
          "change-child");
    }
    switch (screen) {
      case CHOOSER:
        speakers.add(heading(content, getString(R.string.who_plays), 42), "who-plays");
        body(content, getString(R.string.profiles_on_device));
        if (localData.profilesDamaged()) {
          body(content, getString(R.string.profiles_unreadable));
          button(
              content,
              getString(R.string.erase_damaged_profiles),
              20,
              false,
              () ->
                  parentCheck(
                      () ->
                          new AlertDialog.Builder(this)
                              .setTitle(getString(R.string.erase_all_profiles_title))
                              .setMessage(getString(R.string.erase_all_profiles_message))
                              .setNegativeButton(R.string.cancel, null)
                              .setPositiveButton(
                                  R.string.erase,
                                  (d, w) -> {
                                    if (localData.eraseDamagedProfiles()) render();
                                  })
                              .show()));
          break;
        }
        if (!localData.resultsReadable() || !localData.progressReadable()) recoveryButton(content);
        if (localData.children().isEmpty())
          speakers.add(
              body(content, getString(R.string.ask_parent_to_add_child)),
              "ask-parent-to-add-child");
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
            button(
                content,
                getString(R.string.add_child),
                24,
                false,
                () -> parentCheck(this::addChild)),
            "add-child");
        speakers.add(parentsButton(content), "parents-area");
        break;
      case PARENTS:
        heading(content, getString(R.string.parents_area), 38);
        Switch automaticAudio = new Switch(this);
        automaticAudio.setText(R.string.automatic_audio);
        automaticAudio.setTextSize(20);
        automaticAudio.setMinHeight(dp(48));
        automaticAudio.setSwitchPadding(dp(12));
        automaticAudio.setChecked(localData.automaticAudioEnabled());
        automaticAudio.setOnCheckedChangeListener(
            (button, enabled) -> localData.setAutomaticAudioEnabled(enabled));
        add(content, automaticAudio, 12);
        heading(content, getString(R.string.appearance), 28);
        for (Look choice : Look.values()) {
          boolean chosen = choice == look;
          Button lookButton =
              button(
                  content,
                  chosen ? "● " + getString(choice.label) : getString(choice.label),
                  22,
                  chosen,
                  () -> {
                    localData.setLook(choice);
                    loadDesign();
                    configureSystemBars();
                    render();
                  });
          lookButton.setSelected(chosen);
          if (chosen)
            lookButton.setContentDescription(
                getString(R.string.look_chosen, getString(choice.label)));
        }
        if (localData.children().isEmpty()) body(content, getString(R.string.no_child_profiles));
        for (LocalData.Child child : localData.children()) {
          LinearLayout card = card(content, c.surface());
          heading(card, child.name, 28);
          addProgressSummary(card, child);
          button(
              card,
              getString(R.string.delete_child, child.name),
              20,
              false,
              () -> confirmDeletion(child));
          button(
              card,
              getString(R.string.reset_child, of(child.name)),
              20,
              false,
              () -> confirmReset(child));
        }
        body(content, getString(R.string.symbols_credit));
        button(content, getString(R.string.back), 20, false, () -> show(Screen.CHOOSER));
        break;
      case HOME:

      case CATALOGUE:
        speakers.add(heading(content, getString(R.string.games), 38), "games");
        if (selectedChild != null) {
          if (!localData.resultsReadable() || !localData.progressReadable())
            recoveryButton(content);
        }
        speakers.add(
            button(
                content,
                getString(R.string.filters),
                20,
                false,
                R.drawable.symbol_filters,
                () -> show(Screen.FILTERS)),
            "filters");
        int count = 0;
        for (GameDefinition entry : games) {
          if (filter.accepts(entry)) {
            count++;
            GameCard card = gameCard(content, entry);
            speakers.add(
                button(
                    card.top(), entry.title, 26, true, gamePicture(entry), () -> openGame(entry)),
                gameClip(entry, "title"));
            tags(card.details(), entry);
            body(card.details(), entry.objective);
            showResult(card.details(), entry);
          }
        }
        if (count == 0) {
          speakers.add(body(content, getString(R.string.no_games_for_filter)), "no-games");
          speakers.add(
              button(
                  content,
                  getString(R.string.clear_filters),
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
        LinearLayout example = card(instructions.start, c.task());
        speakers.add(body(example, game.instructions), gameClip(game, "instructions"));
        TextView workedExample = heading(example, game.workedExample, 28);
        present(workedExample, game.workedExamplePresentation);
        if (game.workedExamplePresentation.clip() == null) {
          speakers.add(workedExample, gameClip(game, "worked-example"));
        }
        if (game.picture != null) picture(example, game.picture, 220);
        mascot(instructions.start, false, 150);
        speakers.add(
            button(
                instructions.end,
                getString(R.string.play),
                26,
                true,
                R.drawable.symbol_play,
                this::startRound),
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
        speakers.add(heading(complete.start, getString(R.string.game_over), 42), "game-over");
        present(body(complete.start, game.completionMessage), game.completionPresentation);
        mascot(complete.start, true, 230);
        speakers.add(
            button(
                complete.end,
                getString(R.string.replay),
                26,
                true,
                R.drawable.symbol_replay,
                this::startRound),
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
    Button parents =
        makeButton(
            getString(R.string.parents_area), 18, false, () -> parentCheck(this::openParents));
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
    TextView error = text("", 18, c.ink());
    AlertDialog dialog =
        new AlertDialog.Builder(this)
            .setTitle(R.string.parent_check_title)
            .setMessage(question.text(getString(R.string.parent_question)))
            .setView(dialogInput(answer, error))
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(R.string.check, null)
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
                        showDialogError(error, getString(R.string.try_again));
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
    name.setHint(R.string.child_name_hint);
    TextView error = text("", 18, c.ink());
    AlertDialog dialog =
        new AlertDialog.Builder(this)
            .setTitle(R.string.add_child)
            .setMessage(R.string.add_child_message)
            .setView(dialogInput(name, error))
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(R.string.add, null)
            .create();
    dialog.setOnShowListener(
        ignored ->
            dialog
                .getButton(AlertDialog.BUTTON_POSITIVE)
                .setOnClickListener(
                    v -> {
                      LocalData.AddResult result = localData.addChild(name.getText().toString());
                      if (result == LocalData.AddResult.INVALID) {
                        showDialogError(error, getString(R.string.child_name_invalid));
                        return;
                      }
                      if (result == LocalData.AddResult.DUPLICATE) {
                        showDialogError(error, getString(R.string.child_name_duplicate));
                        return;
                      }
                      if (result == LocalData.AddResult.FAILED) {
                        showDialogError(error, getString(R.string.save_failed));
                        return;
                      }
                      dialog.dismiss();
                      render();
                    }));
    showForInput(dialog, name);
  }

  private void confirmDeletion(LocalData.Child child) {
    new AlertDialog.Builder(this)
        .setTitle(getString(R.string.delete_child_title, child.name))
        .setMessage(R.string.delete_child_message)
        .setNegativeButton(R.string.cancel, null)
        .setPositiveButton(
            R.string.delete,
            (dialog, which) -> {
              LocalData.DeleteResult result = localData.deleteChild(child);
              if (result == LocalData.DeleteResult.UNREADABLE) {
                new AlertDialog.Builder(this)
                    .setMessage(R.string.results_progress_unreadable)
                    .setPositiveButton(R.string.ok, null)
                    .show();
                return;
              }
              if (result == LocalData.DeleteResult.FAILED) {
                new AlertDialog.Builder(this)
                    .setMessage(R.string.delete_failed)
                    .setPositiveButton(R.string.ok, null)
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
        getString(R.string.repair_damaged_data),
        20,
        false,
        () -> parentCheck(this::confirmResultsRecovery));
  }

  private void confirmResultsRecovery() {
    LocalData.Recovery recovery = localData.prepareRecovery();
    String message =
        recovery.unreadable || recovery.progressUnreadable
            ? getString(R.string.repair_loses_unreadable)
            : getString(R.string.repair_keeps_readable);
    new AlertDialog.Builder(this)
        .setTitle(R.string.repair_title)
        .setMessage(message)
        .setNegativeButton(R.string.cancel, null)
        .setPositiveButton(
            R.string.repair,
            (dialog, which) -> {
              if (localData.recoverResults(recovery)) {
                render();
              } else {
                new AlertDialog.Builder(this)
                    .setMessage(R.string.repair_failed)
                    .setPositiveButton(R.string.ok, null)
                    .show();
              }
            })
        .show();
  }

  private void showResult(LinearLayout card, GameDefinition entry) {
    if (selectedChild == null) return; // Worksheet preview has no profile or progress.
    LocalData.ResultStatus status = localData.resultStatus(selectedChild, entry.id, entry.revision);
    if (status == LocalData.ResultStatus.UNREADABLE)
      speakers.add(body(card, getString(R.string.results_unreadable)), "results-unreadable");
    else if (status == LocalData.ResultStatus.CURRENT) {
      speakers.add(body(card, getString(R.string.game_done)), "game-done");
      LocalData.Result result = localData.result(selectedChild, entry.id, entry.revision);
      if (result != null && result.scored)
        speakers.addSequence(
            body(card, getString(R.string.best_score, result.score, result.maximum)),
            outOf("best-score", result.score, result.maximum));
    } else if (status == LocalData.ResultStatus.PREVIOUS)
      speakers.add(body(card, getString(R.string.previous_version_done)), "game-previous-done");

    ExerciseProgress saved = localData.progress(selectedChild, entry.id);
    if (saved != null && saved.revision == entry.revision) {
      String summary = progressLabel(entry, saved);
      int[] answered = answeredOutOf(entry, saved);
      // Only the count is read aloud: points are hard to follow at six (#92).
      if (summary != null)
        speakers.addSequence(body(card, summary), outOf("in-progress", answered[0], answered[1]));
    }
  }

  private static String timeSuffix(LocalData.Result result) {
    return timeSuffix(result.seconds);
  }

  /** « · 2 min 05 s », or nothing for a game that was not timed. */
  private static String timeSuffix(int seconds) {
    return seconds > 0 ? " · " + PlayTimer.format(seconds) : "";
  }

  /** « <label> · <part> · sur · <whole> », from the approved number clips. */
  private List<ReadAloudPlayer.Clip> outOf(String label, int part, int whole) {
    return List.of(
        readAloud.approved(label),
        readAloud.approved("number-" + part),
        readAloud.approved("out-of"),
        readAloud.approved("number-" + whole));
  }

  private static int[] answeredOutOf(GameDefinition entry, ExerciseProgress saved) {
    if (entry.type == GameDefinition.Type.MATCHING) {
      MatchingRound restored = MatchingRound.restore(entry.pairsFor(saved), saved);
      return new int[] {restored == null ? 0 : restored.matchedCount(), entry.pairs.size()};
    }
    GameRound restored = GameRound.restore(entry, saved);
    return new int[] {restored == null ? 0 : restored.answeredCount(), entry.questions.size()};
  }

  private String progressLabel(GameDefinition entry, ExerciseProgress saved) {
    if (entry.type == GameDefinition.Type.MATCHING) {
      MatchingRound restored = MatchingRound.restore(entry.pairsFor(saved), saved);
      if (restored == null) return null;
      return getResources()
          .getQuantityString(
              R.plurals.in_progress,
              entry.pairs.size(),
              restored.score(),
              GameRound.maximum(entry.pairs.size()),
              restored.matchedCount(),
              entry.pairs.size());
    }
    GameRound restored = GameRound.restore(entry, saved);
    if (restored == null) return null;
    return getResources()
        .getQuantityString(
            R.plurals.in_progress,
            entry.questions.size(),
            restored.score(),
            GameRound.maximum(entry.questions.size()),
            restored.answeredCount(),
            entry.questions.size());
  }

  private void addProgressSummary(LinearLayout card, LocalData.Child child) {
    List<String> summaries = new ArrayList<>();
    for (GameDefinition entry : games) {
      LocalData.Result result = localData.result(child, entry.id, entry.revision);
      if (result != null && result.scored) {
        summaries.add(
            getString(
                R.string.summary_best_score,
                entry.title,
                result.score,
                result.maximum,
                timeSuffix(result)));
      } else if (result != null) {
        summaries.add(getString(R.string.summary_unscored, entry.title));
      }
      ExerciseProgress saved = localData.progress(child, entry.id);
      if (saved != null && saved.revision == entry.revision) {
        String partial = progressLabel(entry, saved);
        if (partial != null) {
          summaries.add(
              getString(
                  R.string.summary_in_progress, entry.title, partial, timeSuffix(saved.seconds)));
        }
      }
    }
    if (summaries.isEmpty()) {
      body(card, getString(R.string.no_games_started));
    } else {
      heading(card, getString(R.string.results_and_progress), 22);
      for (String summary : summaries) body(card, summary);
    }
  }

  private void openGame(GameDefinition entry) {
    game = entry;
    round = null;
    matchingRound = null;
    if (selectedChild != null) {
      ExerciseProgress saved = localData.progress(selectedChild, game.id);
      if (saved != null && saved.revision == game.revision) {
        if (game.type == GameDefinition.Type.MATCHING) {
          matchingRound = MatchingRound.restore(game.pairsFor(saved), saved);
        } else {
          round = GameRound.restore(game, saved);
        }
        if (round != null || matchingRound != null) {
          timer.reset(saved.seconds);
          show(Screen.ROUND);
          return;
        }
      }
    }
    show(Screen.INSTRUCTIONS);
  }

  private void saveProgress() {
    if (selectedChild == null) return;
    ExerciseProgress saved =
        game.type == GameDefinition.Type.MATCHING
            ? ExerciseProgress.matching(
                game.revision,
                matchingRound.matchedPairs(),
                matchingRound.attemptCounts(),
                matchingRound.selected(),
                matchingRound.feedbackMessage(),
                matchingRound.variant())
            : ExerciseProgress.questions(
                game.revision,
                round.questionIndex(),
                round.feedback(),
                round.attemptCounts(),
                round.order(),
                round.variants());
    saved = saved.withSeconds(timer.seconds(SystemClock.elapsedRealtime()));
    if (!localData.saveProgress(selectedChild, game.id, saved)) {
      new AlertDialog.Builder(this)
          .setMessage(R.string.progress_save_failed)
          .setPositiveButton(R.string.ok, null)
          .show();
    }
  }

  private void finishRound() {
    if (selectedChild == null) {
      show(Screen.COMPLETE);
      return;
    }
    int count =
        game.type == GameDefinition.Type.MATCHING ? game.pairs.size() : round.questionCount();
    int score = game.type == GameDefinition.Type.MATCHING ? matchingRound.score() : round.score();
    timer.stop(SystemClock.elapsedRealtime());
    int seconds = timer.seconds(SystemClock.elapsedRealtime());
    if (localData.finishRound(
        selectedChild, game.id, game.revision, count, score, GameRound.maximum(count), seconds)) {
      show(Screen.COMPLETE);
      return;
    }
    new AlertDialog.Builder(this)
        .setMessage(R.string.result_save_failed)
        .setPositiveButton(R.string.ok, null)
        .show();
  }

  private void confirmReset(LocalData.Child child) {
    new AlertDialog.Builder(this)
        .setTitle(getString(R.string.reset_child_title, of(child.name)))
        .setMessage(R.string.reset_child_message)
        .setNegativeButton(R.string.cancel, null)
        .setPositiveButton(
            R.string.reset,
            (dialog, which) -> {
              if (localData.resetResults(child)) {
                render();
                return;
              }
              new AlertDialog.Builder(this)
                  .setMessage(R.string.reset_failed)
                  .setPositiveButton(R.string.ok, null)
                  .show();
            })
        .show();
  }

  private LanguageText language;

  /** The app language's rules for names and worksheet rows, read once from its strings. */
  private LanguageText language() {
    if (language == null) language = new LanguageText(getResources());
    return language;
  }

  private String of(String name) {
    return language().of(name);
  }

  private void renderFilters(LinearLayout content) {
    switch (screen) {
      case FILTERS:
        speakers.add(heading(content, getString(R.string.filters), 38), "filters");
        filterButton(
            content,
            Facet.YEAR,
            R.string.year_filter,
            R.string.all_years_short,
            R.drawable.symbol_year,
            Screen.FILTER_YEAR);
        filterButton(
            content,
            Facet.SUBJECT,
            R.string.subject_filter,
            R.string.all_subjects_short,
            R.drawable.symbol_subject,
            Screen.FILTER_SUBJECT);
        filterButton(
            content,
            Facet.TOPIC,
            R.string.topic_filter,
            R.string.all_topics_short,
            R.drawable.symbol_topic,
            Screen.FILTER_TOPIC);
        if (filter.active()) {
          speakers.add(
              button(
                  content,
                  getString(R.string.clear_filters),
                  20,
                  false,
                  R.drawable.symbol_clear_filters,
                  this::clearFilters),
              "clear-filters");
        }
        catalogueButton(content);
        break;
      case FILTER_YEAR:
        speakers.add(heading(content, getString(R.string.year), 38), "year");
        filterChoices(
            content,
            Facet.YEAR,
            new FilterChoice(getString(R.string.all_years), "all-years", R.drawable.symbol_year),
            value -> R.drawable.symbol_year);
        break;
      case FILTER_SUBJECT:
        speakers.add(heading(content, getString(R.string.subject), 38), "subject");
        filterChoices(
            content,
            Facet.SUBJECT,
            new FilterChoice(
                getString(R.string.all_subjects), "all-subjects", R.drawable.symbol_subject),
            Symbols::forSubject);
        break;
      case FILTER_TOPIC:
        speakers.add(heading(content, getString(R.string.topic), 38), "topic");
        filterChoices(
            content,
            Facet.TOPIC,
            new FilterChoice(getString(R.string.all_topics), "all-topics", R.drawable.symbol_topic),
            value -> R.drawable.symbol_topic);
        break;
      default:
        throw new IllegalStateException("Expected a filter screen");
    }
  }

  /** The button that opens a facet's choices, naming the current choice. */
  private void filterButton(
      LinearLayout content, Facet facet, int format, int all, int symbol, Screen choices) {
    String chosen = filter.chosen(facet);
    String label =
        chosen == null
            ? getString(all)
            : CatalogueFilter.options(facet, games, AppProfile.GRADES).get(chosen);
    speakers.add(
        button(content, getString(format, label), 22, false, symbol, () -> show(choices)),
        filter.buttonClip(facet));
  }

  /** One button on a filter choice screen: its words, its clip and its symbol. */
  private record FilterChoice(String label, String clip, int symbol) {}

  private void filterChoices(
      LinearLayout content, Facet facet, FilterChoice all, Function<String, Integer> symbol) {
    choiceButton(content, all, () -> filter = filter.with(facet, null));
    Map<String, String> options = CatalogueFilter.options(facet, games, AppProfile.GRADES);
    for (Map.Entry<String, String> option : options.entrySet()) {
      FilterChoice choice =
          new FilterChoice(
              option.getValue(),
              CatalogueFilter.clip(facet, option.getKey()),
              symbol.apply(option.getKey()));
      choiceButton(content, choice, () -> filter = filter.with(facet, option.getKey()));
    }
    speakers.add(
        button(
            content,
            getString(R.string.back_to_filters),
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
    filter = CatalogueFilter.ALL;
    show(Screen.CATALOGUE);
  }

  private void startRound() {
    timer.reset(0);
    if (game.type == GameDefinition.Type.MATCHING) {
      matchingRound = MatchingRound.start(game);
    } else {
      round = new GameRound(game);
    }
    saveProgress();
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
    renderQuestionVisuals(task, question);

    new PointsCard(answers).show(round.pointsLine(), R.plurals.question_points);

    if (!round.isAnswered()) {
      LinearLayout choices = new LinearLayout(this);
      boolean stacked = false;
      for (int i = 0; i < question.choices.size(); i++) {
        GamePresentation presentation = question.choicePresentation(i);
        // Words longer than a short number would break mid-word in a row of three (#96).
        if (question.choices.get(i).length() > 4
            || presentation.symbol() != 0
            || hasApprovedClip(presentation, question.choices.get(i))) {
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
                40,
                false,
                () -> {
                  round.answer(choice);
                  saveProgress();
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
        round.isAnswered(),
        question.presentation(feedbackRole(round.isAnswered())),
        announceFeedback);
    if (round.isAnswered()) {
      boolean last = round.isLastQuestion();
      speakers.add(
          button(
              answers,
              getString(last ? R.string.finish : R.string.next),
              26,
              true,
              last ? R.drawable.symbol_finish : R.drawable.symbol_next,
              () -> {
                if (round.advanceToNextQuestion()) {
                  saveProgress();
                  show(Screen.ROUND);
                } else finishRound();
              }),
          last ? "finish" : "next");
    }
    catalogueButton(task);
  }

  /**
   * The points card (#125), in its own box apart from the question: two blossoms for what the
   * question or pair is still worth, faded once a try has cost one, « +2 » once it is won, and the
   * score so far. Only numbers show; the words are its accessible description. It has no 🔊: points
   * are hard to follow at six (#92).
   */
  private final class PointsCard {
    private final LinearLayout card;
    private final TextView won;
    private final ImageView[] tokens = new ImageView[2];
    private final TextView score;

    PointsCard(LinearLayout parent) {
      card = card(parent, c.surface());
      card.setPadding(dp(18), dp(10), dp(18), dp(10));
      LinearLayout row = new LinearLayout(MainActivity.this);
      row.setOrientation(LinearLayout.HORIZONTAL);
      row.setGravity(Gravity.CENTER_VERTICAL);
      card.addView(row, new LinearLayout.LayoutParams(-1, -2));
      won = bold(text("", 26, c.goodInk()));
      LinearLayout.LayoutParams wonParams = new LinearLayout.LayoutParams(-2, -2);
      wonParams.setMarginEnd(dp(8));
      row.addView(won, wonParams);
      for (int i = 0; i < tokens.length; i++) {
        tokens[i] = token(row, 56);
        // A ring keeps a faded blossom readable as a slot: one fewer, not nothing.
        GradientDrawable slot = new GradientDrawable();
        slot.setShape(GradientDrawable.OVAL);
        slot.setStroke(dp(2), (c.ink() & 0x00FFFFFF) | 0x40000000);
        tokens[i].setBackground(slot);
        tokens[i].setPadding(dp(6), dp(6), dp(6), dp(6));
        ((LinearLayout.LayoutParams) tokens[i].getLayoutParams()).setMarginEnd(dp(6));
      }
      row.addView(new View(MainActivity.this), new LinearLayout.LayoutParams(0, 0, 1));
      View divider = new View(MainActivity.this);
      divider.setBackgroundColor(c.edge());
      LinearLayout.LayoutParams dividerParams = new LinearLayout.LayoutParams(dp(2), dp(40));
      dividerParams.setMarginEnd(dp(14));
      row.addView(divider, dividerParams);
      token(row, 44);
      score = bold(text("", 26, c.ink()));
      LinearLayout.LayoutParams scoreParams = new LinearLayout.LayoutParams(-2, -2);
      scoreParams.setMarginStart(dp(6));
      row.addView(score, scoreParams);
      for (int i = 0; i < row.getChildCount(); i++)
        row.getChildAt(i).setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
    }

    private ImageView token(LinearLayout row, int size) {
      ImageView token = new ImageView(MainActivity.this);
      token.setImageResource(R.drawable.symbol_point);
      row.addView(token, new LinearLayout.LayoutParams(dp(size), dp(size)));
      return token;
    }

    private TextView bold(TextView view) {
      view.setTypeface(Typeface.DEFAULT_BOLD);
      return view;
    }

    void show(PointsLine line, int atStakePlural) {
      // With no word chosen, the blossoms show what the next pair is worth.
      int whole = line.kind() == PointsLine.Kind.SCORE ? 2 : line.points();
      for (int i = 0; i < tokens.length; i++) tokens[i].setAlpha(i < whole ? 1f : 0.5f);
      boolean answered = line.kind() == PointsLine.Kind.WON;
      won.setVisibility(answered ? View.VISIBLE : View.GONE);
      // A win in green; a zero is plain, since nothing was won.
      won.setTextColor(line.points() > 0 ? c.goodInk() : c.ink());
      won.setText(
          line.points() > 0
              ? getString(R.string.points_gain, line.points())
              : getString(R.string.points_none));
      score.setText(getString(R.string.points_score, line.score(), line.maximum()));
      card.setContentDescription(pointsText(line, atStakePlural));
    }
  }

  /**
   * The points card's words (#125), with {@code atStakePlural} naming the question's or pair's
   * value.
   */
  private String pointsText(PointsLine line, int atStakePlural) {
    switch (line.kind()) {
      case AT_STAKE:
        return getResources()
            .getQuantityString(
                atStakePlural, line.points(), line.points(), line.score(), line.maximum());
      case WON:
        return getResources()
            .getQuantityString(
                R.plurals.points_won, line.points(), line.points(), line.score(), line.maximum());
      default:
        return getString(R.string.score_so_far, line.score(), line.maximum());
    }
  }

  private final class MatchingBoard {
    private final TextView progress;
    private final PointsCard points;
    private final TextView selection;
    private final LinearLayout feedbackCard;
    private final TextView feedback;
    private final Button finish;
    private final Button[] leftTiles = new Button[game.pairs.size()];
    private final Button[] rightTiles = new Button[game.pairs.size()];

    /** Whether the last pairing was right; null before any, or after the screen is rebuilt. */
    private Boolean lastMatchCorrect;

    MatchingBoard(LinearLayout content) {
      // The words on one side; what the child chose, feedback and the way out on the other.
      Panes panes = panes(content, 2, 3);
      LinearLayout status = panes.start;
      heading(status, game.title, 34);
      progress = body(status, "");
      selection = body(status, "");
      // Read when it shows « Touche un mot à gauche. »; a chosen word has no clip.
      speakers.add(selection, "pick-left-word");

      // Above the words, apart from the instructions: the left column would push « Terminer » off
      // the first screen at 200% text.
      points = new PointsCard(panes.end);
      LinearLayout board = new LinearLayout(MainActivity.this);
      board.setOrientation(LinearLayout.HORIZONTAL);
      // The French instructions refer to the physical left and right columns.
      board.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);
      add(panes.end, board, 6);
      LinearLayout left = column(board, getString(R.string.left_column), 8);
      LinearLayout right = column(board, getString(R.string.right_column), 0);
      for (int i = 0; i < leftTiles.length; i++) {
        int leftIndex = i;
        GameDefinition.Pair leftPair = matchingRound.pairs().get(leftIndex);
        leftTiles[leftIndex] = makeButton(leftPair.left, 28, false, () -> select(leftIndex));
        add(left, leftTiles[leftIndex], 8);
        presentTile(leftTiles[leftIndex], leftPair.left, leftPair.presentation("left"));

        // Offset the answers so the halves of a pair start on different rows.
        int rightIndex = (i + 1) % rightTiles.length;
        GameDefinition.Pair rightPair = matchingRound.pairs().get(rightIndex);
        rightTiles[rightIndex] = makeButton(rightPair.right, 28, false, () -> match(rightIndex));
        add(right, rightTiles[rightIndex], 8);
        presentTile(rightTiles[rightIndex], rightPair.right, rightPair.presentation("right"));
      }
      keepWordsWhole(board);
      feedbackCard = card(status, c.surface());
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
              makeButton(getString(R.string.finish), 26, true, MainActivity.this::finishRound),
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
      saveProgress();
      refresh();
      selection.announceForAccessibility(selection.getText());
    }

    private void match(int index) {
      boolean hadKeyboardFocus = rightTiles[index].hasFocus();
      int selected = matchingRound.selected();
      if (!matchingRound.match(index)) return;
      saveProgress();
      boolean correct = matchingRound.isMatched(index);
      lastMatchCorrect = correct;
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
      points.show(matchingRound.pointsLine(), R.plurals.pair_points);
      selection.setText(
          selected == MatchingRound.NO_SELECTION
              ? getString(R.string.pick_left_word)
              : getString(R.string.chosen_word, matchingRound.pairs().get(selected).left));
      selection.setVisibility(complete ? View.GONE : View.VISIBLE);
      for (int i = 0; i < leftTiles.length; i++) {
        boolean matched = matchingRound.isMatched(i);
        refreshTile(
            leftTiles[i], matchingRound.pairs().get(i).left, matched, i == selected, true, false);
        refreshTile(
            rightTiles[i],
            matchingRound.pairs().get(i).right,
            matched,
            false,
            selected != MatchingRound.NO_SELECTION,
            true);
      }
      String message = matchingRound.feedbackMessage();
      feedback.setText(message);
      setSymbol(feedback, matchingRound.feedbackPresentation().symbol());
      feedbackCard.setVisibility(message == null ? View.GONE : View.VISIBLE);
      if (lastMatchCorrect != null) {
        feedbackCard.setBackground(feedbackBackground(lastMatchCorrect));
      }
      finish.setVisibility(complete ? View.VISIBLE : View.GONE);
      speakers.refresh();
    }

    private void refreshTile(
        Button tile,
        String label,
        boolean matched,
        boolean selected,
        boolean available,
        boolean right) {
      tile.setEnabled(available && !matched);
      tile.setFocusable(available && !matched);
      styleTile(
          tile, matched ? Tile.MATCHED : selected ? Tile.CHOSEN : right ? Tile.RIGHT : Tile.LEFT);
      if (tile.isSelected() != selected) {
        tile.setSelected(selected);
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
      boolean correct,
      GamePresentation presentation,
      boolean announceFeedback) {
    if (message != null) {
      present(body(feedbackCard(content, correct), message), presentation);
      if (announceFeedback) {
        scroll.announceForAccessibility(message);
      }
    }
  }

  /** The way out of a game, set well apart from the answers above it (R5). */
  private void catalogueButton(LinearLayout content) {
    Button back =
        makeButton(getString(R.string.back_to_catalogue), 20, false, () -> show(Screen.CATALOGUE));
    add(content, withSymbol(back, R.drawable.symbol_back), 40);
    speakers.add(back, "back-to-catalogue");
  }

  /**
   * The picture on a game card (R9): its first subject's symbol, or a puzzle piece for a new
   * subject or an unclassified worksheet draft.
   */
  private static int gamePicture(GameDefinition entry) {
    if (entry.classifications.isEmpty()) return R.drawable.symbol_game;
    return Symbols.forSubject(entry.classifications.get(0).subject);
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
    return new Panes(pane(row, startWeight, 28), pane(row, endWeight, 0));
  }

  /** A panel on the backdrop, so its words read on the look's surface rather than the scenery. */
  private LinearLayout pane(LinearLayout row, float weight, int endMargin) {
    LinearLayout pane = new LinearLayout(this);
    pane.setOrientation(LinearLayout.VERTICAL);
    pane.setBackground(raised(c.surface(), c.edge(), look.radius + 8, 4, 2));
    pane.setPadding(dp(22), dp(14), dp(22), dp(26));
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
    if (screen == Screen.ROUND && timer.running() && (round != null || matchingRound != null)) {
      timer.stop(SystemClock.elapsedRealtime());
      saveProgress();
    }
    super.onPause();
  }

  @Override
  protected void onDestroy() {
    speakers.clear();
    super.onDestroy();
  }

  @Override
  protected void onResume() {
    super.onResume();
    if (screen == Screen.ROUND) timer.start(SystemClock.elapsedRealtime());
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
    speaker.setImageTintList(ColorStateList.valueOf(c.edge()));
    speaker.setScaleType(ImageView.ScaleType.FIT_CENTER);
    speaker.setBackground(new RippleDrawable(ColorStateList.valueOf(0x22000000), null, null));
    speaker.setPadding(dp(10), dp(10), dp(10), dp(10));
    speaker.setOnClickListener(view -> play.run());
    LinearLayout.LayoutParams speakerParams = new LinearLayout.LayoutParams(dp(48), dp(48));
    if (stack) speakerParams.topMargin = dp(4);
    else speakerParams.setMarginStart(dp(8));
    row.addView(speaker, speakerParams);
    LinearLayout.LayoutParams rowParams = new LinearLayout.LayoutParams(params);
    if (!fullWidth) rowParams.width = LinearLayout.LayoutParams.WRAP_CONTENT;
    parent.addView(row, index, rowParams);
    return speaker;
  }

  private LinearLayout page(Width allowed) {
    speakers.clear();
    scroll = new ScrollView(this);
    scroll.setBackground(new Pictures.Backdrop(pictures.get(look.backdrop()), c.page()));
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
    pageRoot = content;
    // The app's name beside its guide: decoration only, outside every task.
    LinearLayout brand = new LinearLayout(this);
    brand.setOrientation(LinearLayout.HORIZONTAL);
    brand.setGravity(Gravity.CENTER_VERTICAL);
    content.addView(brand, new LinearLayout.LayoutParams(-1, -2));
    ImageView guide = picture(look.mascot(false));
    if (guide != null) brand.addView(guide, new LinearLayout.LayoutParams(dp(64), dp(64)));
    TextView identity = text(getString(R.string.app_name), 26, c.brand());
    identity.setTypeface(Typeface.create("sans-serif-black", Typeface.NORMAL));
    LinearLayout.LayoutParams identityParams = new LinearLayout.LayoutParams(-2, -2);
    identityParams.setMarginStart(dp(guide != null ? 12 : 0));
    brand.addView(identity, identityParams);
    if (BuildConfig.PREVIEW) {
      body(content, previewMessage);
    }
    return content;
  }

  private LinearLayout card(LinearLayout parent, int color) {
    LinearLayout card = new LinearLayout(this);
    card.setOrientation(LinearLayout.VERTICAL);
    card.setBackground(raised(color, c.edge(), look.radius + 4, 4, 2));
    card.setPadding(dp(18), dp(12), dp(18), dp(18));
    add(parent, card, 14);
    return card;
  }

  /**
   * A feedback card: green with the guide cheering for a right answer, warm yellow with the guide
   * waiting for a retry. The words and symbol say which, so colour is never the only cue.
   */
  private LinearLayout feedbackCard(LinearLayout parent, boolean correct) {
    LinearLayout card = card(parent, c.surface());
    card.setBackground(feedbackBackground(correct));
    if (!wideScreen()) return card;
    LinearLayout row = new LinearLayout(this);
    row.setOrientation(LinearLayout.HORIZONTAL);
    row.setGravity(Gravity.CENTER_VERTICAL);
    row.setBaselineAligned(false);
    card.addView(row, new LinearLayout.LayoutParams(-1, -2));
    ImageView guide = picture(look.mascot(correct));
    if (guide != null) {
      LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(dp(76), dp(76));
      params.setMarginEnd(dp(12));
      row.addView(guide, params);
    }
    LinearLayout words = new LinearLayout(this);
    words.setOrientation(LinearLayout.VERTICAL);
    row.addView(words, new LinearLayout.LayoutParams(0, -2, 1));
    return words;
  }

  private Drawable feedbackBackground(boolean correct) {
    return correct
        ? raised(c.goodSoft(), c.goodDepth(), look.radius + 4, 4, 3)
        : raised(Look.ATTENTION, Look.ATTENTION_EDGE, look.radius + 4, 4, 3);
  }

  private void renderQuestionVisuals(LinearLayout task, GameDefinition.Question question) {
    LinearLayout visual = null;
    for (String row : question.visualRows) {
      // Text cues belong with the prompt. Consecutive rows of counting symbols share a card.
      if (language().isVerbCue(row)) {
        body(task, row);
        visual = null;
      } else {
        if (visual == null) visual = card(task, c.task());
        visual.addView(countingRow(row));
      }
    }
    if (question.picture == null && question.cakeDiagrams.isEmpty()) return;
    if (visual == null) visual = card(task, c.task());
    if (question.picture != null) {
      boolean largeText = getResources().getConfiguration().fontScale >= 1.3f;
      picture(visual, question.picture, largeText ? 170 : 230);
    }
    if (!question.cakeDiagrams.isEmpty()) {
      LinearLayout cakes = new LinearLayout(this);
      cakes.setGravity(Gravity.CENTER);
      // Large like the counting stars; smaller with enlarged words so the answers stay beside them.
      boolean largeText = getResources().getConfiguration().fontScale >= 1.3f;
      int height =
          question.cakeDiagrams.size() == 1 ? (largeText ? 170 : 230) : (largeText ? 120 : 160);
      for (CakeDiagram cake : question.cakeDiagrams) {
        cakes.addView(
            new CakeDiagramView(this, cake), new LinearLayout.LayoutParams(0, dp(height), 1));
      }
      visual.addView(cakes);
    }
  }

  /**
   * One row of things to count. A row of ★ shows the look's star pictures, big enough to point at;
   * its words stay the accessible name. Any other row keeps its own characters, large.
   */
  private View countingRow(String row) {
    android.graphics.Bitmap star = pictures.get(look.star());
    String objects = row.replace(" ", "");
    if (star == null || objects.isEmpty() || !objects.replace("★", "").isEmpty()) {
      TextView symbols = text(row, 38, c.ink());
      symbols.setGravity(Gravity.CENTER);
      return symbols;
    }
    int count = objects.length();
    // Smaller when the words are enlarged, so the task still fits beside its answers.
    int size = getResources().getConfiguration().fontScale >= 1.3f || count > 5 ? 56 : 76;
    StarFrame stars = new StarFrame(this, star, count, dp(size), dp(6), dp(4));
    stars.setContentDescription(row);
    stars.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_YES);
    return stars;
  }

  /** A decorative picture from {@code assets/art}, or null when it is not bundled. */
  private ImageView picture(String path) {
    android.graphics.Bitmap bitmap = pictures.get(path);
    if (bitmap == null) return null;
    ImageView view = new ImageView(this);
    view.setImageBitmap(bitmap);
    view.setScaleType(ImageView.ScaleType.FIT_CENTER);
    view.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
    return view;
  }

  /** The guide, on a wide screen only, where it sits beside the task and never in it (C4). */
  private void mascot(LinearLayout parent, boolean cheering, int height) {
    if (!wideScreen()) return;
    ImageView guide = picture(look.mascot(cheering));
    if (guide == null) return;
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, dp(height));
    params.topMargin = dp(16);
    parent.addView(guide, params);
  }

  /** Where a game card's title button goes, and where its labels and result go. */
  private record GameCard(LinearLayout top, LinearLayout details) {}

  /**
   * A game card with its picture on its subject's colour. On a wide screen the picture stands
   * beside everything; on a phone the title comes first, with the picture beside the details.
   */
  private GameCard gameCard(LinearLayout parent, GameDefinition entry) {
    LinearLayout card = card(parent, c.surface());
    boolean wide = wideScreen();
    LinearLayout title = card;
    LinearLayout row = card;
    if (wide) {
      card.setOrientation(LinearLayout.HORIZONTAL);
    } else {
      title = new LinearLayout(this);
      title.setOrientation(LinearLayout.VERTICAL);
      card.addView(title, new LinearLayout.LayoutParams(-1, -2));
      row = new LinearLayout(this);
      row.setOrientation(LinearLayout.HORIZONTAL);
      card.addView(row, new LinearLayout.LayoutParams(-1, -2));
    }
    row.setBaselineAligned(false);
    FrameLayout art = new FrameLayout(this);
    art.setBackground(rounded(subjectColour(entry), look.radius));
    int side = wide ? 176 : 96;
    LinearLayout.LayoutParams artParams = new LinearLayout.LayoutParams(dp(side), dp(side));
    artParams.topMargin = dp(wide ? 6 : 12);
    artParams.setMarginEnd(dp(wide ? 18 : 14));
    row.addView(art, artParams);
    ImageView picture = picture(Look.gamePicture(entry.id));
    if (picture == null) {
      picture = new ImageView(this);
      picture.setImageResource(gamePicture(entry));
      picture.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
    }
    int inset = dp(side / 24);
    FrameLayout.LayoutParams pictureParams = new FrameLayout.LayoutParams(-1, -1);
    pictureParams.setMargins(inset, inset, inset, inset);
    art.addView(picture, pictureParams);
    LinearLayout info = new LinearLayout(this);
    info.setOrientation(LinearLayout.VERTICAL);
    row.addView(info, new LinearLayout.LayoutParams(0, -2, 1));
    return new GameCard(wide ? info : title, info);
  }

  private int subjectColour(GameDefinition entry) {
    return c.subject(entry.classifications.isEmpty() ? "" : entry.classifications.get(0).subject);
  }

  /** A game's year and subject as labels: the same words as before, on the subject's colour. */
  private void tags(LinearLayout parent, GameDefinition entry) {
    // Side by side on a wide screen; stacked on a phone, so a long subject never splits a word.
    boolean wide = wideScreen();
    LinearLayout row = new LinearLayout(this);
    row.setOrientation(wide ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
    row.setGravity(wide ? Gravity.CENTER_VERTICAL : Gravity.START);
    add(parent, row, 10);
    row.addView(tag(entry.year, c.ink()), new LinearLayout.LayoutParams(-2, -2));
    if (entry.classificationLabel == null || entry.classificationLabel.isEmpty()) return;
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-2, -2);
    if (wide) params.setMarginStart(dp(10));
    else params.topMargin = dp(6);
    row.addView(tag(entry.classificationLabel, subjectColour(entry)), params);
  }

  private TextView tag(String label, int color) {
    TextView tag = text(label, 18, Color.WHITE);
    tag.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
    tag.setBackground(rounded(color, 12));
    tag.setPadding(dp(12), dp(4), dp(12), dp(4));
    return tag;
  }

  /**
   * A shape that stands up from the page: a darker rim under the face, {@code depth} dp tall, and a
   * {@code stroke} dp outline in the rim's colour so the edge shows at 3:1 or more (R2).
   */
  private Drawable raised(int face, int rim, int radius, int depth, int stroke) {
    GradientDrawable under = rounded(rim, radius);
    GradientDrawable top = rounded(face, radius);
    if (stroke > 0) top.setStroke(dp(stroke), rim);
    LayerDrawable shape = new LayerDrawable(new Drawable[] {under, top});
    shape.setLayerInset(1, 0, 0, 0, dp(depth));
    return shape;
  }

  /** Pressed, or not tappable yet: the face lies flat on the page, its rim hidden. */
  private Drawable flat(int face, int rim, int radius, int depth, int stroke) {
    GradientDrawable top = rounded(face, radius);
    if (stroke > 0) top.setStroke(dp(stroke), rim);
    LayerDrawable shape = new LayerDrawable(new Drawable[] {top});
    shape.setLayerInset(0, 0, dp(depth), 0, 0);
    return shape;
  }

  private TextView heading(LinearLayout parent, String label, int size) {
    TextView heading = text(label, size, onColour(parent));
    heading.setTypeface(Typeface.create("sans-serif-black", Typeface.NORMAL));
    if (Build.VERSION.SDK_INT >= 28) {
      heading.setAccessibilityHeading(true);
    }
    add(parent, heading, 6);
    return heading;
  }

  private TextView body(LinearLayout parent, String label) {
    TextView body = text(label, 22, onColour(parent));
    add(parent, body, 4);
    return body;
  }

  /** Words straight on the backdrop take the look's page colour; on a card or panel, its ink. */
  private int onColour(LinearLayout parent) {
    return parent == pageRoot ? c.onPage() : c.ink();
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
    button.setMinHeight(dp(64 + look.depth));
    button.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
    styleButton(button, main);
    button.setOnClickListener(view -> action.run());
    return button;
  }

  private void styleButton(Button button, boolean main) {
    if (main) {
      paint(button, c.primary(), c.primaryDepth(), c.onPrimary(), 0);
    } else {
      paint(button, c.surface(), c.edge(), c.ink(), 2);
    }
  }

  /** How a matching tile looks: waiting in its column, the chosen word, or a found pair. */
  private enum Tile {
    LEFT,
    RIGHT,
    CHOSEN,
    MATCHED
  }

  private void styleTile(Button tile, Tile state) {
    switch (state) {
      case CHOSEN:
        paint(tile, c.selection(), c.ink(), Color.WHITE, 4);
        break;
      case MATCHED:
        paint(tile, c.goodSoft(), c.goodDepth(), c.goodInk(), 3);
        break;
      case RIGHT:
        paint(tile, c.waiting(), c.edge(), c.ink(), 2);
        break;
      default:
        paint(tile, c.surface(), c.edge(), c.ink(), 2);
    }
  }

  /**
   * A chunky control: a face on a darker rim that sinks when pressed. Every enabled control shows
   * its edge at 3:1 or more against the page (R2), and keyboard focus adds a thick ink ring. A
   * control that cannot be tapped yet lies flat in its own colours, never a "locked" grey.
   */
  private void paint(Button button, int face, int rim, int words, int stroke) {
    int depth = look.depth;
    int radius = look.radius;
    button.setTextColor(words);
    button.setPadding(dp(10), dp(8), dp(10), dp(8 + depth));
    StateListDrawable states = new StateListDrawable();
    states.addState(
        new int[] {-android.R.attr.state_enabled},
        flat(face, rim, radius, depth, Math.max(2, stroke)));
    states.addState(
        new int[] {android.R.attr.state_pressed}, flat(face, rim, radius, depth, stroke));
    states.addState(
        new int[] {android.R.attr.state_focused}, raised(face, c.ink(), radius, depth, 4));
    states.addState(new int[] {}, raised(face, rim, radius, depth, stroke));
    int ripple = Look.contrast(face, Color.WHITE) > 3 ? 0x44ffffff : 0x22000000;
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
