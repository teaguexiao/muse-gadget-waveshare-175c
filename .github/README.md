# muse-gadget-waveshare-175c

English | [简体中文](README.zh-CN.md)

Muse firmware for the round **Waveshare ESP32-S3-Touch-AMOLED-1.75C**, based on the official
[meta/muse-gadget-sdk](https://github.com/meta/muse-gadget-sdk).

> **This is a personal hobby project, not a Meta product.** It isn't affiliated with, endorsed by or supported by Meta
> or Waveshare.

> [!IMPORTANT]
> **Back up the original firmware before you flash for the first time.** Flashing carries risk; see [Flash](#flash).
>
> The author's own 1.75C now runs this public code. Not everything has been tried on the board, though:
> [Status](#status) says what has and what hasn't.

[Changes from upstream](CHANGES.md) · [Syncing with upstream](SYNCING.md) · [Upstream README](../README.md)

## Read this first

1. **It supports one board only: the ESP32-S3-Touch-AMOLED-1.75C** (ESP32-S3, 32 MB flash, 8 MB PSRAM). For any other
   board, use the official repository.
2. **Use your own SDK token.** Get one at [gadgets.muse.ai](https://gadgets.muse.ai/settings/sdk-tokens), and read the
   [Gadget SDK Terms](https://gadgets.muse.ai/sdk-terms) before you use it. In short:
   - it's for personal, non-commercial use;
   - don't publish or share the token, or any firmware image, build directory or flash backup that contains it;
   - don't sell a device that holds a token, list one publicly or use one in a promotion;
   - you may give a few devices to people you know, within the limits in section 2 of the terms. They pair with their
     own Muse account, and you tell them first what the device does with their data;
   - don't suggest that Meta made or endorses the device.

   This is only a summary; the terms themselves apply.
3. This project publishes no prebuilt firmware and no tokens. You build it yourself.

## What it adds

| Feature | What it does |
|---|---|
| Automatic choice of Wi-Fi or phone | Uses Wi-Fi while Muse can be reached over it. When it can't, and your paired phone is connected over Bluetooth, a talk press goes through the Muse app instead (the screen says "Via phone") |
| Replies in Muse's own voice over Wi-Fi | Speaks the reply to a voice note in Muse's own voice, with captions on the screen. If no speech comes, or it stops partway, the captions go on without it |
| 24 px Simplified Chinese captions | Noto Sans SC (the same design as Source Han Sans), covering all the hanzi of GB2312 and of levels 1 and 2 of China's Table of General Standard Chinese Characters, and some more used in names |
| Same layout | With the larger Chinese font, the avatar and the English captions stay where the official Wi-Fi build has them |
| Gateway and DNS per network | On a Wi-Fi network you choose, routes the gadget through another router on the same LAN. Stored separately, so pairing again keeps it |
| Phone setup comes first | Once the gadget asks you to confirm setup from the phone, background retries wait until it's done. If it fails, the screen shows a message, with the reason where it's known |
| Wi-Fi switch | Changes on screen as soon as the tap lands; the connection itself may take a little longer to close |
| Voice notes handed to the phone | A note that Wi-Fi couldn't deliver goes through the phone instead, unless Muse may already have it. If the phone drops out partway, the note is kept for you to decide |
| Louder speaker | Speech is compressed for the small speaker, and full volume no longer clips. `>spk.dsp` adjusts it or turns it off; see [Everyday use](#everyday-use) |
| No false errors after a Wi-Fi reply | With the phone connected as well, "Something went wrong" used to appear after a reply that had arrived over Wi-Fi. It no longer does, and a real error from the phone now says "Phone app error" |
| Network diagnostics | The serial commands `>net.check` and `>net.renew` |

[CHANGES.md](CHANGES.md) goes through it file by file.

**Where the voice comes from:**

- Over Wi-Fi, the gadget fetches speech (MP3) from your own Muse and plays it. The official 1.75C firmware doesn't turn
  this on. The official Linux SDK uses the same endpoint (`LinkSession.stream_tts()`). With no speech available, or with
  the speaker off, you get text only.
- Over Bluetooth, the official app on your phone supplies the voice.
- Upstream is discussing a new speech endpoint for the Linux SDK
  ([PR #879](https://github.com/meta/muse-gadget-sdk/pull/879), `POST /api/gadget/voice/speak`). If the current one is
  ever retired, this project will have to move too.

## Status

The author's own 1.75C runs this public code: the firmware is commit `00afd496`, and only the test list and the
documents have changed since. There's no release tag yet, because part of the
[checklist for one](SYNCING.md#checks-after-merging) hasn't been done on the board. Each push is built, and run through the tests
chosen for this project, by [CI](https://github.com/teaguexiao/muse-gadget-waveshare-175c/actions/workflows/waveshare-175c.yml).
If you flash it, please open an issue and say how it went.

Tested on the author's 1.75C with the public code. All but the last two were done just before the speaker was made
louder, the only change to the firmware since:

- 13 exchanges over Wi-Fi with the phone connected as well: every one got a reply, with no false error afterwards;
- 10 exchanges through the phone with Wi-Fi off: all went to the phone and 9 were answered aloud. The test script cut
  into the other one, which the app reported as an error;
- with Wi-Fi off and no phone connected, a talk press records nothing;
- more than 30 minutes of running without a restart;
- pairing, Wi-Fi and the chosen gateway kept when changing from an earlier build of this project;
- the louder speaker: about 4 dB more at full volume in a recording, and the author found it loud enough and normal to
  listen to.

Used or tried with earlier builds, and not repeated with the current one:

- talking through the phone while it's locked;
- on Wi-Fi that can't reach Muse, a talk press going through the phone and getting a spoken reply;
- Chinese on the screen, including replies read as captions with the sound muted;
- the avatar's position while idle, recording, sending and replying;
- the Wi-Fi switch, with 10 taps simulated by a program (for finger taps, see [Everyday use](#everyday-use));
- with the chosen gateway down, a message on the screen and no switch to the main router;
- 12 minutes of continuous use over Wi-Fi: 19 voice notes with spoken replies, no gaps in the audio and no restarts.

Tested on a computer only so far:

- the chosen gateway surviving a new pairing, Reset pairing and forgetting the network;
- phone setup coming first, and the messages when setup fails;
- handing an already recorded note to the phone, and keeping it under **Unsent note** when the gadget can't tell whether
  it arrived;
- changing the gateway or a proxy during setup from the phone or while connecting, the answers over serial, and gateway
  settings that are damaged or can't be read;
- the words "Phone not connected" and "Open Muse app" on the screen;
- speech that stops partway;
- `>talk_first=phone` (phone first).

Not tested: high volume on battery power, long-term stability and battery life.

## Known limitations

- No live calls over Wi-Fi.
- The speaker is small. The volume processing makes it louder but can't add bass, and compressed speech sounds a little
  less natural.
- No over-the-air updates. Updates over Wi-Fi and Bluetooth are turned off so that official firmware doesn't replace
  your own build. You update by flashing over USB, and you have to merge upstream's security fixes yourself.
- No Opus. Voice over Bluetooth uses SBC or LC3.
- The main screen is the official Wi-Fi build's, so it lacks the official Bluetooth build's Call button, Status page,
  personal avatar screen and **passcode lock**. If you need those, use the official firmware.
- Characters that aren't in the built-in font appear as boxes. That includes most characters used only in Traditional
  Chinese, and Korean.
- Over Bluetooth, spoken replies showed no captions in our test. Whether captions appear with the sound muted hasn't
  been tested.
- Over Wi-Fi there is a wait between releasing the button and hearing the reply. In one test of 19 rounds it took 3.3
  seconds at best, 4.2 typically (the median) and 19 at worst.
- Turning Wi-Fi off shows at once, but a request in progress is finished first, so the actual disconnection can come
  later.

## Build

You need **ESP-IDF v6.0.3** on macOS or Linux, and a USB cable that carries data. First install the system packages
listed in [upstream's instructions](../esp32/README.md#1-install-esp-idf-v603). Then:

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
python tools/flash_backup.py waveshare-s3-175c --chip esp32s3 -p PORT -b 460800 0 0x2000000
```

It prints the path of the file when it's done. **Before you go on, check that this file was read from this very board and
is exactly 33,554,432 bytes.** If the tool says a backup already exists and you aren't sure where it came from, run it
again with another name in place of `waveshare-s3-175c`.

If reading stops partway with an error such as `Serial data stream stopped`, change `460800` to `115200` and try again.
We saw this with one board and one Mac: reads at 460800 and 921600 both broke off, and only 115200 was reliable, taking
about 47 minutes for the whole chip. The tool doesn't lower the speed by itself and can't resume, so a failed read
starts over. Writing at 460800 gave us no trouble.

The backup goes to `~/.local/share/muse-gadgets/backups/`. It can hold an SDK token, Wi-Fi passwords and pairing
credentials, so don't share it.

**2. Write the firmware:**

```sh
(cd build-175c && python -m esptool --chip esp32s3 -p PORT -b 460800 write-flash "@flash_args")
```

Updating from an earlier build of this project normally keeps the pairing and the Wi-Fi settings. Coming from the
official Wi-Fi-only firmware, you need to pair again; from other firmware, don't count on anything being kept.

If it can't connect, first close any program that is using the
serial port. If that doesn't help, enter download mode by hand
([Waveshare's FAQ, in Chinese](https://docs.waveshare.net/ESP32-S3-Touch-AMOLED-1.75C/FAQ)):

1. Cut the power completely: unplug USB, and if a battery is connected, power the board off too.
2. Hold BOOT while you plug USB back in, then release it.
3. The board doesn't leave download mode by itself after flashing: cut the power and turn it on again. The port may have
   a new name afterwards.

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

The gadget has no manufacturer verification, so the app can't prove which device it's talking to. Pair somewhere you
trust, with the gadget in front of you, and confirm only a request you have just made yourself.

If you change the SDK token on a paired gadget, use Reset pairing in Settings and pair again.

## Everyday use

- **Talk:** hold the upper button, speak, and release to send. If the screen was off, the first press only wakes it:
  press again and hold.
- **Lower button:** a short press turns the screen off or on, two quick presses turn Bluetooth phone setup on or off,
  and holding it for 1.5 seconds powers the gadget off.
- **Change screens:** swipe left or right to move between the latest reply, the main screen and Settings.
- **Volume:** drag up or down on Muse. Dragging to zero mutes the sound, and replies then appear as captions.
  The speaker is small, so speech is compressed to make it louder. To adjust that, send `>spk.dsp=500,-32,5,24` over
  serial: high-pass in Hz, threshold in dB, ratio, and gain in dB. Those are the built-in values; a lower gain sounds more
  natural but quieter. `>spk.dsp=off` turns it off, `>spk.dsp=on` turns it on again, and it's remembered.
- **The Wi-Fi switch in Settings:** its touch area is fairly small, so a finger sometimes needs a few tries. Aim for the
  switch itself.

For more, see upstream's [guide to the buttons and gestures](../esp32/devices/guides/muse-waveshare-s3-175c.md).

The top of the main screen shows which way your next message is expected to go:

| Label | Meaning |
|---|---|
| Ready | Over Wi-Fi |
| Via phone | Over Bluetooth through your phone, which has to be paired and connected, with the Muse app signed in |

**With Wi-Fi turned off** in Settings, everything goes through the phone. A talk press
records nothing if the phone can't take it, and the screen says why:

- "Phone not connected": the phone isn't connected over Bluetooth.
- "Open Muse app": the phone is connected, but the Muse app isn't ready. Open it, and check that you're signed in.

**When something fails,** the words say which way it was going. "Phone app error" comes from the Muse app: the message went
through the phone, so look there. "CAN'T REACH MUSE", "LOST CONNECTION TO MUSE" and "NO REPLY FROM MUSE" are about Wi-Fi.

**"MAY HAVE SENT - SEE SETTINGS":** a saved note was going through the phone, and the gadget can't tell whether it
arrived: the phone dropped out or reconnected, or you pressed the talk button before the app had answered. Look in the
Muse app first. If the note isn't there, open **Settings > Unsent note** and choose **Send again**, or **Delete**. The gadget never
sends it again by itself. It keeps only the latest such note, for up to 30 minutes, and a restart or new notes that need
the memory remove it.

To try the phone first, send `>talk_first=phone` over serial. `>talk_first=wifi` changes it back, and `>talk_first` on
its own shows the current setting.

## Choose a gateway and DNS server

You set these over serial, in the same monitor as the token. **Send one command at a time, and wait for the answer before
the next.** The addresses are examples; use your own network name and LAN addresses.

Set:

```text
>wifi_route={"ssid":"MyWiFi","route":{"gateway":"192.0.2.2","dns":"192.0.2.2"}}
```

Show:

```text
>wifi_route={"ssid":"MyWiFi"}
```

Clear:

```text
>wifi_route={"ssid":"MyWiFi","route":{"type":"off"}}
```

`>wifi_routes` lists all of them, and `>wifi_routes=clear` clears them all at once.

| Answer | Meaning |
|---|---|
| `@wifi_route saved next_join` | Saved. The gadget isn't on that network now; it's used from the next connection |
| `@wifi_route saved pending` | Saved, and about to take effect: the gadget reconnects, after setup from the phone if one is running |
| `@wifi_route applied` | In effect on that network. With `off_subnet` after it, the gateway isn't on this network, so it isn't used |
| `@wifi_routes cleared` | All cleared. The gadget isn't on any network now |
| `@wifi_routes cleared pending` | All cleared. If the network in use had a setting, the gadget reconnects as above; `@wifi_routes applied` follows |
| `error storage` | Not read or not saved this time, and nothing was changed: send it again |
| `error damaged` | The saved settings make no sense; see below |

- The gateway must be on the same subnet as the gadget. If it isn't, the gadget uses the router's own gateway and DNS
  server, from DHCP.
- A new setting is also used as soon as the router next renews the gadget's address (DHCP), even if that comes before the
  reconnection.
- If the gateway is on the subnet but doesn't answer, the gadget stays with it and shows a message. It doesn't switch to
  the main router.
- "Gateway setting damaged" on the screen means the saved setting makes no sense. The gadget then won't join that network
  (or any, if the whole list is damaged) rather than send your traffic the wrong way. Set the
  gateway again. If that answers `error damaged`, the whole list is damaged, and the gadget won't write over it: send
  `>wifi_routes=clear`, which removes the settings of every network, then set them again.

This is only a LAN routing setting. It doesn't change the conditions for using Muse, so follow your local laws and Muse's
terms.

`>net.check` shows the current address, gateway and DNS server, and tests whether the gateway and Muse's servers answer.
`>net.renew` asks the router to renew the gadget's address. **Before you post this output or a log in an issue, take out
your network name, IP addresses, device names and any tokens.**

## Before you give the gadget to someone

**Erase the whole chip, then flash again.** Reset pairing leaves the SDK token and the gateway settings in place, and data
removed the ordinary way can still be read from the flash:

```sh
python -m esptool --chip esp32s3 -p PORT erase-flash
```

Then follow [Flash](#flash) from step 2.

## Go back to other firmware

- **Official Muse firmware:** pick this board in the
  [official web flasher](https://meta.github.io/muse-gadget-sdk/), or build the upstream repository's `main` branch
  yourself. You may have to pair again.
- **The board as it was before you flashed it:** write back the backup you made from this same board:

  ```sh
  python -m esptool --chip esp32s3 -p PORT -b 460800 write-flash 0 "/full/path/to/BACKUP_FILE.bin"
  ```

- **No backup? Waveshare's published factory firmware:** download a file with `FactoryOnly` in its name from the
  [firmware directory](https://github.com/waveshareteam/ESP32-S3-Touch-AMOLED-1.75C/tree/main/firmware) of Waveshare's
  repository, then follow the instructions there: erase first, then write it at `0x0`. It's a generic factory image and
  **doesn't contain your board's own data** (its earlier settings, pairing and so on), so it's no substitute for a
  backup. We haven't tried this ourselves.

## Follow upstream

`main` is a plain copy of upstream's `main`, and can be newer than the upstream code in `waveshare-175c`, which holds all
the changes. The upstream commit this build is based on is at the top of [CHANGES.md](CHANGES.md).
[SYNCING.md](SYNCING.md) describes how to sync.

## License

The code is provided under the [Apache License 2.0](../LICENSE), and copyright stays with the respective authors.
Upstream files that were changed say so at the top and are listed in [CHANGES.md](CHANGES.md). Third-party content has
its own licenses: what comes from upstream is listed in the [upstream README](../README.md#license), and what this project
adds in [CHANGES.md](CHANGES.md#third-party-content). The official Jollybot avatar isn't covered by the Apache License.

The font added here, `muse_font_cjk_sc_24.c`, is a subset of Noto Sans SC Medium 2.004. It's copyright Adobe and
provided under the SIL Open Font License 1.1; see
[LICENSE-noto-cjk.txt](../esp32/components/muse/fonts/LICENSE-noto-cjk.txt).

The code that requests speech is adapted from
[bowwow-muse-ai-stick](https://github.com/bowwowxx/bowwow-muse-ai-stick) (Apache-2.0), credited in
`muse_chat_session.cpp`.

The Apache License covers the code only. It gives no right to use the Muse service or an SDK token; the
[Gadget SDK Terms](https://gadgets.muse.ai/sdk-terms) govern those. Muse, Meta and Waveshare are trademarks of their
respective owners.
