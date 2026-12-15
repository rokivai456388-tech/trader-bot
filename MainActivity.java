package com.qxai.app;

import android.os.Bundle;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
  @Override public void onCreate(Bundle savedInstanceState) {
    registerPlugin(ScreenCapturePlugin.class);
    registerPlugin(VoicePlugin.class);
    registerPlugin(OverlayPlugin.class);
    super.onCreate(savedInstanceState);
  }

  // Keep the page's timers running while Quotex is in front, so analysis continues.
  @Override public void onPause() {
    super.onPause();
    try { getBridge().getWebView().resumeTimers(); } catch (Exception ignored) {}
  }
}
