#!/usr/bin/env bash
# Copyright 2026 teaguexiao
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# The host tests of what this project changes, and of what those changes
# touch. No board needed; run build.sh once first (it fetches cJSON).
#
#   .github/175c/test.sh             # all of them
#   .github/175c/test.sh test_net_prefs
set -uo pipefail

cd "$(dirname "$0")/../../esp32"
TESTS=${*:-"
test_ble_server test_cjk_font_overlays test_device_auth_contract test_gadget_fail_closed
test_link_config_store test_link_endpoint_lifecycle test_link_error_report test_link_gadget_setup
test_link_open_wifi_setup test_link_owner_change_session test_link_pairing_handshake
test_link_reset_forgets_pairings test_link_setup_failure_servers test_link_tls_resume
test_link_token_refusal test_link_transport_contract test_link_unpair_storage_contract test_link_vm_api
test_link_wifi_known test_link_wifi_rejoin test_mg_ble test_muse_chat_device_auth test_muse_chat_link_errors
test_minimal_profile test_muse_chat_liveness test_muse_chat_session test_muse_dictation test_noise_core test_muse_native_tts test_muse_ptt_ui test_muse_side_chat test_muse_spk_dsp test_muse_voice_call
test_muse_voice_note test_muse_voice_note_backlog test_muse_wifi_keeper
test_net_prefs test_network_proxy test_owner_data test_ping_once test_ptt_minrise test_restart_stack test_setup_ble_before_vm
test_setup_ota_round test_typed_wifi_kind test_video_route test_wifi_join_auth test_wifi_portal
test_wifi_rejoin_shortcut test_wifi_route test_wifi_switch test_wifi_trial
"}
# Apple's clang warns of more than CI's gcc does, and the tests build with
# -Werror: upstream's own code trips on these two there.
if [ "$(uname)" = Darwin ] && [ -z "${CC:-}" ]; then
    CC=$(mktemp -d)/cc
    printf '#!/bin/sh\nexec cc "$@" -Wno-unused-function -Wno-unneeded-internal-declaration\n' > "$CC"
    chmod +x "$CC"; export CC
fi
failed=()
for t in $TESTS; do
    log=$(mktemp)
    # By file, as upstream's CI runs them: esp32/tests has no __init__.py, so
    # an installed package called tests would win over it in "tests.NAME".
    if [ ! -f "tests/$t.py" ]; then
        echo "FAILED  $t: no tests/$t.py"; failed+=("$t"); rm -f "$log"; continue
    fi
    if python3 -m unittest discover -s tests -p "$t.py" > "$log" 2>&1 &&
        ! { grep -q '^Ran 0 tests' "$log" && [ "$(tail -1 "$log")" = OK ]; }; then  # before Python 3.12, none is OK
        echo "ok      $t ($(tail -1 "$log"))"
    else
        echo "FAILED  $t"; tail -60 "$log"; failed+=("$t")
    fi
    rm -f "$log"
done
if [ ${#failed[@]} -gt 0 ]; then echo "failed: ${failed[*]}"; exit 1; fi
