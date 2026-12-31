# Syncing with upstream

There are two branches:

- `main` is a plain copy of `main` in [meta/muse-gadget-sdk](https://github.com/meta/muse-gadget-sdk), with no commits of
  our own. It's as new as its last update.
- `waveshare-175c` is the default branch and holds every change, on top of the upstream commit it last merged.

The two needn't match: `main` is often newer than what `waveshare-175c` has merged. The commit this project is based on is
the one in [`175c/upstream`](175c/upstream) and at the top of [CHANGES.md](CHANGES.md), not whatever `main` is at.

Now that `waveshare-175c` is public, **merge only: never rebase or force-push it**, so other people's clones keep
working.

## Once

The commands here name each remote by what it is, so nothing goes to the official repository by mistake. Look at
`git remote -v` first, and add only what's missing:

```sh
git remote add public https://github.com/teaguexiao/muse-gadget-waveshare-175c.git
git remote add upstream https://github.com/meta/muse-gadget-sdk.git
git remote set-url --push upstream DISABLED     # fetch from it only
git config rerere.enabled true     # remember how conflicts were resolved, and reuse it
```

## Each time

Every two to four weeks is about right, or sooner when upstream fixes a security problem or changes a protocol.

```sh
git fetch public && git fetch upstream
git switch -c sync-$(date +%Y%m%d) public/waveshare-175c
git log --oneline HEAD..upstream/main                 # see what upstream changed first
git merge upstream/main
git rev-parse upstream/main > .github/175c/upstream    # what the notice check compares with
```

Put the same commit at the top of [CHANGES.md](CHANGES.md): the notice check wants both to be the
commit where this branch and upstream's `main` part, and asks upstream for that. Once the sync has been merged, bring the
public `main` up to date too:

```sh
git push public upstream/main:refs/heads/main
```

If that's refused, fetch upstream again and look for commits in `main` that upstream doesn't have. There should be none;
don't force it.

**Resolving conflicts:** work out what each side is trying to do, then combine them; don't simply take one side of a
file. Where upstream has added the same feature, use theirs, remove ours and update [CHANGES.md](CHANGES.md). These are
the likeliest conflicts, and the ones to be most careful with:

| File | Watch for |
|---|---|
| `esp32/main/muse_glue.c` | The `KEEP_*` values are bit flags: new ones from the two sides can't share a bit. Change the same constants in the test fixtures too |
| `esp32/main/app.c` | New background work that uses the network must take the gate with `background_gate_take()`, or it blocks setup from the phone |
| `esp32/components/muse/muse_ui.c` | Caption layout and `CONFIG_MUSE_CLASSIC_FACE` |
| `esp32/components/muse/muse_chat_session.cpp` | How speech is fetched. Follow upstream when it changes the speech endpoint |
| `esp32/components/muse_gadget_ble/mg_route.*` | The order in which routes are chosen |
| Unpairing and reset code | `net_prefs` has to stay in the keep list in `muse_owner_keys.h` |

Some problems never show up as conflicts. After merging, check whether upstream changed the speech endpoint (PR #879),
the rules for pairing and tokens, the [Gadget SDK Terms](https://gadgets.muse.ai/sdk-terms) or the ESP-IDF version.

## Checks after merging

Besides ESP-IDF, these need CMake, Ninja, a C compiler, the OpenSSL and Mbed TLS development packages, and Gitleaks. The
[workflow](workflows/waveshare-175c.yml) has the exact setup CI uses.

```sh
. ~/esp/esp-idf-v6.0.3/export.sh
.github/175c/build.sh                          # build; the end shows how much of the app partition is left
.github/175c/test.sh                           # related tests
python3 tools/check_token_prefixes.py .        # upstream's naming check
python3 .github/175c/check_notices.py          # changed upstream files say so and CHANGES.md is complete (commit first)
cmake -S esp32/simulator -B build/simulator -G Ninja && cmake --build build/simulator
ctest --test-dir build/simulator --output-on-failure
gitleaks git --log-opts="upstream/main..HEAD" .       # no tokens or other secrets came along
```

Clang on macOS gives a few warnings that gcc in CI doesn't, and some tests fail to compile because of them. Upstream's
own code does the same, so run the test on `upstream/main` first to see whether we caused the failure.

`test.sh` runs the tests chosen for what this project changes, not all of upstream's. If you run them all in CI's image,
eight modules fail on upstream's own code too, only for want of what they need there: Pillow for the pixel avatar ones,
and another board's FreeInk sources for the e-ink ones.

Then go through this list on a real board. Back up the whole flash before you start (see
[the README](README.md#flash)). If you have the board, you're welcome to
run it and post the result in an issue or pull request. [Tags](#tags) says what is still open for the current version.

1. After flashing, the gadget starts normally and keeps its pairing and gateway settings. A new board accepts a token
   and can be paired.
2. Say something over Wi-Fi: there is a reply with sound, and with the speaker on the captions keep up.
3. Turn Wi-Fi off with a finger, using the switch in Settings. The main screen shows "Via phone"; say something, and the
   phone app replies.
4. Turn Wi-Fi back on and it returns to "Ready"; say something and get a reply. Tap a saved network in Settings, and it connects.
5. Mute the sound and read the Chinese captions: Muse hasn't moved.
6. If you have chosen a gateway, `>net.check` shows it in use and `>wifi_routes` lists it. Don't test `=clear` unless
   you're prepared to set it up again.
7. On Wi-Fi that can't reach Muse (for example, set the gateway to an address that doesn't exist for a moment, and
   change it back afterwards), the screen says so and a talk press goes through the phone.
8. Send a note while Wi-Fi can't reach Muse and walk away from the phone as it goes: the note ends up in the Muse app
   whole, waits to be sent again, or is under Settings > Unsent note, and never arrives twice.
9. During setup from the phone, send `>wifi_route=` for the network being joined: setup finishes, and the gateway is in
   use afterwards.
10. Use it for ten minutes or more, with several exchanges: no restarts.

When CI passes, open a pull request into `waveshare-175c` and merge it with a **merge commit**. Don't squash, or the same
conflicts come back at the next sync. In the pull request and under "Status" in both READMEs, say what was checked on a
board and what wasn't.

`README.md` and `README.zh-CN.md` say the same things in English and Chinese: change them together.

## Tags

Tag only commits that **passed the checks above on a real board**. There is no tag yet. The author's board runs
`00afd496`, and these are still to be done on it:

- 2: watching that the captions keep up with the speech;
- 3: turning Wi-Fi off with a finger (so far only taps simulated by a program), then talking through the phone;
- 4: tapping a saved network in Settings;
- 5: reading the Chinese captions with the sound muted, and Muse staying in place;
- 6: listing the gateway with `>wifi_routes` (`>net.check` shows it in use);
- 7: Wi-Fi that can't reach Muse, with a talk press going through the phone;
- 8: walking away from the phone while a note is being sent;
- 9: setting a gateway during setup from the phone.

1 and 10 are done, except that no new board has been paired. When the rest is done, name the exact commit that was tested:

```sh
git tag -a 175c-YYYYMMDD TESTED_COMMIT -m "upstream <commit>; checked on a real board"
git push public refs/tags/175c-YYYYMMDD
```

Put upstream's commit and what was tested in the message. Don't attach built firmware: an image with a token in it must
not be shared, and one without isn't needed.

## GitHub settings

Set the default branch to `waveshare-175c`. Workflows are off in a new fork. After turning them on, keep only this one:

- **1.75C** (`waveshare-175c.yml`) builds this configuration and runs the related tests.

The rest come from upstream. Leave their files alone and use **Disable workflow** for each on the Actions page. On a
push to `main` they build dozens of upstream's boards, or check parts that have nothing to do with this project:

- ESP32 firmware (`esp32.yml`)
- Beken SDK (`beken.yml`)
- Linux client (`linux.yml`)
- Zephyr SDK (`zephyr.yml`)
- xplat codecs (`xplat.yml`) and xplat libraries (`xplat-libraries.yml`)
- Web flasher tests (`web-flasher-tests.yml`)
- Pixel-avatar compiler (`avatar-pixel.yml`)
- lc3-kotlin (`lc3-kotlin.yml`)
- Token prefixes (`token-prefixes.yml`): 1.75C already runs the same check

Upstream's web flasher page is deployed only from the official repository, never from here.

## Changes worth offering upstream

Read [CONTRIBUTING.md](../CONTRIBUTING.md) first; it requires a CLA. Start each pull request on a new branch from
`upstream/main`, with one change in it. Leave out the "Modified for" line in the file headers and everything in `.github/`.

| Change | Notes |
|---|---|
| The Wi-Fi switch responding at once | Small; seen on this board |
| Phone setup before background retries | General, with tests |
| Looking names up again after a failed connection | Small and general |
| Muse's own voice over Wi-Fi | The official Linux SDK has the same feature. Wait for PR #879 to settle the new endpoint, then offer it with that |
| Gateway and DNS per network | General; open an issue first to ask whether it's wanted |
| Using the phone when Wi-Fi can't reach Muse | General, but it changes how routes are chosen, so discuss it first |
| The 1.75C's 24 px Chinese font | Upstream compresses its 16 px Noto Sans SC font; see whether this one should be too |

These belong only here: the combined configuration, updates turned off, `CONFIG_MUSE_CLASSIC_FACE`, and the documents
and CI in `.github/`.
