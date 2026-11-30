# Chemsta: offline chemistry course for Android

All 100 chapters (Organic 40, Inorganic 24, Organometallic 18, Spectroscopy 18) in English and Hindi, with lessons and figures, about 4100 practice questions with step-by-step solutions, progress, bookmarks, a mistakes review and search. Everything is bundled, so the app works with no internet connection.

## How it is built
- `android/` is a small native Android app (Kotlin) that shows the course in a WebView.
- `android/app/src/main/assets/www/` is the app itself: `index.html`, `app.css`, `app.js` and `data/` (one file per chapter, the catalog and the search index).
- Progress, answers, bookmarks and settings are stored on the phone only.

## Get the APK without installing anything (GitHub, free)
1. Create a new repository on github.com (private is fine).
2. Upload the contents of this folder, keeping the folder structure, including the hidden `.github` folder. The easiest way is GitHub Desktop or `git push`; the web uploader may hide `.github`.
3. Open the repository's **Actions** tab. The workflow "Build Chemsta APK" runs on every push to `main` (or press **Run workflow**).
4. After about 5 minutes, open the finished run and download **chemsta-debug-apk**. Unzip it to get `app-debug.apk`.
5. Copy the APK to the phone and open it. Android will ask to allow installing from this source once.

## Or build on your computer
Install Android Studio, choose **Open** and select the `android` folder, wait for Gradle sync, then **Build > Build APK(s)**.

## Try it in a browser
Open `android/app/src/main/assets/www/index.html` in Chrome or Edge. Use the phone size in developer tools (F12, device toolbar) to see the phone layout.

## Updating the content
When chapters change in the `chemapp` project, regenerate the data from the chemapp folder:
`python3 tools/export_app.py <path>/android/app/src/main/assets/www`
then rebuild the APK.

## Notes
- App name: "Chemsta" (`android/app/src/main/res/values/strings.xml` and the brand in `app.js`). Logo files are in `branding/`.
- Package id: `in.chemsta.app` (`android/app/build.gradle`). Keep it fixed once the app is on the Play Store.
- The debug APK is for testing and sharing. Publishing on the Play Store needs a signed release build (Android Studio: Build > Generate Signed App Bundle).
- Needs Android 7.0 or newer with an up-to-date Android System WebView (installed by default and updated from the Play Store).

## Google Play

The app targets Android 16 (API 36), as Google Play requires for new apps and updates from 31 August 2026.

- `play_store_assets/` holds the 512 px icon, the 1024 × 500 feature graphic, six 1080 × 1920 phone screenshots and the privacy policy page (also at `docs/site/privacy-policy.html`).
- The workflow also builds a signed App Bundle (`chemsta-release-aab`) once four repository secrets exist: `CHEMSTA_KEYSTORE_BASE64`, `CHEMSTA_KEYSTORE_PASSWORD`, `CHEMSTA_KEY_ALIAS`, `CHEMSTA_KEY_PASSWORD`. Their values are in `SIGNING_KEY_README.txt`, which is kept outside this repository together with `chemsta-upload.jks`.
- Raise `versionCode` in `android/app/build.gradle` by 1 for every upload.
