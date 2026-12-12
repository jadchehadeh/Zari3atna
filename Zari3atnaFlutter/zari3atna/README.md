# ZARI3ATNA Lebanon mobile app

The Flutter app loads the same responsive Django experience as the website. Both use the same accounts, feed, media, profiles, interests, and conversations.

## Run on Android locally

Start the Django web server on port 8000 and the account API on port 8001. With an emulator or USB-connected test phone visible in `adb devices`, run these commands from this folder.

```sh
adb reverse tcp:8000 tcp:8000
flutter pub get
flutter run
```

The debug app opens `http://localhost:8000/account/`. For a hosted build, pass the HTTPS site using `--dart-define=ZARI3ATNA_URL=https://your-domain.example`. iOS builds require Flutter and Xcode on macOS.
