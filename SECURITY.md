# Security and privacy

[Flix Media Hub](README.md) · [Release files](https://github.com/RP765-ux/Flix-Media-Hub/releases/tag/v1.2.0) · [User guide](docs/User-guide.md)

> [!WARNING]
> **No version receives security fixes.** v1.2.0 is the first and final release. Use trusted media, keep your operating system and drivers current, and leave the server off when you don't need it. If you need a maintained network service, choose one that receives security patches.

## Verify a download

Download the ZIP or APK and [SHA256SUMS.txt](https://github.com/RP765-ux/Flix-Media-Hub/releases/download/v1.2.0/SHA256SUMS.txt) from the same release. In PowerShell, open the downloads folder and run the following command with the filename you chose.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\HARSHIFLIX-Windows-x64.zip
```

Compare the full hash against the line for that file. Letter case is irrelevant. If they differ, stop and check the source. The checksum helps detect damaged or mismatched files. It cannot establish who created the software or guarantee that it is safe. The Windows packages include [precompiled components](THIRD_PARTY.md).

## Keep the server private

1. Choose a unique PC account password. Use a separate, non-administrator account for routine playback where possible. Treat setup tokens and pairing QR codes like passwords.
2. Use a trusted home network or an approved private Tailscale connection. Never forward TCP port 8444 to the public internet. Avoid public tunnels and open Wi-Fi.
3. For remote access, enable [device approval](https://tailscale.com/docs/features/access-control/device-management/device-approval) and review [network access rules](https://tailscale.com/docs/features/access-control/acls). Limit connections to the intended devices and the PC's server port. Joining a private network alone does not specify which devices may reach each other.
4. Compare the pairing details on the phone with the PC before entering credentials. Stop if the identity changes unexpectedly. Run `Stop Media Server.bat` when finished. Closing the desktop window can leave an independently started server running.

## Data and connections

| Location | What to protect |
| --- | --- |
| PC | The portable data folder can contain account records, library paths, viewing history, generated images, cached media and settings. Restrict access to the folder and its backups. Stop the server and desktop app before copying the data. |
| Mobile gateway | The [gateway](windows/android_pc/gateway.py) uses TLS 1.2 or higher, checks the pairing code and signs in through the PC backend. It keeps the backend cookie on the PC and issues a session token with a four-hour lifetime. The [Android client](android/app/src/main/java/local/scenehub/mobile/Connection.java) checks the certificate fingerprint against the pairing information. |
| Android | **Remember this PC** encrypts [pairing information](android/app/src/main/java/local/scenehub/mobile/Pairing.java) using a key in Android Keystore. It does not save the PC password. On shared phones, leave it off and disconnect after playback. Local favourites and resume points can remain on the device. |
| Video buffers | Temporary buffering uses a rolling file up to 24 MiB. Direct Play uses in-memory network pages. These settings apply to eligible native streams. Web playback, thumbnails and operating-system caches are separate. |
| External services | Metadata lookups and artwork downloads can reveal search terms, media identifiers or your network address to providers. Use local metadata to avoid provider searches. Tailscale is an optional separate service. |

## Public issues and sensitive problems

[GitHub issues](https://github.com/RP765-ux/Flix-Media-Hub/issues) are public. Use a fictional title and copy only the few relevant lines of an error. Exclude private media, library exports, passwords, API tokens, addresses, account names, full paths, setup files and pairing information. Check every screenshot before attaching it.

There is no monitored private security channel or patch schedule for this project. Do not publish vulnerability details or secrets in a public issue. If a secret was exposed, revoke or rotate it, stop sharing and remove access from affected devices. If you suspect an unsafe component, discontinue the affected feature.
