# Spend It Right for Android

The Android companion runs on Android 8.0 or later. It carries a native offline rehearsal and a shortcut to the live planner. Training, inference and custom campaign planning run on the laptop.

## Use the demo

Open `dist/Spend-It-Right.apk` on a test phone and follow the Android installer. This is a locally signed demonstration build. Each rebuild uses a new temporary key, so a previous demo build must be uninstalled before installing a rebuild. No accounts, API keys or developer credentials are required.

1. Pick a product and one of five 28-day windows. Choose the strategy you expect to earn the most views.
2. Compare each plan with observed posts and check whether Spend It Right landed inside its forecast range. Tap **See all five dates** to investigate consistency.
3. Scroll to **Explore the 3 losses to follower count**. For hair oil on 24 June 2019 the most-followed plan earned 11,37,157 views versus our 8,66,642. This is a useful counterexample to the overall win rate.
4. **Share this result** opens the Android share sheet with the aggregate figures. The user chooses whether and where to send them.

The rehearsal needs no network. The APK requests no permissions. Its source is the rehearsal section of `reports/dev_campaigns.json`, covering 21 products and 105 campaigns under the written decision rule. Start dates overlap. The underlying data is YouNiverse by Manoel Horta Ribeiro and Robert West (2021), [Zenodo 4650046](https://doi.org/10.5281/zenodo.4650046), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The APK bundles campaign summaries and forecast ranges only.

## Connect to the full planner

1. With the laptop and phone on a trusted private Wi-Fi network, start the local model as described in the project README. From the repository root run `python -m spendright.server dev --phone`.
2. In **Live planner**, paste the full link printed by the server. Include the port and the session key. The link must use a private IPv4 address. After a server restart, use the new link.
3. Tap **Open in browser**. The phone browser handles the session. The Android companion clears the link on dismissal and excludes it from shared summaries. Your browser may retain the link in history. Avoid public Wi-Fi because the local server uses HTTP.

## Build on Windows

Use Python 3.10+, Android SDK Platform 35, Android Build Tools 36.0.0 and the JDK bundled with Android Studio. Set `ANDROID_HOME` and `JAVA_HOME` if the installations are outside their default locations. From the repository root run the following.

```powershell
python android/build.py
```

This script uses only Python’s standard library and the installed SDK and JDK. It checks all campaign outcomes, validates private-link handling, compiles the app and verifies the signed package before copying it to `dist/Spend-It-Right.apk`. The source is suitable for a local demo. For store distribution, use a managed release key and complete device testing.

## Verification

The build checked all 105 rows, including 102 wins against follower count and 69 totals inside the 80% range. Java host checks also covered malformed and public URLs. Android SDK tools verified the launcher, alignment and APK signatures v2 and v3. The local emulator could not start because hardware acceleration was unavailable. Physical device layout, installation and live Wi-Fi handoff remain unverified.

ChatGPT (OpenAI Codex) assisted with Android code, documentation and tests.
