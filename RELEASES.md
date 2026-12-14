# Release notes

> [!IMPORTANT]
> **[v1.2.0](https://github.com/RP765-ux/Flix-Media-Hub/releases/tag/v1.2.0) is the first and final release.** GitHub marks it as a pre-release. Development has ended. There will be no more features, bug fixes or security patches. Read the [security guidance](SECURITY.md) before enabling the optional server.

## Windows editions and Android 1.2

- HARSHIFLIX for Windows uses Mount Kailash, local records and TMDB. Additional provider tools and specialized profile fields are removed from the visible interface.
- SHIHARFLIX for Windows uses Mount Everest and retains the full metadata workflow.
- Both editions start with an empty actor-image category list. The position-source filter follows the loaded catalog. The fullscreen helper recognizes the edition executable.
- SHIHARFLIX for Android uses the green landscape artwork. The app keeps the earlier Android package identity for signed upgrades. The native player can switch from rolling read-ahead to on-demand Direct Play.
- The phone gateway reads cast data in the same process and retrieves the permitted movie list concurrently. Every response is filtered by the account’s current movie IDs.

## Installation and upgrades

Choose a fresh Windows folder for each release. Keep the previous folder and its data backup until you have checked your library. Windows packages include the host, backend, tools and player libraries. They do not include media, an administrator account or a migration of older application data.

An existing Android installation can accept an update signed with the same key. If the phone reports a conflicting signature, confirm the origin of both packages before changing installations. Removing an installation may discard local favourites, resume positions and saved pairing information.

## Release checklist for maintainers

1. Run the media and network tests in the README. Build from a reviewed source tree into a clean output directory. Retain the exact runtime used in the build.
2. Test extracted copies in a separate location. Confirm setup, choice of provider, a user-created category and F11 entry and exit. Test a phone on home Wi-Fi and on mobile data with approved network access.
3. Review third-party notices and ensure redistribution permissions, source obligations and artwork rights are covered before publication.
4. Check that the source tree and archives contain no account records, media, keys, logs or data directories from a running installation. Keep the application signing key and password private.
5. Commit the reviewed source. Attach each Windows ZIP, the Android APK, the runtime archive for builders and SHA256SUMS.txt as release assets. Never package the directory you have been using to watch media.
6. After downloading a release asset on Windows, compare its hash with the digest in SHA256SUMS.txt.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\SHIHARFLIX-Android.apk
```

The desktop server offers private network access. Device approvals and Tailscale policies are configured by the network owner. The developer guide describes the emulator and local API checks, including untested conditions.
