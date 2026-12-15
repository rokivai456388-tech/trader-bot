package com.qxai.app;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.PixelFormat;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.media.Image;
import android.media.ImageReader;
import android.media.projection.MediaProjection;
import android.media.projection.MediaProjectionManager;
import android.os.Handler;
import android.os.Looper;
import android.util.Base64;
import android.util.DisplayMetrics;
import androidx.activity.result.ActivityResult;
import androidx.core.content.ContextCompat;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.annotation.ActivityCallback;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.PluginMethod;
import java.io.ByteArrayOutputStream;

@CapacitorPlugin(name = "ScreenCapture")
public class ScreenCapturePlugin extends Plugin {
  private MediaProjection proj;
  private ImageReader reader;
  private VirtualDisplay vd;
  private final Handler h = new Handler(Looper.getMainLooper());
  private long last = 0, interval = 1000;

  @PluginMethod
  public void start(PluginCall call) {
    int fps = call.getInt("fps", 1);
    interval = 1000L / Math.max(1, fps);
    MediaProjectionManager m = (MediaProjectionManager) getContext().getSystemService(Context.MEDIA_PROJECTION_SERVICE);
    startActivityForResult(call, m.createScreenCaptureIntent(), "onResult");
  }

  @ActivityCallback
  private void onResult(PluginCall call, ActivityResult r) {
    if (call == null) return;
    if (r.getResultCode() != Activity.RESULT_OK || r.getData() == null) { call.reject("denied"); return; }
    ContextCompat.startForegroundService(getContext(), new Intent(getContext(), CaptureService.class));
    h.postDelayed(() -> {
      try { begin(r.getResultCode(), r.getData()); call.resolve(); }
      catch (Exception e) { call.reject(String.valueOf(e.getMessage())); }
    }, 600);
  }

  private void begin(int code, Intent data) {
    MediaProjectionManager m = (MediaProjectionManager) getContext().getSystemService(Context.MEDIA_PROJECTION_SERVICE);
    proj = m.getMediaProjection(code, data);
    proj.registerCallback(new MediaProjection.Callback() { @Override public void onStop() { release(); } }, h);
    DisplayMetrics dm = getContext().getResources().getDisplayMetrics();
    final int w = (int) (dm.widthPixels * 0.75), hh = (int) (dm.heightPixels * 0.75);
    reader = ImageReader.newInstance(w, hh, PixelFormat.RGBA_8888, 2);
    vd = proj.createVirtualDisplay("qxai", w, hh, dm.densityDpi, DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR, reader.getSurface(), null, h);
    reader.setOnImageAvailableListener(rd -> {
      Image img = rd.acquireLatestImage();
      if (img == null) return;
      try {
        long n = System.currentTimeMillis();
        if (n - last < interval) return;
        last = n;
        Image.Plane p = img.getPlanes()[0];
        int pad = p.getRowStride() - p.getPixelStride() * w;
        Bitmap b = Bitmap.createBitmap(w + pad / p.getPixelStride(), hh, Bitmap.Config.ARGB_8888);
        b.copyPixelsFromBuffer(p.getBuffer());
        Bitmap c = Bitmap.createBitmap(b, 0, 0, w, hh);
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        c.compress(Bitmap.CompressFormat.JPEG, 70, o);
        JSObject js = new JSObject();
        js.put("data", Base64.encodeToString(o.toByteArray(), Base64.NO_WRAP));
        notifyListeners("frame", js);
      } finally { img.close(); }
    }, h);
  }

  @PluginMethod
  public void stop(PluginCall call) { release(); call.resolve(); }

  private void release() {
    MediaProjection p = proj; proj = null;
    try {
      if (reader != null) reader.close();
      if (vd != null) vd.release();
      if (p != null) p.stop();
    } catch (Exception ignored) {}
    reader = null; vd = null;
    getContext().stopService(new Intent(getContext(), CaptureService.class));
  }
}
