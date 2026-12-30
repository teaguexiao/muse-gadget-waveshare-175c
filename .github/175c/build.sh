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

# Builds this project's firmware for the Waveshare ESP32-S3-Touch-AMOLED-1.75C.
#
#   . ~/esp/esp-idf-v6.0.3/export.sh
#   .github/175c/build.sh            # into esp32/build-175c
#
# JOBS=4 limits the parallel compiles; BUILD_DIR names another directory
# (relative to esp32/). Run it again after a git pull: it starts from the
# overlays below, not from the sdkconfig of the last build.
set -euo pipefail

cd "$(dirname "$0")/../../esp32"
command -v idf.py >/dev/null || { echo "idf.py not found: source ESP-IDF v6.0.3's export.sh first" >&2; exit 1; }
case "$(idf.py --version 2>/dev/null)" in
    *v6.0.3*) ;;
    *) echo "warning: this is built and tested with ESP-IDF v6.0.3; found $(idf.py --version 2>/dev/null)" >&2 ;;
esac

BUILD_DIR=${BUILD_DIR:-build-175c}
OVERLAYS="sdkconfig.defaults"
for name in muse muse-waveshare-s3-175c muse-waveshare-s3-175c-gadget muse-waveshare-s3-175c-ble-away \
            muse-native-tts muse-cjk-sc-24 muse-no-ota; do
    OVERLAYS="$OVERLAYS;devices/sdkconfig.$name"
done

rm -f "$BUILD_DIR/sdkconfig"
idf.py -B "$BUILD_DIR" -DIDF_TARGET=esp32s3 -DSDKCONFIG="$BUILD_DIR/sdkconfig" \
       -DSDKCONFIG_DEFAULTS="$OVERLAYS" reconfigure
ninja -C "$BUILD_DIR" ${JOBS:+-j "$JOBS"}
echo "built esp32/$BUILD_DIR/muse-gadget.bin"
