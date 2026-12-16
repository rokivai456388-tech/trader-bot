package com.qxai.app;

import android.Manifest;
import android.content.Intent;
import android.os.Bundle;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.speech.tts.TextToSpeech;
import com.getcapacitor.JSObject;
import com.getcapacitor.PermissionState;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.Permission;
import com.getcapacitor.annotation.PermissionCallback;
import java.util.ArrayList;
import java.util.Locale;

@CapacitorPlugin(name = "Voice", permissions = { @Permission(strings = { Manifest.permission.RECORD_AUDIO }, alias = "mic") })
public class VoicePlugin extends Plugin {
  private SpeechRecognizer sr;
  private TextToSpeech tts;
  private boolean ttsReady = false;
  private String pendingText = null, pendingLang = "en-US";

  /* ---------- Speech to text ---------- */
  @PluginMethod
  public void listen(PluginCall call) {
    if (getPermissionState("mic") != PermissionState.GRANTED) {
      requestPermissionForAlias("mic", call, "micCb");
      return;
    }
    doListen(call);
  }

  @PermissionCallback
  private void micCb(PluginCall call) {
    if (getPermissionState("mic") == PermissionState.GRANTED) doListen(call);
    else call.reject("Microphone permission denied");
  }

  private void doListen(final PluginCall call) {
    getActivity().runOnUiThread(() -> {
      try {
        if (!SpeechRecognizer.isRecognitionAvailable(getContext())) {
          call.reject("Speech recognition is not available on this phone (install Google app)");
          return;
        }
        if (tts != null) tts.stop();
        if (sr != null) sr.destroy();
        sr = SpeechRecognizer.createSpeechRecognizer(getContext());
        Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
        i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
        i.putExtra(RecognizerIntent.EXTRA_LANGUAGE, call.getString("lang", "bn-BD"));
        i.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1);
        sr.setRecognitionListener(new RecognitionListener() {
          @Override public void onReadyForSpeech(Bundle b) {}
          @Override public void onBeginningOfSpeech() {}
          @Override public void onRmsChanged(float v) {}
          @Override public void onBufferReceived(byte[] b) {}
          @Override public void onEndOfSpeech() {}
          @Override public void onPartialResults(Bundle b) {}
          @Override public void onEvent(int t, Bundle b) {}
          @Override public void onError(int e) { call.reject("Speech error code " + e); }
          @Override public void onResults(Bundle b) {
            ArrayList<String> l = b.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
            JSObject o = new JSObject();
            o.put("text", (l != null && !l.isEmpty()) ? l.get(0) : "");
            call.resolve(o);
          }
        });
        sr.startListening(i);
      } catch (Exception e) {
        call.reject(String.valueOf(e.getMessage()));
      }
    });
  }

  /* ---------- Text to speech (works while the app is in the background) ---------- */
  @PluginMethod
  public void speak(final PluginCall call) {
    final String text = call.getString("text", "");
    final String lang = call.getString("lang", "en-US");
    final boolean flush = call.getBoolean("flush", false);
    getActivity().runOnUiThread(() -> {
      try {
        if (tts == null) {
          pendingText = text;
          pendingLang = lang;
          tts = new TextToSpeech(getContext(), status -> {
            ttsReady = (status == TextToSpeech.SUCCESS);
            if (ttsReady && pendingText != null) { say(pendingText, pendingLang, true); pendingText = null; }
          });
        } else if (!ttsReady) {
          pendingText = text;
          pendingLang = lang;
        } else {
          say(text, lang, flush);
        }
        call.resolve();
      } catch (Exception e) {
        call.reject(String.valueOf(e.getMessage()));
      }
    });
  }

  private void say(String text, String lang, boolean flush) {
    int r = tts.setLanguage(Locale.forLanguageTag(lang));
    if (r == TextToSpeech.LANG_MISSING_DATA || r == TextToSpeech.LANG_NOT_SUPPORTED) { notifyListeners("ttsmissing", new JSObject()); return; }
    tts.speak(text, flush ? TextToSpeech.QUEUE_FLUSH : TextToSpeech.QUEUE_ADD, null, "qxai");
  }

  @PluginMethod
  public void stopSpeak(PluginCall call) {
    getActivity().runOnUiThread(() -> { if (tts != null) tts.stop(); call.resolve(); });
  }
}
