# Developer guide

[Project overview](../README.md) · [Illustrated handbook](Illustrated-Handbook.pdf)

## Trace a playback request

Both desktop editions use one interface. Build-time changes choose the visible tools and branding. Each PC installation owns a separate data directory.

**Request path**  ·  Android app → TLS gateway → Local backend

### Windows host

The Qt executable loads embedded QML and a WebEngine interface. The host communicates with its native player through the existing bridge. The service opens the catalog and resolves scene IDs to media on the PC.

### Standalone service

windows/android_pc/standalone.py checks for the backend in this installation. If needed, it launches the backend on loopback. A Windows job owns the spawned process and its workers. Stopping the service leaves a pre-existing desktop backend alone.

### Phone gateway

gateway.py checks the selected interface, client network, host, pairing code and account. The phone verifies the certificate fingerprint. The gateway keeps the backend cookie, returns a short-lived token and relays permitted range requests. Credentials stay outside the WebView.

### Faster cast lookup

The gateway reads the SQLite cast index in parallel with the authenticated movie list. It filters each credit against visible movie IDs before returning results. This removes a Python process launch for each mobile cast lookup.

### Edition policy

editions.py adapts forms, labels and imagery. windows/neutral.py selects TMDB and rejects excluded provider requests. Both editions remove the packaged default image categories. User-created records remain in the installation.

## Understand the media paths

The phone keeps one native playback session for the visible source. Session IDs let the interface ignore stale events.

**Native streaming**  ·  HTTP 206 → MediaDataSource → MediaPlayer

### How playback starts

android/web/native-video.js adapts the active player and Shorts elements. NativeVideo.java validates a same-server media path, attaches a TextureView surface and prepares Android MediaPlayer on a worker thread. The interface receives progress and frame counts.

### Temporary buffering

ReadAhead.java divides byte ranges into 256 KiB blocks. The rolling file has 96 slots. Duration and file size determine the target window. A seek takes priority over speculative work. The temporary file is unlinked at creation and released when the handle closes.

### Direct Play

DirectPlay.java fetches only the network pages requested by the extractor. Repeated header or sample reads reuse three 128 KiB pages. There is no background reader. Both implementations check Content-Range and the total file size.

### Cancellation and shutdown

Switching sources cancels the previous read and releases the decoder. The gateway stops forwarding a canceled range. Cleanup can be asynchronous, so allow time for release before checking the native player count.

### Compatibility paths

Converted full-scene playlists use HLS.js. Previews and promos use the web media element. Local files selected through Android’s document picker use VideoView. The read-ahead switch governs eligible native PC streams.

## Build and publish

The project includes editable interfaces, Android sources and Windows build tools. Reproducing Windows builds also requires the supplied runtime archive.

**Release workflow**  ·  Check inputs → Build cleanly → Verify packages

### Windows prerequisites

Use Windows x64 and CPython 3.14. Put Flix-Runtime-Windows-x64.zip in dist. Run python -B build.py. The builder checks input hashes, updates bundled QML, replaces icon resources, applies backend changes and packages two new folders.

### Android prerequisites

Use JDK 17, Android SDK Platform 35 and Build Tools 35.0.0. Set JAVA_HOME and ANDROID_SDK_ROOT. Run python -B android/build.py. Preserve the local signing identity privately. Updating an existing app requires the original key.

### Test a clean installation

Use a new output directory when rebuilding. Check setup, an empty category list, one custom category, visible providers and sign-out. Exercise both loading modes and the web fallback. Stop playback during a pending request.

### Publish the correct files

Commit the repository contents. Attach the APK, Windows archives, runtime archive and checksums to a release. Exclude local data, debug logs, provider keys, pairing codes and signing material. Review third-party distribution requirements before publishing.

### What is supplied as a binary

The native Qt application and packaged Python backend originate from an existing Windows build. Their complete upstream sources are absent. The workbench sources cover the enhancement module. Changing the runtime requires updating and retesting the build rules.

## Performance and checks

This comparison measures the authenticated request for cast credits. It is separate from video decoding, frame rate and internet speed.

| Server | Median response |
| --- | ---: |
| Previous | 381.8 ms |
| SHIHARFLIX | 85.4 ms |
| HARSHIFLIX | 82.7 ms |

### How to read these results

The control and updated builds used the same Windows PC, a local TLS connection and an isolated catalog copy. Each value is the median of seven requests after opening the library. The emulator was closed for this comparison.

### Other request timings

Five library requests had medians of 79 ms on HARSHIFLIX and 76 ms on SHIHARFLIX. Movie details measured 28 ms and 23 ms. Small media range reads varied between runs. These tests do not establish a universal improvement in video start time.

### Mobile checks

Android 13 emulator tests covered the signed update, login, native modes, clip changes, regular playback and release. JVM tests checked random seeks, end of file, wraparound and close. Physical phones and outside-home streaming remain untested.

### Troubleshooting order

Check the PC is awake, the correct address is selected and the media drive is online. Verify the pairing key before retrying sign-in. For choppy video, compare Original and Smooth. For a codec error try the web player. Recheck with enhancement jobs stopped.

## Movie card layout tests

The Windows and Android builds share the movie template in `web/app.js` and the styles in `web/movie-cards.css`. Cards reserve a 2:3 frame before lazy loading. The image uses `object-fit: contain` and a centered position. Text and actions have a separate layout area. No extra poster request or image conversion is needed.

With Playwright for Python and Microsoft Edge installed, run `python -B tests/movie_cards.py` from the repository root. Pass a packaged static directory to check a specific edition. For Android, extract the APK as a ZIP and point the test at `assets/static`. Use `--screens path` to capture examples outside the repository.

The v1.2.1 pass exercised 13 skins, each skin's matching palette plus Light Studio and High Contrast, and three widths per package. All 351 checks passed in headless Edge. The harness uses synthetic posters, long titles and sample viewing history. Separate Windows checks covered opening details, saving and removing a favourite, and starting playback. Browser checks do not establish performance on physical phones.
