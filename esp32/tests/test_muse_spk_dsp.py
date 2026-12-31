# Copyright (c) Meta Platforms, Inc. and affiliates.
# Modified for muse-gadget-waveshare-175c by teaguexiao; see .github/CHANGES.md.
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

"""The ESP-Mosaico's speaker: its volume map (volume 100 = DAC -5 dB, the
NS4150B's clip) and the speech loudness chain on every reply and sound it
plays (components/muse/muse_spk_dsp.c).

tests/muse_spk_dsp_harness.c runs the chain (its ceilings, a settings change
mid-signal), its settings (the NVS blob, the range check)
and the volume map's ceiling at the DAC;
tests/muse_spk_barge_harness.c runs it through the barge-in
pause on the real muse_audio_tx core and the TX driver model.
"""

from __future__ import annotations

import math
import os
import re
import shlex
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # its helpers, also when run from esp32/ as tests.<module>
from host_sanitizers import sanitizer_flags  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MUSE = ROOT / 'components/muse'
MG = ROOT / 'components/muse_gadget_ble'
RATE = 16000
CEIL = round(32768 * 10 ** (-1 / 20))   # the limiter's -1 dBFS as a sample (29205)


class SpkDsp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cc = shlex.split(os.environ.get('CC', 'cc'))
        cls.exe = Path(cls.tmp.name) / 'dsp'
        subprocess.run([*cc, '-std=c11', '-D_DEFAULT_SOURCE', '-Wall', '-Wextra', '-Werror', '-O2', '-I', str(MUSE),
                        str(ROOT / 'tests/muse_spk_dsp_harness.c'), str(MUSE / 'muse_spk_dsp.c'), '-lm',
                        '-o', str(cls.exe)], check=True)

    def run_h(self, *args):
        return subprocess.run([str(self.exe), *map(str, args)], capture_output=True, text=True, check=True).stdout

    # ---- the limiter and the final clamp ----

    def test_limiter_ceiling_never_exceeded(self):
        out = self.run_h('ceiling').split('\n')
        worst = int([l for l in out if l.startswith('worst')][0].split()[1])
        self.assertLessEqual(worst, CEIL)   # full-scale noise, sweeps, clicks, squares, the torture mix
        for seed in (1, 2, 3):
            peak = int(self.run_h('torture', seed, 700, -30, 4, 20, -1).split('\n')[0].split()[1])
            self.assertLessEqual(peak, CEIL, seed)
        # with nothing in front (no HPF, no compression, +20 dB makeup): the limiter alone holds it
        out = self.run_h('torture', 9, 0, 0, 1, 20, -1).split('\n')
        self.assertLessEqual(int(out[0].split()[1]), CEIL)
        st = [float(v) for v in out[1].split()[1:]]
        self.assertGreater(st[2], 15)   # it did reduce, hard
        self.assertLessEqual(st[4], -1.0 + 1e-3)

    def test_final_clamp_at_the_dac_never_over_minus_6_at_volume_100(self):
        # The chain's largest sample, through the Mosaico's volume 100 (ES8311 -5.0 dB): DAC -6 dBFS at most.
        out = self.run_h('ceiling').split('\n')
        worst = int([l for l in out if l.startswith('worst')][0].split()[1])
        vol = self.volmap()
        dac_db = 20 * math.log10(worst / 32768) + vol[100][2]
        self.assertLessEqual(dac_db, -6.0 + 0.001)

    # ---- a retune ----

    def test_a_settings_change_mid_reply_doesnt_click(self):
        m = re.search(r'retune largest step (\d+)', self.run_h('retune'))
        # a 1 kHz sine's own largest step at the ceiling: 2 sin(pi/16) x 29205 = 11395
        self.assertLessEqual(int(m.group(1)), 11400)

    # ---- the settings ----

    def test_defaults_shared_config_and_range_check(self):
        out = self.run_h('config').split('\n')
        self.assertEqual(out[1], 'set 500.0 gen_changed=1 off=1 gen_changed2=1 even=1')
        # 700/-30/4/20 and HPF 0 in; HPF 40, THR +1, RATIO 0.5, MAKEUP 31 out; the corners in; NaN never
        self.assertEqual(out[2], 'ok 1 1 0 0 0 0 1')
        self.assertEqual(out[3], 'ok_nan 0')

    def blob(self, ver, on, hpf, thr, ratio, makeup, pad=b'\0\0', extra=b''):
        return (bytes([ver, on]) + pad + struct.pack('<4f', hpf, thr, ratio, makeup) + extra).hex()

    def test_nvs_blob_versioning(self):
        good = self.blob(1, 0, 500, -24, 3, 12)
        cases = [good,
                 self.blob(2, 1, 500, -24, 3, 12),                 # another version: the defaults
                 self.blob(0, 1, 500, -24, 3, 12),
                 self.blob(1, 2, 500, -24, 3, 12),                 # on out of range
                 self.blob(1, 1, 40, -24, 3, 12),                  # a value out of range
                 self.blob(1, 1, 500, -24, 3, 31),
                 self.blob(1, 1, float('nan'), -24, 3, 12),
                 self.blob(1, 1, 500, -24, 3, 12, extra=b'\0'),    # too long
                 good[:-2],                                        # too short
                 self.blob(1, 1, 0, -60, 20, 0)]                   # the corners
        out = [l.split() for l in self.run_h('blob', 'pack', *cases).split('\n') if l]
        # the stored blob's layout, byte for byte
        self.assertEqual(out[0], ['pack', self.blob(1, 0, 500, -30, 4, 12.5)])
        rows = out[1:]
        self.assertEqual(rows[0], ['unpack', '1', '500.00', '-24.00', '3.00', '12.00', 'on=0'])
        for r in rows[1:9]:
            self.assertEqual(r, ['unpack', '0', '700.00', '-30.00', '4.00', '20.00', 'on=1'], r)
        self.assertEqual(rows[9], ['unpack', '1', '0.00', '-60.00', '20.00', '0.00', 'on=1'])

    # ---- the volume map ----

    def volmap(self, board_file='boards/board_esp_mosaico.c'):
        board = (MUSE / board_file).read_text()
        top = float(re.search(r'#define\s+SPK_VOL_TOP_DB\s+\((-?[\d.]+)f\)', board).group(1))
        pa = float(re.search(r'#define\s+SPK_HW_PA_V\s+([\d.]+)f', board).group(1))
        dac = float(re.search(r'#define\s+SPK_HW_DAC_V\s+([\d.]+)f', board).group(1))
        out = self.run_h('volmap', top, pa, dac, 0).split('\n')
        self.assertEqual(out[0], 'hw 0.0000')
        rows = {}
        for l in out[1:]:
            if l.startswith('vol'):
                _, v, db, reg, regdb = l.split()
                rows[int(v)] = (float(db), int(reg), float(regdb))
        return rows

    def test_opengnd_sku01_volume_map_and_ceiling(self):
        out = self.run_h('ceiling').split('\n')
        worst = int([l for l in out if l.startswith('worst')][0].split()[1])
        vol = self.volmap('boards/board_opengnd_sku01.c')
        self.assertEqual(vol[100][0], -7.5)
        self.assertEqual(vol[100][1], 0xB0)
        self.assertEqual(vol[100][2], -7.5)
        self.assertEqual(vol[0][1], 0)   # volume 0 mutes
        dac_db = 20 * math.log10(worst / 32768) + vol[100][2]
        self.assertLessEqual(dac_db, -8.5 + 0.001)

    def test_waveshare_175c_louder_at_the_top_and_as_before_below(self):
        board = (MUSE / 'boards/board_waveshare_s3_175c.c').read_text()
        d = {k: float(re.search(rf'#define SPK_{k} \(?(-?[\d.]+)f\)?', board).group(1))
             for k in ('VOL_TOP_DB', 'VOL_BOTTOM_DB', 'DSP_HPF_HZ', 'DSP_THR_DB', 'DSP_RATIO', 'DSP_MAKEUP_DB')}
        hw = 20 * math.log10(5.0 / 3.3)   # .hw_gain's 5.0 and 3.3 V: what the ES8311 driver adds
        self.assertIn('.hw_gain = { .pa_voltage = 5.0, .codec_dac_voltage = 3.3 }', board)
        self.assertLessEqual(d['VOL_TOP_DB'] + hw - 1.0, 0.0)   # the limiter's -1 dBFS never clips in the DAC
        driver = """
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include "muse_spk_dsp.h"
/* Speech-like: 200 ms syllables of noise around 1 kHz, at the level given; the change in RMS and the peak. */
int main(int argc, char **argv) {
    muse_spk_dsp_cfg_t c; muse_spk_dsp_defaults(&c);
    c.hpf_hz = (float)atof(argv[1]); c.thr_db = (float)atof(argv[2]);
    c.ratio = (float)atof(argv[3]); c.makeup_db = (float)atof(argv[4]);
    double level = pow(10, atof(argv[5]) / 20), in = 0, out = 0, peak = 0, y1 = 0, y2 = 0;
    static muse_spk_dsp_t d; muse_spk_dsp_init(&d, &c, 16000);
    srand(1);
    for (int i = 0; i < 16000 * 5 && argc == 6; i++) {
        double y = 1.72 * y1 - 0.9 * y2 + (rand() / (double)RAND_MAX - .5) * .62; y2 = y1; y1 = y;
        double v = y * level * pow(sin(M_PI * (i % 3200) / 3200.0), 2) * 1.6;
        int16_t s = (int16_t)(32767 * (v > 1 ? 1 : v < -1 ? -1 : v));
        in += (double)s * s;
        muse_spk_dsp_process(&d, &s, 1);
        out += (double)s * s; peak = fabs(s) > peak ? fabs(s) : peak;
    }
    printf("%f %f %f", 10 * log10(in / 80000) - 90.3, 10 * log10(out / in), 20 * log10(peak / 32768));
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / 'd.c', Path(tmp) / 'd'
            src.write_text(driver)
            subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=gnu11', '-O2', '-I', str(MUSE), str(src),
                            str(MUSE / 'muse_spk_dsp.c'), '-lm', '-o', str(exe)], check=True)
            for rms in (-20, -26):
                level, gain, peak = map(float, subprocess.run(
                    [str(exe), *(str(d['DSP_' + k]) for k in ('HPF_HZ', 'THR_DB', 'RATIO', 'MAKEUP_DB')), str(rms)],
                    capture_output=True, text=True, check=True).stdout.split())
                self.assertAlmostEqual(level, rms, delta=2)
                self.assertLessEqual(peak, -1.0 + 0.01)
                for v in range(1, 101):
                    was = -50 * (1 - v / 100)
                    now = d['VOL_BOTTOM_DB'] + (d['VOL_TOP_DB'] - d['VOL_BOTTOM_DB']) * v / 100 + gain
                    if v <= 30:
                        self.assertLess(abs(now - was), 4.5, (rms, v))   # a quiet setting stays quiet
                    if v == 100:
                        self.assertGreater(now - was, 3.5, rms)

    def test_board_default_hpf_and_nvs_load(self):
        board = (MUSE / 'boards/board_opengnd_sku01.c').read_text()
        hpf = float(re.search(r'#define\s+SPK_DSP_HPF_HZ\s+([\d.]+)f', board).group(1))
        self.assertEqual(hpf, 400.0)
        cc = shlex.split(os.environ.get('CC', 'cc'))
        fake_nvs_h = """
#pragma once
#include <stddef.h>
#include <stdint.h>
typedef int esp_err_t;
typedef int nvs_handle_t;
typedef enum { NVS_READONLY, NVS_READWRITE } nvs_open_mode_t;
#define ESP_OK 0
#define ESP_ERR_NVS_NOT_FOUND 0x1102
#define ESP_ERR_NO_MEM 0x101
esp_err_t nvs_open(const char *ns, nvs_open_mode_t mode, nvs_handle_t *out);
esp_err_t nvs_get_blob(nvs_handle_t h, const char *key, void *out, size_t *len);
esp_err_t nvs_set_blob(nvs_handle_t h, const char *key, const void *val, size_t len);
esp_err_t nvs_commit(nvs_handle_t h);
void nvs_close(nvs_handle_t h);
"""
        driver_c = """
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "nvs.h"
#include "muse_spk_dsp.h"

static int g_open_err = ESP_OK;
static int g_has_blob = 0;
static uint8_t g_blob[64];
static size_t g_blob_len = 0;
static int g_writes = 0;

esp_err_t nvs_open(const char *ns, nvs_open_mode_t mode, nvs_handle_t *out) {
    (void)ns; (void)mode;
    if (g_open_err != ESP_OK) return g_open_err;
    *out = 1;
    return ESP_OK;
}
esp_err_t nvs_get_blob(nvs_handle_t h, const char *key, void *out, size_t *len) {
    (void)h; (void)key;
    if (!g_has_blob) return ESP_ERR_NVS_NOT_FOUND;
    if (out && *len >= g_blob_len) memcpy(out, g_blob, g_blob_len);
    *len = g_blob_len;
    return ESP_OK;
}
esp_err_t nvs_set_blob(nvs_handle_t h, const char *key, const void *val, size_t len) {
    (void)h; (void)key;
    g_writes++;
    if (len <= sizeof(g_blob)) {
        memcpy(g_blob, val, len);
        g_blob_len = len;
        g_has_blob = 1;
    }
    return ESP_OK;
}
esp_err_t nvs_commit(nvs_handle_t h) { (void)h; return ESP_OK; }
void nvs_close(nvs_handle_t h) { (void)h; }

int main(int argc, char **argv) {
    if (argc < 4) return 2;
    float board_hpf = (float)atof(argv[1]);
    g_open_err = atoi(argv[2]);
    if (strcmp(argv[3], "none") != 0) {
        size_t n = strlen(argv[3]) / 2;
        for (size_t i = 0; i < n && i < sizeof(g_blob); i++) {
            unsigned v = 0;
            sscanf(argv[3] + 2 * i, "%2x", &v);
            g_blob[i] = (uint8_t)v;
        }
        g_blob_len = n;
        g_has_blob = 1;
    }
    if (board_hpf > 0.0f) muse_spk_dsp_set_default_hpf(board_hpf);
    if (argc == 7) muse_spk_dsp_set_default_comp((float)atof(argv[4]), (float)atof(argv[5]), (float)atof(argv[6]));
    muse_spk_dsp_cfg_t cfg;
    bool on = false;
    muse_spk_dsp_config(&cfg, &on, NULL);
    printf("hpf=%.1f thr=%.1f ratio=%.1f makeup=%.1f on=%d writes=%d saved_len=%zu\\n",
           cfg.hpf_hz, cfg.thr_db, cfg.ratio, cfg.makeup_db, on, g_writes, g_blob_len);
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            (td / 'nvs.h').write_text(fake_nvs_h)
            (td / 'driver.c').write_text(driver_c)
            exe = td / 'nvs_default_test'
            subprocess.run([*cc, '-std=c11', '-D_DEFAULT_SOURCE', '-DMUSE_SPK_DSP_TEST_NVS',
                            '-Wall', '-Wextra', '-Werror', '-O2',
                            '-I', str(td), '-I', str(MUSE),
                            str(td / 'driver.c'), str(MUSE / 'muse_spk_dsp.c'), '-lm',
                            '-o', str(exe)], check=True)
            def run_case(board_hpf, open_err, hex_blob, *comp):
                return subprocess.run([str(exe), str(board_hpf), str(open_err), hex_blob, *map(str, comp)],
                                      capture_output=True, text=True, check=True).stdout.strip()
            # 1. No NVS record: uses 400 Hz board default and writes nothing
            self.assertEqual(run_case(400, 0, 'none'),
                             'hpf=400.0 thr=-30.0 ratio=4.0 makeup=20.0 on=1 writes=0 saved_len=0')
            # 2. Valid saved v1 record: preserved over board default, writes nothing
            saved_v1 = self.blob(1, 0, 500, -24, 3, 12)
            self.assertEqual(run_case(400, 0, saved_v1),
                             'hpf=500.0 thr=-24.0 ratio=3.0 makeup=12.0 on=0 writes=0 saved_len=20')
            # 3. Another blob version (v2): falls back to 400 Hz board default, writes nothing
            saved_v2 = self.blob(2, 0, 500, -24, 3, 12)
            self.assertEqual(run_case(400, 0, saved_v2),
                             'hpf=400.0 thr=-30.0 ratio=4.0 makeup=20.0 on=1 writes=0 saved_len=20')
            # 4. Failed first nvs_open (ESP_ERR_NO_MEM = 0x101): uses 400 Hz and leaves saved record untouched
            self.assertEqual(run_case(400, 0x101, saved_v1),
                             'hpf=400.0 thr=-30.0 ratio=4.0 makeup=20.0 on=1 writes=0 saved_len=20')
            # The board's compressor too (the 1.75C): the default until something's saved; out of range, not taken
            self.assertEqual(run_case(500, 0, 'none', -32, 5, 24),
                             'hpf=500.0 thr=-32.0 ratio=5.0 makeup=24.0 on=1 writes=0 saved_len=0')
            self.assertEqual(run_case(500, 0, saved_v1, -32, 5, 24),
                             'hpf=500.0 thr=-24.0 ratio=3.0 makeup=12.0 on=0 writes=0 saved_len=20')
            self.assertEqual(run_case(500, 0, 'none', -32, 0, 24),
                             'hpf=500.0 thr=-30.0 ratio=4.0 makeup=20.0 on=1 writes=0 saved_len=0')
            # 5. Board without override (0): stays at 700 Hz default
            self.assertEqual(run_case(0, 0, 'none'),
                             'hpf=700.0 thr=-30.0 ratio=4.0 makeup=20.0 on=1 writes=0 saved_len=0')


class SpkChainWiring(unittest.TestCase):
    """Every reply path to the speaker of a board with the chain, and the barge-in pause through it."""

    def test_barge_pause_through_the_chain(self):
        cc = shlex.split(os.environ.get('CC', 'cc'))
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'barge'
            build = subprocess.run(
                [*cc, '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-O1', *sanitizer_flags(),
                 '-I', str(MUSE), '-I', str(MG), str(ROOT / 'tests/muse_spk_barge_harness.c'),
                 str(MUSE / 'muse_audio_tx.c'), str(MUSE / 'muse_spk_dsp.c'), str(MG / 'mg_chain.c'), '-lm',
                 '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=300)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        for line in ('pause and tap: 300', 'chain output exact (no state jump)', 'rewind post-chain and written once',
                     'speaker exact after the ramp', 'hold\'s claim and flush in the pause: nothing of the reply again',
                     'stop keep: the chain\'s last 2 ms play', 'flush without a pause: the chain\'s tail, then the fade',
                     'control: a chain after the rewind replays'):
            self.assertIn(line, run.stdout)


if __name__ == '__main__':
    unittest.main()
