# Changes from upstream

Based on [meta/muse-gadget-sdk](https://github.com/meta/muse-gadget-sdk) at `78ae4c3d`.

Section 4 of the Apache License 2.0 asks for a prominent notice in every file that was changed: here, each upstream file
that was changed says "Modified for muse-gadget-waveshare-175c" at the top. This list goes further and names every file
changed or added. The one exception is a third party's license
file, `LICENSE-noto-cjk.txt`: only the list of files it covers, at its start, gained the new font's name. The text of
the OFL and the copyright notice are untouched, so it doesn't carry our notice. New files are listed separately; those
adapted from files already in this repository say "Adapted from" at the top. `LICENSE` and all existing copyright
notices are unchanged.

`.github/175c/check_notices.py` checks that no such notice or list entry is missing, and that the commit above
is the one this branch last merged from upstream. CI runs it after the build and the tests.

A file can appear under more than one topic.

## 1. Gateway and DNS per network, and network diagnostics

Every time the gadget gets or renews its address, the chosen gateway and DNS server are put back in place. The setting has a store of its own, `net_prefs`, apart from the pairing and the list of Wi-Fi networks, and only a clear command removes it. A change of it, or of a proxy, waits for a setup from the phone, from its prompt on, before the gadget reconnects with it; a DHCP renewal in the meantime already uses the new gateway. If one network's record is damaged, only that network is affected: it isn't joined until its gateway is set again, and the others work as before. If the whole list is damaged, any network may have had a setting, so none is joined, and new settings are refused; `>wifi_routes=clear` is the only way out, and the only command that writes over a list that's damaged or can't be read. A network whose setting can't be read isn't joined until it can be; one whose chosen gateway isn't on the subnet it gets uses DHCP's. If the gateway is down the gadget says so but doesn't fall back to the one from DHCP. `>wifi_routes` lists every setting and `>wifi_routes=clear` clears them all. Also adds `>net.check` and `>net.renew`, and looks a name up again after a failed connection to Muse (certificate checks are unchanged).

<details><summary>Changed files (24)</summary>

- `esp32/README.md`
- `esp32/components/muse/muse_chat_session.cpp`
- `esp32/components/muse/muse_owner_keys.h`
- `esp32/components/network_proxy/CMakeLists.txt`
- `esp32/components/network_proxy/include/network_proxy_tls.h`
- `esp32/main/CMakeLists.txt`
- `esp32/main/Kconfig.projbuild`
- `esp32/main/app.c`
- `esp32/main/muse_glue.c`
- `esp32/main/muse_glue.h`
- `esp32/main/noise_control.cpp`
- `esp32/main/sdk_token_console.c`
- `esp32/main/sdk_token_console.h`
- `esp32/main/vm_api.c`
- `esp32/main/wifi_mgr.c`
- `esp32/main/wifi_mgr.h`
- `esp32/tests/link_fakes/network_proxy_tls.h`
- `esp32/tests/link_vm_api_harness.c`
- `esp32/tests/owner_data_harness.c`
- `esp32/tests/portal_keeper_fixture.c`
- `esp32/tests/test_muse_wifi_keeper.py`
- `esp32/tests/test_restart_stack.py`
- `esp32/tests/test_wifi_join_auth.py`
- `esp32/tests/wifi_mgr_join_harness.c`

</details>

<details><summary>New files (12)</summary>

- `esp32/components/network_proxy/network_proxy_dns.c`
- `esp32/main/net_check.c`
- `esp32/main/net_check.h`
- `esp32/main/net_prefs.c`
- `esp32/main/net_prefs.h`
- `esp32/main/ping_once.c`
- `esp32/main/ping_once.h`
- `esp32/main/wifi_route.c`
- `esp32/main/wifi_route.h`
- `esp32/tests/test_net_prefs.py`
- `esp32/tests/test_ping_once.py`
- `esp32/tests/test_wifi_route.py`

</details>

## 2. Phone setup first, background retries give way

Once the pairing prompt is up, token maintenance, lookups and reconnects don't start, and any that are running stop between two requests, never in the middle of one already sent. If setup is refused or fails, the screen shows a message, with the reason where it's known, and you can try again from the app. Actions on the gadget itself, such as the Wi-Fi switch, get the same priority.

<details><summary>Changed files (22)</summary>

- `esp32/README.md`
- `esp32/components/muse/muse_chat_session.cpp`
- `esp32/main/app.c`
- `esp32/main/app.h`
- `esp32/main/muse_glue.c`
- `esp32/main/muse_glue.h`
- `esp32/main/sdk_token_console.c`
- `esp32/main/vm_api.c`
- `esp32/main/vm_api.h`
- `esp32/tests/link_token_refusal_harness.c`
- `esp32/tests/link_vm_api_harness.c`
- `esp32/tests/test_link_gadget_setup.py`
- `esp32/tests/test_link_owner_change_session.py`
- `esp32/tests/test_link_pairing_handshake.py`
- `esp32/tests/test_link_setup_failure_servers.py`
- `esp32/tests/test_link_token_refusal.py`
- `esp32/tests/test_link_unpair_storage_contract.py`
- `esp32/tests/test_muse_chat_device_auth.py`
- `esp32/tests/test_muse_wifi_keeper.py`
- `esp32/tests/test_setup_ota_round.py`
- `esp32/tests/test_wifi_rejoin_shortcut.py`
- `esp32/tests/test_wifi_trial.py`

</details>

<details><summary>New files (1)</summary>

- `esp32/tests/test_wifi_switch.py`

</details>

## 3. Buffering for live calls

`CONFIG_MUSE_REALTIME_VOICE_JITTER_MS`, for slow or unsteady connections. The public configuration has no live calls over Wi-Fi, so this has no effect there by default.

<details><summary>Changed files (9)</summary>

- `esp32/README.md`
- `esp32/components/muse/Kconfig`
- `esp32/components/muse/muse_chat_session.cpp`
- `esp32/components/muse/muse_voice_call.cpp`
- `esp32/main/app.c`
- `esp32/main/sdk_token_console.c`
- `esp32/tests/muse_voice_call_harness.cpp`
- `esp32/tests/test_muse_voice_call.py`
- `esp32/tests/voice_call_fakes/sdkconfig.h`

</details>

<details><summary>New files (1)</summary>

- `esp32/devices/sdkconfig.muse-slow-link`

</details>

## 4. 24 px Simplified Chinese captions and Muse's position

`CONFIG_MUSE_CJK_FONT_SC_24`, for the 1.75C only. Muse, the level meter and the English captions stay where they are without a Chinese font.

<details><summary>Changed files (12)</summary>

- `esp32/README.md`
- `esp32/components/muse/CMakeLists.txt`
- `esp32/components/muse/Kconfig`
- `esp32/components/muse/fonts/LICENSE-noto-cjk.txt`
- `esp32/components/muse/fonts/README.md`
- `esp32/components/muse/muse_chat_session.cpp`
- `esp32/components/muse/muse_ui.c`
- `esp32/devices/README.md`
- `esp32/main/app.c`
- `esp32/main/sdk_token_console.c`
- `esp32/simulator/CMakeLists.txt`
- `esp32/tests/test_cjk_font_overlays.py`

</details>

<details><summary>New files (4)</summary>

- `esp32/components/muse/fonts/muse_font_cjk_sc_24.c`
- `esp32/devices/sdkconfig.muse-cjk-sc-24`
- `esp32/simulator/tests/chinese_captions_harness.c`
- `esp32/tools/muse/gen_cjk_sc_24_font.sh`

</details>

## 5. Bluetooth through the phone, and choosing the route

`CONFIG_MUSE_GADGET_BLE_ROUTE_WIFI_FIRST` uses Wi-Fi while Muse is really connected over it, and the phone otherwise. `>talk_first=` changes the order. A recording that couldn't be sent over Wi-Fi goes through the phone only when Muse can't already have it. If none of its audio reached the phone, it's tried again later; if some did, or there's no telling, it's never sent again by itself but kept under Settings > Unsent note. The phone isn't told of a press that goes over Wi-Fi, which the Muse app took for a turn of its own and called failed 12.5 seconds after the release, and what the app says of its turns is shown only when the last one was the phone's. With Wi-Fi turned off in Settings and no phone connected, a talk press says "Phone not connected" at once instead of saving a note for later, or "Open Muse app" if the phone is connected but the app isn't ready. An error from the app says "Phone app error", so it can be told from a Wi-Fi one. `CONFIG_MUSE_CLASSIC_FACE` keeps the official Wi-Fi build's main screen.

<details><summary>Changed files (28)</summary>

- `esp32/README.md`
- `esp32/components/muse/Kconfig`
- `esp32/components/muse/muse_chat.h`
- `esp32/components/muse/muse_chat_link.c`
- `esp32/components/muse/muse_chat_session.cpp`
- `esp32/components/muse/muse_settings_ui.c`
- `esp32/components/muse/muse_ui.c`
- `esp32/components/muse/muse_voice.c`
- `esp32/components/muse/muse_voice.h`
- `esp32/components/muse_gadget_ble/Kconfig`
- `esp32/components/muse_gadget_ble/include/mg_route.h`
- `esp32/components/muse_gadget_ble/include/mg_voice.h`
- `esp32/components/muse_gadget_ble/mg_proto.c`
- `esp32/components/muse_gadget_ble/mg_proto.h`
- `esp32/components/muse_gadget_ble/mg_route.c`
- `esp32/components/muse_gadget_ble/mg_voice.c`
- `esp32/main/app.c`
- `esp32/main/sdk_token_console.c`
- `esp32/main/voice.c`
- `esp32/simulator/CMakeLists.txt`
- `esp32/simulator/src/sim_stubs.c`
- `esp32/tests/mg_proto_harness.c`
- `esp32/tests/muse_ptt_voice_harness.c`
- `esp32/tests/test_muse_chat_liveness.py`
- `esp32/tests/test_muse_dictation.py`
- `esp32/tests/test_muse_ptt_ui.py`
- `esp32/tests/test_muse_voice_note.py`
- `esp32/tests/voice_pe_call_harness.c`

</details>

<details><summary>New files (1)</summary>

- `esp32/simulator/tests/muse_place_harness.c`

</details>

## 6. Muse's own voice over Wi-Fi

`CONFIG_MUSE_NATIVE_TTS`, off by default and on in the public 1.75C configuration. It uses the endpoint `stream_tts()` in the official Linux SDK uses, and tries the message under a second name if the first isn't found, with code adapted from [bowwow-muse-ai-stick](https://github.com/bowwowxx/bowwow-muse-ai-stick) (commit 4d6f01c, Apache-2.0). If no speech comes, or it stops for 20 seconds partway, the captions go on at reading pace; they hold the first 1,023 bytes of each message.

<details><summary>Changed files (4)</summary>

- `esp32/README.md`
- `esp32/components/muse/Kconfig`
- `esp32/components/muse/muse_chat_priv.h`
- `esp32/components/muse/muse_chat_session.cpp`

</details>

<details><summary>New files (2)</summary>

- `esp32/devices/sdkconfig.muse-native-tts`
- `esp32/tests/test_muse_native_tts.py`

</details>

## 7. A louder speaker on the 1.75C

The speech chain upstream has for small speakers (`muse_spk_dsp`) is on for the 1.75C, with values measured on it, and volume 100 no longer clips in the DAC. Spoken replies over Wi-Fi and Bluetooth and the gadget's own sounds are louder at the top of the scale; low settings stay about as they were. `>spk.dsp=` changes or turns it off, and is kept.

<details><summary>Changed files (6)</summary>

- `esp32/components/muse/boards/board_waveshare_s3_175c.c`
- `esp32/components/muse/muse_audio.c`
- `esp32/components/muse/muse_board.h`
- `esp32/components/muse/muse_spk_dsp.c`
- `esp32/components/muse/muse_spk_dsp.h`
- `esp32/tests/test_muse_spk_dsp.py`

</details>

## 8. The combined 1.75C configuration, documentation and CI

The configuration is in `.github/175c/build.sh`.

<details><summary>New files (12)</summary>

- `.github/175c/build.sh`
- `.github/175c/check_notices.py`
- `.github/175c/test.sh`
- `.github/175c/test_check_notices.py`
- `.github/175c/upstream`
- `.github/CHANGES.md`
- `.github/README.md`
- `.github/README.zh-CN.md`
- `.github/SYNCING.md`
- `.github/workflows/waveshare-175c.yml`
- `esp32/devices/sdkconfig.muse-no-ota`
- `esp32/devices/sdkconfig.muse-waveshare-s3-175c-ble-away`

</details>

## Left out

A change that was only ever used locally and isn't suitable for publishing:

- Keeping a pairing made by the official Wi-Fi-only firmware valid in the Bluetooth firmware. Official firmware removes
  such an old pairing because it has no verification key. This project does the same; you pair once more.

## Third-party content

| Content | Source | License |
|---|---|---|
| `muse_font_cjk_sc_24.c` | Noto Sans SC Medium 2.004 from [Noto Sans CJK](https://github.com/notofonts/noto-cjk): a subset, converted to LVGL's format, with the line height set to 28 px | SIL OFL 1.1, see [LICENSE-noto-cjk.txt](../esp32/components/muse/fonts/LICENSE-noto-cjk.txt). Its copyright notice declares no Reserved Font Name |
| The request for speech in `muse_chat_session.cpp` | [bowwow-muse-ai-stick](https://github.com/bowwowxx/bowwow-muse-ai-stick), commit 4d6f01c | Apache-2.0, the same as this repository's [LICENSE](../LICENSE). That commit has no NOTICE file at its top level |

All other third-party content comes from upstream; see the [upstream README](../README.md#license).
