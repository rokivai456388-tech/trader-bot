package com.qxai.app;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;

public class CaptureService extends Service {
  @Override public IBinder onBind(Intent i) { return null; }
  @Override public int onStartCommand(Intent i, int f, int s) {
    NotificationManager nm = getSystemService(NotificationManager.class);
    nm.createNotificationChannel(new NotificationChannel("qxai", "QXAI", NotificationManager.IMPORTANCE_LOW));
    Notification n = new Notification.Builder(this, "qxai").setContentTitle("QXAI analysis running").setSmallIcon(android.R.drawable.ic_menu_view).build();
    if (Build.VERSION.SDK_INT >= 29) startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION);
    else startForeground(1, n);
    return START_NOT_STICKY;
  }
}
