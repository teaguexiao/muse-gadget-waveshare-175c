# muse-gadget-waveshare-175c

English | [简体中文](README.zh-CN.md)

Muse firmware for the round **Waveshare ESP32-S3-Touch-AMOLED-1.75C**, based on the official
[meta/muse-gadget-sdk](https://github.com/meta/muse-gadget-sdk).

> **This is a personal hobby project, not a Meta product.** It isn't affiliated with, endorsed by or supported by Meta
> or Waveshare.

> [!IMPORTANT]
> **Back up the original firmware before you flash for the first time.** Flashing carries risk; see [Flash](#flash).
>
> The features below are already in use on the author's own 1.75C. This public copy was then merged with newer upstream
> code and tidied up. The merged version compiles and passes its tests on a computer, but it hasn't been flashed to the
> board again yet.

[Changes from upstream](CHANGES.md) · [Syncing with upstream](SYNCING.md) · [Upstream README](../README.md)

## Read this first

1. **It supports one board only: the ESP32-S3-Touch-AMOLED-1.75C** (ESP32-S3, 32 MB flash, 8 MB PSRAM). For any other
   board, use the official repository.
2. **Use your own SDK token.** Get one at [gadgets.muse.ai](https://gadgets.muse.ai/settings/sdk-tokens), and read the
   [Gadget SDK Terms](https://gadgets.muse.ai/sdk-terms) before you use it. In short:
   - it's for personal, non-commercial use, with your own Muse account only;
   - don't publish or share the token, or any firmware image, build directory or NVS backup that contains it;
   - don't sell a device that holds a token, list one publicly or use one in a promotion;
   - don't suggest that Meta made or endorses the device.

   This is only a summary; the terms themselves apply.
3. This repository contains source code only: no prebuilt firmware and no tokens.

## What it adds

| Feature | What it does |
|---|---|
| Automatic choice of Wi-Fi or phone | Uses Wi-Fi at home. Out of Wi-Fi range, or on Wi-Fi that can't reach Muse, a talk press goes through the Muse app on your phone over Bluetooth instead (the screen says "Via phone") |
| Replies in Muse's own voice over Wi-Fi | Speaks the reply to a voice note in Muse's own voice, with captions alongside. If no speech is available, it shows the text only |
| 24 px Simplified Chinese captions | Noto Sans SC (the same design as Source Han Sans), covering GB2312, levels 1 and 2 of China's Table of General Standard Chinese Characters, and some characters used in names |
| Muse stays in place | With the larger Chinese font, Muse and the English captions stay where the official Wi-Fi build has them |
| Gateway and DNS per network | On a Wi-Fi network you choose, routes the gadget through another router on the same LAN. Stored separately, so pairing again keeps it; clear it before you give the gadget away |
| Phone setup comes first | When you start setup from the phone, background retries give way. If setup fails, the screen says why |
| Wi-Fi switch | Changes on screen as soon as the tap lands, and no longer flips back by itself |
| Voice notes handed to the phone | A note that couldn't be sent over Wi-Fi, and that Muse certainly didn't receive, is sent through the phone instead |
| Network diagnostics | The serial commands `>net.check` and `>net.renew` |

[CHANGES.md](CHANGES.md) goes through it file by file.

**Where the voice comes from:**

- Over Wi-Fi, the gadget fetches speech (MP3) from your own Muse and plays it. The official ESP32 firmware doesn't
  include this at the moment. The official Linux SDK does, through the same endpoint (`LinkSession.stream_tts()`). With
  no speech available, or with the speaker off, you get text only.
- Over Bluetooth, the official app on your phone supplies the voice.
- Upstream is discussing a move of the Linux SDK to a new speech endpoint
  ([PR #879](https://github.com/meta/muse-gadget-sdk/pull/879), `POST /api/gadget/voice/speak`). Once that is merged,
  this project has to follow; until then it stays with the current one.

## Status

The features here are already in use on the author's own 1.75C, with the version before the merge. This public copy has
the same features. It was then merged with newer upstream code, changes that were only for local use were left out, and
a few things were fixed in review. The merged version compiles, fits its partition and passes the related tests on a
computer, but **it hasn't been flashed to the board again yet**, so there is no release tag for now. If you flash it,
please open an issue and say how it went.

Used or tried on the author's 1.75C, with the version before the merge:

- talking to Muse through the phone over Bluetooth, including with the phone locked;
- talking to Muse after turning Wi-Fi off, and after turning it on again;
- Chinese on the screen, and where Muse sits;
- the Wi-Fi switch in Settings: 10 taps simulated by a program, each taking effect at once (not finger taps; for those,
  see [Everyday use](#everyday-use));
- on Wi-Fi that can't reach Muse, a talk press going through the phone and getting a spoken reply;
- with the chosen gateway down, a message on the screen and no switch to the main router;
- Muse's position while idle, recording, sending and replying;
- 12 minutes of continuous use over Wi-Fi, with 19 voice notes and spoken replies, no gaps in the audio and no restarts;
- replies shown as Chinese captions with the sound muted.

Covered by tests on a computer only, not checked on hardware:

- the chosen gateway surviving a new pairing, Reset pairing and forgetting the network;
- phone setup coming first, and the messages when setup fails;
- handing an already recorded note from Wi-Fi to the phone;
- `>talk_first=phone` (phone first);
- long-term use and battery life.

## Known limitations

- No live calls over Wi-Fi.
- No over-the-air updates. Updates over Wi-Fi and Bluetooth are turned off so that official firmware doesn't replace
  your own build. You update by flashing over USB, and you have to merge upstream's security fixes yourself.
- No Opus. Voice over Bluetooth uses SBC or LC3.
- The main screen is the official Wi-Fi build's, so it lacks the official Bluetooth build's Call button, Status page,
  personal avatar screen and **passcode lock**. If you need those, use the official firmware.
- Only characters in the built-in Chinese font are shown. Characters used only in Traditional Chinese, and Korean,
  appear as boxes.
- Over Bluetooth you get either sound or captions, not both: in our test, a spoken reply showed no captions. Whether
  captions appear with the sound muted hasn't been tested.
- Over Wi-Fi there is a wait between releasing the button and hearing the reply. In 19 measured rounds the fastest was
  3.3 seconds, the median 4.2 and the slowest 19; the other 18 were all within about 6 seconds.
- Turning Wi-Fi off shows at once, but if a request is in progress the actual disconnection can take ten to twenty
  seconds.

## Build

You need **ESP-IDF v6.0.3** on macOS or Linux. See
[upstream's instructions](../esp32/README.md#1-install-esp-idf-v603) for the prerequisites; in brief:

```sh
git clone -b v6.0.3 --recursive https://github.com/espressif/esp-idf.git ~/esp/esp-idf-v6.0.3
~/esp/esp-idf-v6.0.3/install.sh esp32s3
```

Then build. Run the first line in every new terminal:

```sh
. ~/esp/esp-idf-v6.0.3/export.sh
git clone https://github.com/teaguexiao/muse-gadget-waveshare-175c.git
cd muse-gadget-waveshare-175c
.github/175c/build.sh
```

The default branch is `waveshare-175c`. The firmware ends up in `esp32/build-175c/`, and
[build.sh](175c/build.sh) lists the configuration it uses. If the build is too much for your computer, limit the number
of parallel jobs with `JOBS=4 .github/175c/build.sh`.

## Flash

Before you start:

- In a new terminal, run `. ~/esp/esp-idf-v6.0.3/export.sh` first, or `python` won't find esptool.
- Find the port: `/dev/cu.usbmodem*` on macOS, `/dev/ttyACM*` on Linux. Replace `PORT` with it below.
- If Linux denies access to the port, add yourself to the `dialout` group (`uucp` on some distributions) and log in
  again.

Run all the commands below from the `esp32` directory:

```sh
cd esp32
```

**1. Back up the original firmware.** Always do this before the first flash. It reads the whole 32 MB:

```sh
python tools/flash_backup.py waveshare-s3-175c --chip esp32s3 -p PORT -b 460800
```

If reading stops partway with an error such as `Serial data stream stopped`, change `460800` to `115200` and try again.
We saw this with one board and one Mac: reads at 460800 and 921600 both broke off, and only 115200 was reliable, taking
about 47 minutes for the whole chip. The tool doesn't lower the speed by itself and can't resume, so a failed read
starts over; it never leaves a partial backup behind. Writing at 460800 gave us no trouble.

The backup goes to `~/.local/share/muse-gadgets/backups/`. It holds data specific to your board, and credentials if the
board was ever paired, so don't share it.

**2. Write the firmware:**

```sh
(cd build-175c && python -m esptool --chip esp32s3 -p PORT -b 460800 write-flash "@flash_args")
```

Flashing keeps any existing pairing and Wi-Fi settings. If it can't connect, first close any program that is using the
serial port. If that doesn't help, enter download mode by hand
([Waveshare's FAQ, in Chinese](https://docs.waveshare.net/ESP32-S3-Touch-AMOLED-1.75C/FAQ)):

1. Cut the power completely: unplug USB, and if a battery is connected, power the board off too.
2. Hold BOOT while you plug USB back in, then release it.
3. The board doesn't leave download mode by itself after flashing: cut the power and turn it on again.

The board has only two buttons, both on its side: PWR above and BOOT below. There is no RESET button.

If the board ran other firmware before and doesn't start properly after flashing, you can erase it with
`python -m esptool --chip esp32s3 -p PORT erase-flash` and flash again, but **only once you're sure the backup
succeeded**: this deletes everything on the board.

**3. Store your SDK token.** Open the serial monitor:

```sh
idf.py -B build-175c -p PORT monitor
```

The log keeps scrolling and what you type isn't shown; that's normal. Type or paste this line and press Enter, with
your own token in place of `YOUR_TOKEN`:

```text
>sdk_token=YOUR_TOKEN
```

The board answers `@sdk_token ok` and restarts. The token is stored on the board, not in the firmware files. Press
`Ctrl-]` to leave the monitor.

## Pair

1. In the Muse app, turn on **Allow community devices** under **Settings > Devices > Developer mode**.
2. Under **Settings > Devices**, tap **+** in the top right and pick the device whose name starts with
   `MuseGadget-W175-`.
3. When the gadget asks you to confirm, follow the instructions on its screen.
4. Choose your Wi-Fi network in the app and enter the password. The gadget restarts when it's done.

If you're coming from the official Wi-Fi-only firmware, the old pairing is removed and you need to pair once more.

Pairing involves no manufacturer verification and can't stop an active man-in-the-middle attack, so do it on a network
you trust.

## Everyday use

- **Talk:** hold the upper button, speak, and release to send.
- **Lower button:** a short press turns the screen off or on; holding it for 1.5 seconds powers the gadget off.
- **Change screens:** swipe left or right to move between the latest reply, the main screen and Settings.
- **Volume:** drag up or down on Muse. Dragging to zero mutes the sound, and replies then appear as captions.
- **The Wi-Fi switch in Settings:** its touch area is fairly small, so a finger sometimes needs a few tries. Aim for the
  switch itself.

For more, see upstream's [guide to the buttons and gestures](../esp32/devices/guides/muse-waveshare-s3-175c.md).

The top of the main screen shows which way your next message will go:

| Label | Meaning |
|---|---|
| Ready | Over Wi-Fi |
| Via phone | Over Bluetooth through your phone, which needs the Muse app installed and signed in |

To try the phone first, send `>talk_first=phone` over serial. `>talk_first=wifi` changes it back, and `>talk_first` on
its own shows the current setting.

## Choose a gateway and DNS server

Send these over serial. The addresses are examples; use your own network name and LAN addresses:

```text
>wifi_route={"ssid":"MyWiFi","route":{"gateway":"192.0.2.2","dns":"192.0.2.2"}}
>wifi_route={"ssid":"MyWiFi"}
>wifi_route={"ssid":"MyWiFi","route":{"type":"off"}}
```

They set, show and clear the setting, in that order. `>wifi_routes` lists all of them, and `>wifi_routes=clear` clears
them all at once. The gateway must be on the same subnet as the gadget, or it's ignored. If the gateway is down, the
gadget keeps waiting for it and says so on the screen; it doesn't switch to the main router. This is only a LAN routing
setting. It doesn't change the conditions for using Muse, so follow your local laws and Muse's terms.

**Clear these before you give away or lend the gadget.** They contain your Wi-Fi name and LAN addresses, and
Reset pairing, unpairing and forgetting the network all leave them in place. Send `>wifi_routes=clear`, then use Reset
pairing in Settings. To wipe everything properly, erase the whole chip with the `erase-flash` command above and flash
again: an ordinary clear only marks data as deleted, so old contents can remain in flash. It's also the only one of
these that removes the SDK token.

`>net.check` checks the current gateway and DNS server and whether Muse's servers can be reached.

## Go back to other firmware

- **Official Muse firmware:** pick this board in the
  [official web flasher](https://meta.github.io/muse-gadget-sdk/), or build the upstream repository's `main` branch
  yourself.
- **The board as it was before you flashed it:** write your own backup back, from the `esp32` directory:

  ```sh
  python -m esptool --chip esp32s3 -p PORT -b 460800 write-flash 0 BACKUP_FILE.bin
  ```

- **No backup? Waveshare's published factory firmware:** download a file with `FactoryOnly` in its name from the
  [firmware directory](https://github.com/waveshareteam/ESP32-S3-Touch-AMOLED-1.75C/tree/main/firmware) of Waveshare's
  repository, then follow the instructions there: erase first, then write it at `0x0`. It's a generic factory image and
  **doesn't contain your board's own data** (its earlier settings, pairing and so on), so it's no substitute for a
  backup. We haven't tried this ourselves.

## Follow upstream

`main` only mirrors upstream; all changes are in `waveshare-175c`. [SYNCING.md](SYNCING.md) describes how to sync.

## License

The code is provided under the [Apache License 2.0](../LICENSE), and copyright stays with the respective authors.
Upstream files that were changed say so at the top and are listed in [CHANGES.md](CHANGES.md). Third-party content has
its own licenses, listed in full in the [upstream README](../README.md#license); the official Jollybot avatar isn't
covered by the Apache License.

The font added here, `muse_font_cjk_sc_24.c`, is a subset of Noto Sans SC Medium 2.004. It's copyright Adobe and
provided under the SIL Open Font License 1.1; see
[LICENSE-noto-cjk.txt](../esp32/components/muse/fonts/LICENSE-noto-cjk.txt).

The code that requests speech is adapted from
[bowwow-muse-ai-stick](https://github.com/bowwowxx/bowwow-muse-ai-stick) (Apache-2.0), credited in
`muse_chat_session.cpp`.

The Apache License covers the code only. It gives no right to use the Muse service or an SDK token; the
[Gadget SDK Terms](https://gadgets.muse.ai/sdk-terms) govern those. Muse, Meta and Waveshare are trademarks of their
respective owners.
