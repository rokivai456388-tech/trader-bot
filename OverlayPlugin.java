package com.qxai.app;

import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.TextView;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/** Small always-on-top status bar that shows the live analysis over Quotex. It never blocks touches. */
@CapacitorPlugin(name = "Overlay")
public class OverlayPlugin extends Plugin {
  private WindowManager wm;
  private LinearLayout box;
  private TextView t1, t2;
  private GradientDrawable bg;

  private int px(int dp) { return Math.round(dp * getContext().getResources().getDisplayMetrics().density); }
  private int col(String c) { try { return Color.parseColor(c); } catch (Exception e) { return Color.GRAY; } }

  private TextView tv(int sp, boolean bold) {
    TextView t = new TextView(getContext());
    t.setTextSize(sp);
    t.setTextColor(Color.WHITE);
    t.setSingleLine(true);
    t.setEllipsize(TextUtils.TruncateAt.END);
    t.setMaxWidth((int) (getContext().getResources().getDisplayMetrics().widthPixels * 0.9));
    if (bold) t.setTypeface(null, Typeface.BOLD);
    return t;
  }

  @PluginMethod
  public void show(final PluginCall call) {
    if (!Settings.canDrawOverlays(getContext())) {
      Intent i = new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:" + getContext().getPackageName()));
      i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
      getContext().startActivity(i);
      call.reject("overlay-permission");
      return;
    }
    getActivity().runOnUiThread(() -> {
      try {
        if (box == null) {
          wm = (WindowManager) getContext().getSystemService(Context.WINDOW_SERVICE);
          box = new LinearLayout(getContext());
          box.setOrientation(LinearLayout.VERTICAL);
          box.setPadding(px(14), px(5), px(14), px(5));
          bg = new GradientDrawable();
          bg.setColor(Color.argb(225, 7, 11, 20));
          bg.setCornerRadius(px(14));
          bg.setStroke(px(2), Color.parseColor("#8190ab"));
          box.setBackground(bg);
          t1 = tv(14, true);
          t2 = tv(11, false);
          t1.setText("QXAI LIVE");
          box.addView(t1);
          box.addView(t2);
          WindowManager.LayoutParams lp = new WindowManager.LayoutParams(
              WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.WRAP_CONTENT,
              Build.VERSION.SDK_INT >= 26 ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY : WindowManager.LayoutParams.TYPE_PHONE,
              WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE,
              PixelFormat.TRANSLUCENT);
          lp.gravity = Gravity.TOP | Gravity.CENTER_HORIZONTAL;
          lp.y = px(24);
          wm.addView(box, lp);
        }
        call.resolve();
      } catch (Exception e) {
        call.reject(String.valueOf(e.getMessage()));
      }
    });
  }

  @PluginMethod
  public void update(final PluginCall call) {
    final String a = call.getString("title", ""), b = call.getString("sub", ""), c = call.getString("color", "#8190ab");
    getActivity().runOnUiThread(() -> {
      if (box != null) {
        t1.setText(a);
        t1.setTextColor(col(c));
        t2.setText(b);
        t2.setVisibility(b.isEmpty() ? android.view.View.GONE : android.view.View.VISIBLE);
        bg.setStroke(px(2), col(c));
      }
      call.resolve();
    });
  }

  private void removeBox() {
    try { if (box != null && wm != null) wm.removeView(box); } catch (Exception ignored) {}
    box = null;
  }

  @PluginMethod
  public void hide(final PluginCall call) {
    getActivity().runOnUiThread(() -> { removeBox(); call.resolve(); });
  }

  @Override
  protected void handleOnDestroy() { removeBox(); }
}
