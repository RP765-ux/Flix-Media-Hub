![Flix Media Hub — self-hosted media library for Windows and Android](docs/images/banner.svg)

<p align="center">
  <a href="https://github.com/RP765-ux/Flix-Media-Hub/releases/tag/v1.2.1"><img alt="GitHub release v1.2.1" src="https://img.shields.io/github/v/release/RP765-ux/Flix-Media-Hub?include_prereleases&amp;logo=github&amp;style=for-the-badge&amp;color=725ed6&amp;label=Release"></a>
  <a href="https://github.com/RP765-ux/Flix-Media-Hub/releases"><img alt="Total GitHub release asset downloads" src="https://img.shields.io/github/downloads/RP765-ux/Flix-Media-Hub/total?style=for-the-badge&amp;label=Downloads&amp;color=007b71"></a>
  <img alt="Windows x64" src="https://img.shields.io/badge/Windows-x64-1769b0?style=for-the-badge">
  <img alt="Android 13 or later" src="https://img.shields.io/badge/Android-13%2B-00755c?style=for-the-badge&amp;logo=android&amp;logoColor=white">
</p>

<p align="center"><strong>Browse a movie by cast, save a scene down to the second and play it on your phone.</strong><br>
Keep the files on your Windows PC or open local videos directly on Android.</p>

> [!TIP]
> **New in v1.2.1** · See the full poster in every built-in skin. Titles, year, scene count and playback controls now sit below the artwork. [See the new cards](#screenshots) · [Release notes](RELEASES.md)

## Download

<p align="center">
  <a href="https://github.com/RP765-ux/Flix-Media-Hub/releases/download/v1.2.1/HARSHIFLIX-Windows-x64.zip"><img src="docs/images/get-harshiflix.svg" width="260" alt="Download HARSHIFLIX for Windows x64, ZIP"></a>
  <a href="https://github.com/RP765-ux/Flix-Media-Hub/releases/download/v1.2.1/SHIHARFLIX-Windows-x64.zip"><img src="docs/images/get-shiharflix.svg" width="260" alt="Download SHIHARFLIX for Windows x64, ZIP"></a>
  <a href="https://github.com/RP765-ux/Flix-Media-Hub/releases/download/v1.2.1/SHIHARFLIX-Android.apk"><img src="docs/images/get-android.svg" width="260" alt="Download SHIHARFLIX for Android 13+, APK"></a>
</p>

<p align="center"><a href="https://github.com/RP765-ux/Flix-Media-Hub/releases/tag/v1.2.1">All release files</a> · <a href="https://github.com/RP765-ux/Flix-Media-Hub/releases/download/v1.2.1/SHA256SUMS.txt">SHA-256 checksums</a> · <a href="docs/Illustrated-Handbook.pdf">Illustrated handbook</a> · <a href="docs/User-guide.md">User guide</a></p>

Each Windows ZIP is about 435 MiB. The Android APK is 778 KiB. The download counter includes all release assets, including developer files.

[Editions](#compare-editions) · [Set up](#quick-start) · [Screenshots](#screenshots) · [Features](#features) · [PC specs](#system-requirements) · [GPU decoding](#gpu-decoding) · [Performance](#performance) · [FAQ](#faq) · [Roadmap](#roadmap) · [Credits](#inspiration-and-credits)

## Compare editions

| | <img src="docs/images/kailash.png" width="78" alt="Mount Kailash"><br>HARSHIFLIX | <img src="docs/images/everest.png" width="78" alt="Mount Everest"><br>SHIHARFLIX | <img src="docs/images/android.png" width="78" alt="Green landscape"><br>SHIHARFLIX |
| --- | --- | --- | --- |
| **Platform** | [Windows x64 ZIP](https://github.com/RP765-ux/Flix-Media-Hub/releases/download/v1.2.1/HARSHIFLIX-Windows-x64.zip) | [Windows x64 ZIP](https://github.com/RP765-ux/Flix-Media-Hub/releases/download/v1.2.1/SHIHARFLIX-Windows-x64.zip) | [Android 13+ APK](https://github.com/RP765-ux/Flix-Media-Hub/releases/download/v1.2.1/SHIHARFLIX-Android.apk) |
| **Best for** | General collections, SFW interface | Private collections, extended NSFW tools | Streaming from either PC edition or playing phone files |
| **Catalog** | Hosts its own library | Hosts its own library | Uses the connected account's library |
| **Metadata** | Local records and TMDB | Local, TMDB, TPDB and StashDB | Follows the host's providers and permissions |
| **Playback** | Embedded libmpv, Shorts, queues | Embedded libmpv, Shorts, queues | Android MediaPlayer, Shorts, web fallback, local VideoView |
| **Processing** | Posters, previews, enhancement, export | Posters, previews, enhancement, export | PC handles conversion. Phone decodes the result. |
| **Streaming** | Optional Windows server | Optional Windows server | Direct Play or temporary buffering |

Both PC editions start with empty actor image categories. **HARSHIFLIX changes the interface and provider choices.** It cannot check whether imported images, filenames or metadata are safe for work. Use reviewed folders. The Android interface uses the full edition's terminology.

## Quick start

1. **On Windows**, [verify your download](SECURITY.md#verify-a-download), extract the complete ZIP into a new writable folder and run `HARSHIFLIX.exe` or `SHIHARFLIX.exe`. Use the setup token to create your own administrator account.
2. **Add a library** under **More → Settings → Library roots**. Scan a small folder first. Open a title, choose **Details** and play a scene.
3. **For phone streaming**, install the [server prerequisites](#system-requirements). Close the desktop app, run `Start Media Server.bat`, select your private adapter and start the server. Keep the PC awake.
4. **On Android**, install the APK. Choose **Connect to local PC**, compare the pairing key with the PC and sign in. Use **On this phone** for local files without a server.

The [pairing guide](docs/User-guide.md#pair-a-phone-with-your-pc) covers Wi-Fi and private remote access with Tailscale. Run `Stop Media Server.bat` to end sharing.

## Screenshots

**Movie cards in GlassFin** · A single frame fits portrait, wide, square and tall posters without stretching. Any extra space stays around the image. The examples use test artwork.

![Movie cards with full artwork and separate title, Play and favourite controls](docs/images/movie-cards.png)

**HARSHIFLIX on Windows** · Open the featured title, inspect its scenes or jump to another collection.

[![Windows home with the fictional film Telemetry Garden](docs/images/garden.png)](docs/images/garden.png)

**SHIHARFLIX on Android** · Pair a PC, choose a streaming mode and swipe through Shorts.

<p align="center">
  <a href="docs/images/login.png"><img src="docs/images/login.png" width="30%" alt="Android sign-in and local playback"></a>
  <a href="docs/images/menu.png"><img src="docs/images/menu.png" width="30%" alt="Explore menu with Direct Play selected"></a>
  <a href="docs/images/shorts.png"><img src="docs/images/shorts.png" width="30%" alt="Shorts feed with quality, loop and navigation controls"></a>
</p>

Screenshots use a demonstration library and an Android 13 emulator. The downloads include no films, accounts or provider keys.

## Features

| What you want to do | Where to start |
| --- | --- |
| **Find a title** | Browse Movies, TV Shows, seasons and episodes. Search names, aliases, scene filenames, cast, positions and saved timestamps. Check Catalog health for gaps. |
| **Pick up where you left off** | Continue watching remembers progress. Save favourites, build collections, shuffle a queue or start random playback. |
| **Save a moment** | Open **Positions & moments** and mark a point or range. Search by label or ID, match related positions and review mapped and unmapped entries. Replaying a range leaves the file intact. |
| **Browse people and images** | Jump from a profile to its movies and candidate scenes. Add custom actor gallery categories, organize movie images and choose posters. A movie credit alone cannot confirm who appears in a specific scene. |
| **Edit the catalog** | Review provider matches individually or in batches. Edit local metadata, artwork, aliases and cast. Back up NFO sidecars before applying changes. |
| **Watch a short excerpt** | Filter Shorts, set length, repeat, swipe, see Up next or refresh the feed. Preview cards on hover and generate trailers, teasers and scene collages on the PC. |
| **Tune playback** | Switch tracks, subtitles, chapters, speed and picture controls. Set buffer limits and cache size. Press **F11** for fullscreen with reversible Windows priority changes. |
| **Compare video effects** | In the Windows enhancement workbench, preview filters, compare paused frames, try upscaling shaders and export a separate copy. |
| **Make it yours** | Change layouts and palettes, customize Home shelves and install trusted declarative plugins. Review viewing statistics, storage, backups and account settings. |
| **Stream privately** | Host either PC library in the background. Sign in on Android over Wi-Fi or Tailscale. Choose original quality or let the PC convert supported streams. |

[Explore the feature encyclopedia](docs/Feature-encyclopedia.md) · [How the player and server work](docs/Developer-guide.md) · [About the editions](docs/About.md)

## System requirements

The Windows figures below are practical starting points. The project has no certified minimum CPU, RAM or GPU benchmark.

| Component | What to use |
| --- | --- |
| **Windows** | x64 desktop. Tested on Windows 10 Pro x64. Prefer a supported Windows 11 x64 installation with current graphics drivers. |
| **Processor and memory** | Start with a recent four-core x64 CPU and 8 GB RAM. Plan for 16 GB or more when generating previews, converting video or running multiple decoders. |
| **Storage** | Allow 2 GiB free per PC edition for download and extraction. The extracted app occupies about 1 GiB. Budget separately for media, caches, previews and exports. An SSD helps catalog work. |
| **Graphics** | A compatible integrated or discrete GPU can decode supported formats. Software decoding needs enough CPU capacity for the source resolution, codec and frame rate. |
| **Optional PC server** | Python 3 with Tk, `aiohttp`, `psutil` and OpenSSL. Git for Windows can supply OpenSSL. Use a trusted LAN or Tailscale. Leave upload capacity above the stream's peak bitrate. |
| **Android** | Android 13 or later (API 33+), Android System WebView and a compatible device decoder. Local playback works without Windows. |

## GPU decoding

**GeForce RTX 50 series is expected to work on a compatible Windows PC.** NVIDIA documents [hardware video decoding on RTX 50 series](https://blogs.nvidia.com/blog/generative-ai-studio-ces-geforce-rtx-50-series/). This release has not been tested on that GPU family. File format, profile, bit depth, driver and the bundled player all affect the result.

1. Open **More → Settings → Desktop resource usage**. Set **Video decoding (movies and episodes)** to **Hardware when supported (recommended)**. Click **Apply playback settings** and open a video.
2. Return to that panel to read the last decoder. Both Windows editions reported `d3d11va-copy` on a 640 × 360 H.264 test clip with `auto-safe`. That identifies a Windows hardware decoding method. It doesn't identify the GPU model.
3. On a dual-GPU PC, check **Task Manager → Performance → GPU → Video Decode** for each adapter during playback. To prefer a discrete GPU, set the edition's EXE to **High performance** under **Windows Settings → System → Display → Graphics** and restart it. Windows and the driver still control adapter selection.

Shorts use automatic decoding. If a movie glitches, try **Software (CPU) for troubleshooting** and reopen it. F11 changes window and process priority settings. It does not select an RTX card or enable hardware encoding.

[![SHIHARFLIX desktop decoder and cache settings](docs/images/decoder.png)](docs/images/decoder.png)

[Player settings source](web/index.html#L710-L723) · [mpv hardware decoding](https://mpv.io/manual/stable/#options-hwdec) · [Windows GPU preferences](https://support.microsoft.com/en-us/windows/hardware/display-graphics/optimizations-for-windowed-games-in-windows-11) · [Task Manager GPU graphs](https://devblogs.microsoft.com/directx/gpus-in-the-task-manager/)

## Performance

**Cast-credit requests took about 78% less time** after the PC gateway started reading cast data while fetching the signed-in user's allowed movies. The gateway also avoids launching a separate process for each lookup.

![Median cast-credit latency fell from 381.8 ms to 85.4 ms on SHIHARFLIX and 82.7 ms on HARSHIFLIX. Library medians were 76 and 79 ms, movie details 23 and 28 ms.](docs/images/timings.svg)

These measurements used a single PC, a local TLS connection and the same isolated catalog. The charts measure server response time. They cannot predict frame rate, playback startup, mobile data performance or a specific GPU's speed. [Test method and limitations](docs/Developer-guide.md#performance-and-checks)

## Security and privacy

The PC holds the catalog, account records and playback history. Optional provider searches send information to the provider you select. The phone gateway uses TLS, checks pairing and account access, and issues a time-limited session.

Keep sharing private. Avoid public port forwarding. Approve only your devices, restrict access and stop the server when you finish. Review [data storage, network precautions and checksum verification](SECURITY.md).

## FAQ

<details>
<summary><strong>Which download do I need? Can I install both Windows editions?</strong></summary>

Choose HARSHIFLIX for the general interface or SHIHARFLIX for the extended tools. Each ZIP contains a complete desktop app. Extract them separately. Run one server at a time. The runtime ZIP is for developers. A new scan indexes files but does not migrate old accounts, favourites or bookmarks.

</details>

<details>
<summary><strong>How do I choose between temporary buffering and Direct Play?</strong></summary>

Under **More**, tap the displayed mode to switch for the next native video or Short. Temporary buffering targets about 18 seconds of read-ahead in a rolling file capped at 24 MiB. Pause retains it. Switching, stopping or closing releases it. Direct Play reads on demand using up to three 128 KiB network pages in RAM. Neither mode eliminates decoder memory or guarantees uninterrupted playback.

</details>

<details>
<summary><strong>Why does my phone still buffer? Which player is active?</strong></summary>

The embedded Android MediaPlayer handles eligible original streams. Try temporary buffering on unreliable Wi-Fi. Check PC upload speed and drive activity. Try Smooth quality for a compatible conversion or switch to the web player. Converted HLS streams, promos and previews use web playback. Files opened through **On this phone** use VideoView.

</details>

<details>
<summary><strong>Can I watch away from home with the PC app closed?</strong></summary>

Yes. Leave the PC awake with the background server running. Connect both devices to your private Tailscale network and pair with the PC's Tailscale address. Local files on the phone work independently. Testing covered an Android 13 emulator and local connections. Physical phones and off-site streaming remain unverified.

</details>

<details>
<summary><strong>Does F11 close other apps? How do I reduce stutter?</strong></summary>

F11 requests higher priority for the player and lower priority for eligible background processes. It tracks the changes for restoration on exit and leaves applications open. Windows may decline individual changes. Try one preview worker, Single player for Shorts and a 512 MiB playback cache per decoder. Pause background exports during playback.

</details>

## Roadmap

| Milestone | Status |
| --- | --- |
| Windows general and extended editions, Android companion, private server, guides and tests | [v1.2.0](https://github.com/RP765-ux/Flix-Media-Hub/releases/tag/v1.2.0) |
| Full poster fit, readable titles, touch controls and cross-skin tests | [v1.2.1](https://github.com/RP765-ux/Flix-Media-Hub/releases/tag/v1.2.1) |
| Physical Android device checks and off-site streaming tests | Open testing priorities, no date scheduled |

[Record a Windows bug](https://github.com/RP765-ux/Flix-Media-Hub/issues/new?template=windows.yml) · [Record an Android or streaming bug](https://github.com/RP765-ux/Flix-Media-Hub/issues/new?template=android.yml) · [Browse known issues](https://github.com/RP765-ux/Flix-Media-Hub/issues)

Reports help other users find limitations and workarounds. There is no commitment to respond or ship a fix. Keep sensitive information out of public issues.

## Inspiration and credits

- **Personal media libraries** · [Jellyfin](https://jellyfin.org/), [Plex](https://www.plex.tv/your-media/) and [Kodi](https://kodi.tv/) inspired the self-hosted library and media-center experience.
- **Browsing and playback** · The [layout selector](web/app.js#L926-L997) includes designs inspired by Netflix, Prime Video, HBO Max, JioHotstar and Apple TV. YouTube Shorts inspired the swipe-through clip experience.
- **Themes** · The [skin credits](web/skins.css) reference Awesome Jellyfin, Arctic Zephyr, Arctic Fuse, Ultrachromic, Monochromic, ElegantFin, Jellyfish, FTV, Estuary, Confluence, Metropolis, Aeon Nox SiLVO, Transparency!, Catppuccin, Evergarden, GlassFin and JellySkin.
- **Technology** · Qt, Qt WebEngine, libmpv, FFmpeg, SQLite, Python, HLS.js, Android platform players and VapourSynth. See [third-party notices](THIRD_PARTY.md) for dependencies, shaders and licenses.

Flix Media Hub is an independent personal project. These references describe design influences. No affiliation, endorsement or commercial streaming catalog is included.

## Build and documentation

[Illustrated handbook](docs/Illustrated-Handbook.pdf) · [User guide](docs/User-guide.md) · [Developer guide](docs/Developer-guide.md) · [Feature encyclopedia](docs/Feature-encyclopedia.md) · [Release notes](RELEASES.md)

<details>
<summary><strong>Build from the repository and run the tests</strong></summary>

The Windows build needs CPython 3.14 and the [matching Windows runtime ZIP](https://github.com/RP765-ux/Flix-Media-Hub/releases/download/v1.2.0/Flix-Runtime-Windows-x64.zip) in `dist`. It contains precompiled components whose full upstream source is unavailable here. The Android build runs independently using JDK 17, Android SDK Platform 35 and Build Tools 35.0.0. Set `JAVA_HOME` and `ANDROID_SDK_ROOT`.

```powershell
python -B build.py
python -B android/build.py
python -B tests/android_network.py
powershell.exe -NoProfile -File tests/test-media.ps1
```

Choose a fresh folder for a repeat Windows build with `python -B build.py --out dist/next`. Keep your Android signing key outside the repository. Review the [component notices](THIRD_PARTY.md) before redistribution.

</details>
