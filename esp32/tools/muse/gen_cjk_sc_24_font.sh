#!/bin/sh
# Copyright (c) Meta Platforms, Inc. and affiliates.
# Adapted from this repository's own for muse-gadget-waveshare-175c by teaguexiao; see .github/CHANGES.md.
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

# Regenerates components/muse/fonts/muse_font_cjk_sc_24.c: Noto Sans SC Medium
# at 24 px, 2 bpp, the caption font with CONFIG_MUSE_CJK_FONT_SC_24. It holds
# ASCII, Latin-1 and common punctuation, CJK punctuation, kana, fullwidth
# forms, GB2312's 6763 hanzi, the rest of the common characters (levels 1 and
# 2) of China's Table of General Standard Chinese Characters, and rarer ones
# people's names use. Its bitmaps stay under 1 MB, which LVGL's plain font
# format can index (CONFIG_LV_FONT_FMT_TXT_LARGE off). The same line box
# as muse_font_cjk_24.c (gen_cjk_korean_font.sh), whose layout and symbol it
# takes. Needs curl, shasum, unzip, python3 and npx (Node.js).
set -eu

HERE="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$HERE/components/muse/fonts/muse_font_cjk_sc_24.c"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# As gen_cjk_noto_font.sh: the same file from the same commit.
COMMIT=f8d157532fbfaeda587e826d4cd5b21a49186f7c
UNIHAN_SHA256=b8f000df69de7828d21326a2ffea462b04bc7560022989f7cc704f10521ef3e0
SHA256=7633f5a016d4dd95e685a69633d818aabc4644c4b08e26bd35b1b30c45ed5dda
curl -fsSL --retry 5 -o "$TMP/noto.otf" \
    "https://github.com/notofonts/noto-cjk/raw/$COMMIT/Sans/SubsetOTF/SC/NotoSansSC-Medium.otf"
echo "$SHA256  $TMP/noto.otf" | shasum -a 256 -c - >/dev/null || {
    echo "NotoSansSC-Medium.otf: SHA-256 is not $SHA256; not writing $OUT" >&2
    exit 1
}
# kTGH in Unihan names the table's characters.
curl -fsSL --retry 5 -o "$TMP/unihan.zip" https://www.unicode.org/Public/16.0.0/ucd/Unihan.zip
echo "$UNIHAN_SHA256  $TMP/unihan.zip" | shasum -a 256 -c - >/dev/null || {
    echo "Unihan.zip: SHA-256 is not $UNIHAN_SHA256; not writing $OUT" >&2
    exit 1
}
unzip -q -o "$TMP/unihan.zip" -d "$TMP/unihan"
HANZI=$(python3 - "$TMP/unihan" <<'EOF'
import pathlib, sys
gb = set()
for hi in range(0xB0, 0xF8):
    for lo in range(0xA1, 0xFF):
        try:
            gb.add(ord(bytes([hi, lo]).decode("gb2312")))
        except UnicodeDecodeError:
            pass
tgh = {}
for f in pathlib.Path(sys.argv[1]).glob("*.txt"):
    for line in f.read_text(encoding="utf-8").splitlines():
        p = line.split("\t")
        if len(p) == 3 and p[1] == "kTGH":
            tgh[int(p[0][2:], 16)] = int(p[2].split()[0].split(":")[-1])
if len(gb) != 6763 or len(tgh) != 8105:
    sys.exit(f"{len(gb)} GB2312 hanzi and {len(tgh)} standard ones; expected 6763 and 8105")
NAMES = set(map(ord, "喆堃镕昇玥珺翀赟琎祎燊垚犇璟珣瑄玙瑀昉晞暐曈樾沄淏湉溦濛烜炘焯煊燚祐禛稹竑翾芃苡莜葳蕙诩铖锜镠"
                     "霂韫颀颢飏骉骎骐骦黉龑垟堉塱姈姞妘婳媖嫄嬛孖宬屺岍崚巘廑弢怿愔懋戬扆昳昺晔曦杺梽栻桉棽楒槿橦"
                     "沚洳洺浥涢淇湜溱滟漪潆澔灏炆炜烨焜煐熜熥牁玘玚玠玦玭珅珏珂珉珖珧珩琇琏琚琛琤琨琬琯琲瑗瑭"
                     "璁璇璈璎璠璥璨瓒甯畯皓皛睿矞砺硕祾禔禤稑穑窈竦筱筼箐篪粲纮绂绲缊翙翚翯聿苒茈荇荭菡萁蒨蓥蔺"
                     "薷藁蘅虓蛟衎裎觐訚谞豳贲轸辚迤逯邕郄郇鄯酆钘钜铄铉铤锃锴锳镈镛闳阆陟霁鞮頔颋颙馗騄骅骕骞鲲鹍鹓麒黻"))
# kTGH is "2013:N", N the place in the table: level 1 to 3500, 2 to 6500.
keep = gb | {c for c, n in tgh.items() if n <= 6500 or c in NAMES}
print(",".join(hex(c) for c in sorted(keep)))   # level 2 has three past U+FFFF
EOF
)
npx -y lv_font_conv@1.5.3 --font "$TMP/noto.otf" --size 24 --bpp 2 \
    --format lvgl --lv-font-name muse_font_cjk_24 --no-compress \
    -r 0x20-0x7E -r 0xA0-0xFF -r 0x2000-0x206F \
    -r 0x3000-0x3030 -r 0x3033-0x30FF -r 0xFF00-0xFFEF -r "$HANZI" -o "$TMP/font.c"
# 24 px text on 28 px lines, 6 px below the baseline, as the Korean font's.
[ "$(grep -c '^[[:space:]]*\.line_height = ' "$TMP/font.c")" = 1 ] &&
[ "$(grep -c '^[[:space:]]*\.base_line = ' "$TMP/font.c")" = 1 ] || {
    echo "unexpected line metrics from lv_font_conv; not writing $OUT" >&2
    exit 1
}
grep '\.line_height = \|\.base_line = ' "$TMP/font.c"
{ cat <<'EOF'
/*
 * Noto Sans SC Medium 2.004 from Noto Sans CJK
 * (https://github.com/notofonts/noto-cjk), an unaltered subset converted for
 * LVGL by tools/muse/gen_cjk_sc_24_font.sh. Its line box is set to 28 px
 * (base line 6 px) for 24 px text.
 * © 2014-2021 Adobe (http://www.adobe.com/).
 * Licensed under the SIL Open Font License 1.1; see LICENSE-noto-cjk.txt.
 */

EOF
  sed -e 's|#include "lvgl/lvgl.h"|#include "lvgl.h"|' -e "s|$TMP/||g" \
      -e 's|^\([[:space:]]*\)\.line_height = [0-9]*,|\1.line_height = 28,|' \
      -e 's|^\([[:space:]]*\)\.base_line = [0-9]*,|\1.base_line = 6,|' "$TMP/font.c"; } > "$OUT"
echo "wrote $OUT"
