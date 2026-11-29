package be.hershalpandya.appforkids;

import android.content.res.AssetFileDescriptor;
import android.content.res.AssetManager;
import android.media.AudioAttributes;
import android.media.MediaPlayer;
import android.util.Log;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Plays a screen's approved read-aloud clips in order, one at a time, and says which step is being
 * named so the screen can highlight it. Call on the activity's main thread.
 */
final class ReadAloudPlayer {
  private static final String TAG = "ReadAloud";

  record Clip(String key, String text) {}

  /** Told which step of the sequence is playing, so the screen can highlight its control. */
  interface Listener {
    /** The clip at this index of the sequence passed to {@link #play} has started. */
    void naming(int step);

    /** Playback ended, was stopped or was replaced. Called once per {@link #play}. */
    void stopped();
  }

  /** The audio output: at most one clip at a time. */
  interface Speaker {
    boolean has(String path);

    /** Starts the clip, replacing any other, and calls {@code finished} when it ends. */
    void start(String path, Runnable finished);

    void stop();
  }

  private final Map<String, String> approvedTexts;
  private final Speaker speaker;
  private Listener listener;
  private Object playback;

  ReadAloudPlayer(AssetManager assets) {
    this(loadTexts(assets), new AssetSpeaker(assets));
  }

  ReadAloudPlayer(Map<String, String> approvedTexts, Speaker speaker) {
    this.approvedTexts = approvedTexts;
    this.speaker = speaker;
  }

  private static Map<String, String> loadTexts(AssetManager assets) {
    Map<String, String> texts = new HashMap<>();
    try (InputStream input = assets.open("audio/manifest.json")) {
      JSONObject clips = GameDefinition.readJson(input).getJSONObject("clips");
      for (Iterator<String> keys = clips.keys(); keys.hasNext(); ) {
        String key = keys.next();
        texts.put(key, clips.getJSONObject(key).getString("text"));
      }
    } catch (IOException | JSONException error) {
      Log.w(TAG, "Read-aloud manifest unavailable", error);
    }
    return texts;
  }

  /** A clip plays only if it was approved for exactly this text and its audio is bundled. */
  private boolean available(Clip clip) {
    return clip.text().equals(approvedTexts.get(clip.key())) && speaker.has(path(clip));
  }

  /** A screen shows its 🔊 only if at least one of its steps has an approved clip. */
  boolean canPlay(List<Clip> sequence) {
    for (Clip clip : sequence) {
      if (available(clip)) return true;
    }
    return false;
  }

  /**
   * Replaces any current playback with this sequence, skipping steps without an approved clip. The
   * listener hears the index of each step in {@code sequence} as it starts.
   */
  void play(List<Clip> sequence, Listener listener) {
    stop();
    List<Integer> steps = new ArrayList<>();
    for (int i = 0; i < sequence.size(); i++) {
      if (available(sequence.get(i))) steps.add(i);
    }
    if (steps.isEmpty()) return;
    this.listener = listener;
    Object current = new Object();
    playback = current;
    playNext(current, sequence, steps.iterator());
  }

  void stop() {
    playback = null;
    speaker.stop();
    Listener previous = listener;
    listener = null;
    if (previous != null) previous.stopped();
  }

  private void playNext(Object current, List<Clip> sequence, Iterator<Integer> steps) {
    if (playback != current) return;
    if (!steps.hasNext()) {
      stop();
      return;
    }
    int step = steps.next();
    listener.naming(step);
    speaker.start(path(sequence.get(step)), () -> playNext(current, sequence, steps));
  }

  private static String path(Clip clip) {
    return "audio/" + clip.key() + ".mp3";
  }

  /** Plays bundled MP3s through one {@link MediaPlayer} at a time. */
  private static final class AssetSpeaker implements Speaker {
    private final AssetManager assets;
    private MediaPlayer playing;

    AssetSpeaker(AssetManager assets) {
      this.assets = assets;
    }

    @Override
    public boolean has(String path) {
      try (AssetFileDescriptor audio = assets.openFd(path)) {
        return audio.getLength() > 0;
      } catch (IOException error) {
        return false;
      }
    }

    @Override
    public void start(String path, Runnable finished) {
      stop();
      MediaPlayer player = new MediaPlayer();
      playing = player;
      try (AssetFileDescriptor audio = assets.openFd(path)) {
        player.setAudioAttributes(
            new AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                .build());
        player.setDataSource(audio.getFileDescriptor(), audio.getStartOffset(), audio.getLength());
        player.setOnPreparedListener(
            ready -> {
              if (ready == playing) ready.start();
            });
        player.setOnCompletionListener(
            done -> {
              if (done != playing) return;
              stop();
              finished.run();
            });
        player.setOnErrorListener(
            (failed, what, extra) -> {
              if (failed == playing) {
                Log.w(TAG, "Could not play " + path + " (" + what + ", " + extra + ")");
                stop();
                finished.run();
              }
              return true;
            });
        player.prepareAsync();
      } catch (IOException | IllegalArgumentException | IllegalStateException error) {
        Log.w(TAG, "Could not open " + path, error);
        stop();
        finished.run();
      }
    }

    @Override
    public void stop() {
      if (playing != null) {
        MediaPlayer previous = playing;
        playing = null;
        previous.release();
      }
    }
  }
}
