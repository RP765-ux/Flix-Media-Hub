# User guide

[Project overview](../README.md) · [Illustrated handbook](Illustrated-Handbook.pdf)

## Start your first library

Keep each Windows edition in its own writable folder. Extract the entire archive before you run the executable.

![Windows home with a demonstration title](images/home.png)

### 01   Create the first account

Open HARSHIFLIX.exe or SHIHARFLIX.exe. Copy the one-time token from the setup window into the administrator form. Choose a unique password and complete setup. Future visits use that account.

### 02   Index a small folder

Open More, then Settings and Library roots. Add a folder containing a few titles. Choose Scan beside that root. Return to Movies or TV Shows and check that titles open and the expected episodes appear.

### 03   Play a scene

Open Details, select a scene, then press Play. Back returns to the previous view. Use Continue watching to resume. If nothing appears, confirm the drive is mounted before you rescan.

### Moving from an earlier installation

Keep the original installation and its data folder as a backup. The new PC builds start separately. Add the same media roots to reindex files. Existing bookmarks, account records and favourites are not transferred by a folder scan.

## Build a useful catalog

A quick review before applying metadata prevents the wrong artwork or cast from spreading through the library.

**Review a match**  ·  Find a folder → Check year + cast → Apply artwork

### Choose the right provider

Open More and Metadata scraper. In HARSHIFLIX, enter your TMDB read access token and save provider settings. In the private Windows edition, pick the source that matches your records. A token is only needed for features that call that provider.

### Start with one title

Search one movie folder, then compare the title, year, runtime and cast. Check whether the proposed record is a movie or an episode. Skip uncertain matches. Applying metadata can change local artwork and NFO files, so back up hand-edited records first.

### Correct a mismatch

Use Custom metadata when a provider cannot identify a title. Search existing local actors before creating another profile. Add an alias if two spellings refer to the same person. Review the title again after saving.

### Scale up in batches

Select related folders, choose your match thresholds, run a small batch and inspect the results. Low scores and close alternatives need review. During playback, avoid starting a large preview-generation job on a slow drive.

### Use a reviewed collection at work

HARSHIFLIX simplifies built-in terminology and sources. Imported titles, pictures, filenames and embedded metadata remain under your control. It does not inspect media for suitability.

## Organize scenes and images

Follow one example from a title to a scene, a saved range and a gallery that you define yourself.

**An example bookmark**  ·  Orbit Workshop → Episode 2 → 00:42 to 00:55

### Save a precise moment

During playback, open Positions & moments. Add a position such as Wide shot. Seek to 00:42, choose the start, then set the end at 00:55 and save the mark. Play the saved range to verify the cut. The original video stays intact.

### Find it later

Use search to find the name or ID. Open a matching item to see its saved scene times. Catalog entries with no marks can still be organized. Match related entries when two sources describe the same item. The source selector is populated from imported records.

### Make a collection

Create a collection for your project and add titles or linked clips. Use favourites for individual items you return to often. Shuffle a collection when you want a different order while keeping the same selection.

### Create your first image category

Open Actor Image Library. Enter Headshots under Add a custom category / field and click Create field. Choose an actor and the new category, then select images. Adding images becomes available after a category exists.

### Search and maintain galleries

Search by actor, category, filename or generated identifier. The movie gallery is separate. Before deleting a selection, check the item count and the active filters. Keep backups of original photos.

## Pair a phone with your PC

You can run the Windows server with the desktop window closed. The phone needs the PC to stay awake and its media drives to remain available.

<img src="images/login.png" width="285" alt="Pair a phone with your PC">

### 01   Start the server

Finish PC setup first. Close the desktop app and run Start Media Server.bat. Choose your home adapter, then Start server. For independent background use, start with the desktop closed.

### 02   Check the identity

Scan the QR with your camera. You can also type the address and the six groups of the pairing key. Compare the displayed key with your PC before entering your PC account details.

### 03   Sign in

Remember this PC stores an encrypted pairing key. The app still asks for your account password. On shared phones, leave this option off. Use Forget saved PC to remove a remembered key.

### 04   Keep watching

Choose Hide. Run the Start file again to reopen the controls. To disconnect one phone, use More and Disconnect. Stop Media Server.bat ends sharing for all phones.

## Choose how video loads

Open More and tap the row showing the current mode. The change takes effect with the next native video or Short.

<img src="images/menu.png" width="285" alt="Choose how video loads">

### Temporary buffering

Choose this on variable Wi-Fi. The phone reads ahead toward 18 seconds at the estimated bitrate, subject to a 24 MiB limit. Pausing retains the buffer. Changing videos, leaving playback or closing the app releases it.

### Direct Play

Choose this to avoid temporary video files. The player requests bytes as Android needs them. Up to three 128 KiB network blocks in RAM handle repeated reads. Network and decoder memory are still necessary.

### Quality is separate

Original sends source bytes. Smooth 480p asks the PC to prepare a compatible excerpt. The first conversion can take several seconds. The next Short starts at Original.

### If the switch is missing

Select Use Android player in More. The web player manages its own buffering for HLS conversions, previews and promos. On this phone plays local files independently of the PC.

## Watch away from home

Pair using the Tailscale address while you can still see the PC. A pairing made with a home address will not switch networks automatically.

**Private route**  ·  Approved phone → Tailscale → PC on TCP 8444

### Prepare both devices

Install Tailscale on Windows and Android. Sign in to the same private network. In the Tailscale admin console enable device approval, review connected devices and approve the phone and PC. Check access rules if you share your network.

### Choose the private address

In Start Media Server.bat, click Refresh. Choose the Tailscale-only option and keep Tailscale checked. Start the server, then choose the away-from-home address above the QR. Pair each phone separately.

### Test before travelling

Turn off Wi-Fi on the phone. With Tailscale active, open a title over mobile data and seek to the middle. If the picture stalls, try a lower quality. Your PC upload speed, available mobile bandwidth and server conversion capacity all affect playback.

### Know when to reconnect

The app session lasts up to four hours. Sign in again when it expires. Restarting the server rotates the pairing key. A changed network address can stop sharing. If the server attached to a running desktop, closing that desktop also ends the session.

### Protect your network

Keep the server private. Do not expose the raw application port through the router. See the official installation and device approval links in the repository.

[Get Tailscale](https://tailscale.com/download) · [Manage device approval](https://tailscale.com/docs/features/access-control/device-management/device-approval)
