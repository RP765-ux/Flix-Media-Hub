<p align="center">
  <img src="art/kailash.png" width="128" alt="HARSHIFLIX for Windows">
  <img src="art/everest.png" width="128" alt="SHIHARFLIX for Windows">
  <img src="art/android.png" width="128" alt="SHIHARFLIX for Android">
</p>

# HARSHIFLIX & SHIHARFLIX

Browse a personal movie and TV library, find a scene by actor or timestamp, and play it on Windows or a connected Android phone. The PC keeps the media and handles optional video conversion. Each Windows edition starts with an empty catalog.

[Illustrated handbook](docs/Illustrated-Handbook.pdf) · [About](docs/About.md) · [User guide](docs/User-guide.md) · [Feature encyclopedia](docs/Feature-encyclopedia.md) · [Developer guide](docs/Developer-guide.md)

## Choose a download

| Release asset | Best for |
| --- | --- |
| `HARSHIFLIX-Windows-x64.zip` | General use with local metadata, TMDB and neutral interface labels |
| `SHIHARFLIX-Windows-x64.zip` | Private libraries with the full provider and profile tools |
| `SHIHARFLIX-Android.apk` | Android 13+ with native playback, Shorts and a local file picker |

Look for these files under **Releases**. Extract the entire Windows ZIP to a new writable folder and run the executable named after the edition. The first administrator supplies a username and password during setup. No accounts or media are included. Keep existing installations separate.

**Content scope** · HARSHIFLIX changes built-in terminology, templates and provider choices. Your files and imported metadata determine what appears. The full edition, Android companion and shared development sources include integrations for mature collections.

![Home with a synthetic test title](docs/images/home.png)

## Start watching

1. Open **More → Settings → Library roots**, add a small folder and scan it. Use Details to choose a scene.
2. In **Actor Image Library**, create a category before selecting images. Both desktop editions start without preset categories.
3. On Windows, **F11** switches fullscreen performance mode on and off. Save a range under **Positions & moments** to find it again later.
4. For phone access, close the desktop app after setup, run **Start Media Server.bat**, select a network and start the server. Pair on the phone and sign in. Hide the controls to continue streaming.
5. For private remote access, [install Tailscale](https://tailscale.com/download), [approve the devices](https://tailscale.com/docs/features/access-control/device-management/device-approval) and pair with the Tailscale address. Keep the PC awake. Use **Stop Media Server.bat** to end access.

The optional server uses Python 3 with Tk, aiohttp, psutil and OpenSSL on Windows. Git for Windows can supply OpenSSL. In the Android app, **More** switches between temporary read-ahead and Direct Play for the next native video. Original quality uses source bytes. Smooth quality can let the PC convert an unsupported clip.

## Build and test

The Windows builder uses the accompanying `Flix-Runtime-Windows-x64.zip` release asset. Place it in `dist` before building. The runtime supplies compiled components of the original application, including Qt and the packaged backend. The project does not include all of their original sources. The Android APK builds independently of that archive.

On Windows use CPython 3.14 for the desktop builder. For Android, set JAVA_HOME to JDK 17 and ANDROID_SDK_ROOT to an SDK with Platform 35 and Build Tools 35.0.0.

```powershell
python -B build.py
python -B android/build.py
python -B tests/android_network.py
powershell.exe -NoProfile -File tests/test-media.ps1
```

Choose a fresh output folder with `python -B build.py --out dist/next` for another Windows build. The APK builder signs locally. Keep the signing identity outside the repository.

See [release notes](RELEASES.md) for delivery checks and [third-party notices](THIRD_PARTY.md) for the bundled components. The performance measurements in the handbook describe a local test environment.
