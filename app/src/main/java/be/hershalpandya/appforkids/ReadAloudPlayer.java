package be.hershalpandya.appforkids;

import android.content.res.AssetFileDescriptor;
import android.content.res.AssetManager;
import android.media.AudioAttributes;
import android.media.MediaPlayer;
import android.util.Log;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import org.json.JSONException;
import org.json.JSONObject;

/** Plays approved read-aloud clips in order. Call on the activity's main thread. */
final class ReadAloudPlayer {
  private static final String TAG = "ReadAloud";

  record Clip(String key, String text) {}

  interface AudioFiles {
    AssetFileDescriptor open(String path) throws IOException;
  }

  private final AudioFiles files;
  private final JSONObject clips;
  private MediaPlayer playing;

  ReadAloudPlayer(AssetManager assets) {
    this(assets::openFd, loadClips(assets));
  }

  ReadAloudPlayer(AudioFiles files, JSONObject clips) {
    this.files = files;
    this.clips = clips;
  }

  private static JSONObject loadClips(AssetManager assets) {
    try (InputStream input = assets.open("audio/manifest.json")) {
      return GameDefinition.readJson(input).getJSONObject("clips");
    } catch (IOException | JSONException error) {
      Log.w(TAG, "Read-aloud manifest unavailable", error);
      return new JSONObject();
    }
  }

  /** A screen can show its read-aloud control only if the whole sequence is available. */
  boolean canPlay(List<Clip> sequence) {
    if (sequence.isEmpty()) return false;
    for (Clip clip : sequence) {
      JSONObject entry = clips.optJSONObject(clip.key());
      if (entry == null || !clip.text().equals(entry.optString("text", null))) return false;
      try (AssetFileDescriptor audio = files.open(path(clip))) {
        if (audio.getLength() == 0) return false;
      } catch (IOException error) {
        return false;
      }
    }
    return true;
  }

  /** Replaces any current sequence. Nothing plays if a key or its exact text is unavailable. */
  void play(List<Clip> sequence) {
    stop();
    if (canPlay(sequence)) {
      playNext(new ArrayList<>(sequence).iterator());
    }
  }

  void stop() {
    if (playing != null) {
      MediaPlayer previous = playing;
      playing = null;
      previous.release();
    }
  }

  private void playNext(Iterator<Clip> remaining) {
    if (!remaining.hasNext()) return;
    Clip clip = remaining.next();
    MediaPlayer player = new MediaPlayer();
    playing = player;
    try (AssetFileDescriptor audio = files.open(path(clip))) {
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
          finished -> {
            if (finished != playing) return;
            stop();
            playNext(remaining);
          });
      player.setOnErrorListener(
          (failed, what, extra) -> {
            if (failed == playing) {
              Log.w(TAG, "Could not play " + clip.key() + " (" + what + ", " + extra + ")");
              stop();
            }
            return true;
          });
      player.prepareAsync();
    } catch (IOException | IllegalArgumentException | IllegalStateException error) {
      Log.w(TAG, "Could not open " + clip.key(), error);
      stop();
    }
  }

  private static String path(Clip clip) {
    return "audio/" + clip.key() + ".mp3";
  }
}
