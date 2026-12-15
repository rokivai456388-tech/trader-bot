p = 'android/app/src/main/AndroidManifest.xml'
s = open(p, encoding='utf-8').read()
if 'CaptureService' not in s:
    perms = '''    <uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PROJECTION" />
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
    <uses-permission android:name="android.permission.RECORD_AUDIO" />
    <uses-permission android:name="android.permission.SYSTEM_ALERT_WINDOW" />
    <queries>
        <intent><action android:name="android.speech.RecognitionService" /></intent>
        <intent><action android:name="android.intent.action.TTS_SERVICE" /></intent>
    </queries>
'''
    svc = '        <service android:name=".CaptureService" android:exported="false" android:foregroundServiceType="mediaProjection" />\n'
    assert '<application' in s and '</application>' in s
    s = s.replace('<application', perms + '    <application', 1)
    s = s.replace('</application>', svc + '    </application>', 1)
    open(p, 'w', encoding='utf-8').write(s)
print('manifest patched')
