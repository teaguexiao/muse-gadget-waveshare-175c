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
"""CONFIG_MUSE_NATIVE_TTS (muse_chat_session.cpp): how a reply's speech is asked
for, and when enough of it is here to play."""

import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

FAKE = r"""
#include <assert.h>
#include <ctype.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <string>
#include <vector>
#include "muse_chat_priv.h"
#define CONFIG_MUSE_NATIVE_TTS_PREBUFFER_KB 16
#define MP3_BUF (512 * 1024)
#define MP3_POLL_ROOM (72 * 1024)
enum kind_t { K_NONE, K_TTS };
struct stream_t { int64_t id; kind_t kind; int msg; } s_streams[2];
struct msg_t { char id[80]; uint32_t pcm_frames; };
#define MIC_RATE 16000
#define TEXT_CHARS_PER_S 16
static struct {
    msg_t msgs[2];
    bool spoken, native, filling, silent, native_cut, mp3_ended;
    int native_try, native_peak, native_gaps;
    int64_t native_us, native_first_us, native_last_us;
    size_t native_bytes, mp3_len;
} s_turn;
static int64_t s_now = 1;
static int64_t now_us(void) { return s_now; }
static bool speaker = true;
static bool muse_settings_speaker_on(void) { return speaker; }
static void mp3_reset(void) {}
static std::vector<std::string> asked;
static int64_t open_stream(kind_t k, const char *verb, const char *path, const char *, const char *accept, const char *, bool) {
    assert(!strcmp(verb, "GET") && !strcmp(accept, "audio/mpeg"));
    asked.push_back(path);
    s_streams[0] = {7, k, -1};
    return 7;
}
static stream_t *find_stream(int64_t id) { return s_streams[0].id == id ? &s_streams[0] : nullptr; }
static void send_reset(int64_t id) { if (s_streams[0].id == id) s_streams[0] = {}; }
"""

MAIN = r"""
int main(void) {
    strcpy(s_turn.msgs[1].id, "01a2-b c");
    speaker = false;
    assert(!native_speak(1) && asked.empty());   /* muted: shown, nothing fetched */
    speaker = true;
    assert(native_speak(1) && s_turn.native && s_turn.filling && s_streams[0].msg == 1);
    assert(asked[0] == "/api/voice/tts-stream?message_id=assistant-msg-01a2-b%20c");   /* the transcript's id */
    assert(native_open(1) && asked[1] == "/api/voice/tts-stream?message_id=01a2-b%20c");
    assert(native_open(1) && asked[2] == "/voice/tts-stream?message_id=assistant-msg-01a2-b%20c");
    assert(native_open(1) && asked[3] == "/voice/tts-stream?message_id=01a2-b%20c");
    assert(!native_open(1) && asked.size() == 4);   /* then it's shown in silence */
    native_cancel();
    assert(!s_turn.native && !s_streams[0].id);

    /* 100 bytes of text: about 105 KB, 6.6 s. */
    auto at = [](int ms, size_t got) { s_turn.native_first_us = 1; s_now = 1 + ms * 1000LL; s_turn.native_bytes = s_turn.mp3_len = got; return native_enough(100); };
    assert(!at(600, 8 * 1024));      /* under the least */
    assert(!at(100, 60 * 1024));     /* a first burst says nothing of the rate */
    assert(at(600, 20 * 1024));      /* fast: at once */
    assert(!at(3000, 33 * 1024));    /* 11 KB/s, slower than it plays: waits... */
    assert(at(5800, 64 * 1024));     /* ...until the rest will be in time */
    assert(at(9000, 110 * 1024));    /* all of it, by its text */
    assert(at(60000, 430 * 1024));   /* the buffer nearly full: never stuck */

    /* Once begun: pauses of several seconds are a slow network's; 20 s of nothing is the end of it. */
    s_turn.native_bytes = 0;
    assert(!native_stalled(true));   /* not begun: the wait for the first bytes is another */
    s_turn.native_bytes = 50 * 1024;
    int64_t last = s_turn.native_last_us = s_now;
    for (int s = 1; s <= 20; s++) { s_now = last + s * 1000000LL; assert(!native_stalled(true)); }
    s_now++;
    assert(native_stalled(true));
    assert(!native_stalled(false));   /* our own buffer was full: the VM couldn't send... */
    s_now += 19 * 1000000LL;
    assert(!native_stalled(true));    /* ...and has all of its time once there's room */
    s_now += 2 * 1000000LL;
    assert(native_stalled(true));
    s_turn.mp3_ended = true;
    assert(!native_stalled(true));
    /* The text it didn't get to is shown at reading pace; none for speech that ended as it should. */
    s_turn.native_bytes = 105000;    /* 100 bytes of text spoken */
    assert(native_unspoken(260) == 0);
    s_turn.native_cut = true;
    assert(native_unspoken(260) == 10 * MIC_RATE && native_unspoken(90) == 0);
    puts("PASS");
}
"""


# decode() and what it calls, over an MP3 whose every 100 bytes are 100 frames (16 kbit/s, 8 a sample).
DECODE_FAKE = r"""
static const char *TAG = "t";
#define ESP_LOGI(tag, ...) ((void)(tag))
#define ESP_LOGW(tag, ...) ((void)(tag))
#include "muse_tts.h"
#define MIC_RATE 16000
#define TEXT_CHARS_PER_S 16
#define TEXT_HOLD_S 2
#define TEXT_MAX 4096
#define CAPTION_LEN(t) strlen(t)
#define MP3_HOLD 200
#define MINIMP3_MAX_SAMPLES_PER_FRAME 2304
enum tts_t { TTS_NONE, TTS_QUEUED, TTS_ACTIVE, TTS_FINISHED };
struct stream_t { int64_t id; kind_t kind; int msg; } s_streams[1];
struct msg_t { char id[80]; uint32_t pcm_frames, pcm_start, pcm_end; size_t len; tts_t tts; bool emptied; };
struct mp3dec_t { int x; };
struct resampler_t { int x; };
struct mp3dec_frame_info_t { int frame_bytes, channels, hz, bitrate_kbps; };
enum mark_t { M_AUDIO, M_MP3 };
static void mark(mark_t) {}
struct gen_t { uint32_t load() { return 0; } } s_gen;
struct tts_ptr_t { const muse_tts_provider_t *load() { return nullptr; } } s_tts;
static struct {
    msg_t msgs[1];
    char *texts;
    bool spoken, native, filling, silent, native_cut, mp3_ended;
    int native_try, native_peak, native_gaps, tts_msg, kbps, down_rate;
    int64_t native_us, native_first_us, native_last_us;
    size_t native_bytes, mp3_len;
    uint32_t gen, pcm_out;
    uint8_t mp3[MP3_BUF];
    mp3dec_t dec;
    resampler_t down;
} s_turn;
static int64_t s_now = 1;
static int64_t now_us(void) { return s_now; }
static bool muse_settings_speaker_on(void) { return true; }
static void mp3_reset(void) { s_turn.mp3_len = 0; s_turn.mp3_ended = false; s_turn.kbps = 0; }
static int resets;
static int64_t open_stream(kind_t k, const char *, const char *, const char *, const char *, const char *, bool) { s_streams[0] = {7, k, 0}; return 7; }
static stream_t *find_stream(int64_t) { return &s_streams[0]; }
static void send_reset(int64_t) { resets++; s_streams[0] = {}; }
static int16_t s_pcm[4608], s_pcm16[4608];
static int s_out;   /* the reply buffer: always room, and empty once played */
static size_t xStreamBufferSpacesAvailable(int) { return 65536; }
static bool xStreamBufferIsEmpty(int) { return true; }
static void xStreamBufferSend(int, const void *, size_t, int) {}
static int mp3dec_decode_frame(mp3dec_t *, const uint8_t *, int len, int16_t *, mp3dec_frame_info_t *i) {
    *i = {len < 100 ? 0 : 100, 1, 16000, 8};
    return len < 100 ? 0 : 1600;
}
static void resampler_init(resampler_t *, int, int) {}
static size_t resample(resampler_t *, const int16_t *, int n, int16_t *) { return n; }
"""

DECODE_MAIN = r"""
int main(void) {
    static char text[TEXT_MAX];
    memset(text, 'a', 260);
    s_turn.texts = text;
    for (int stalls = 0; stalls < 2; stalls++) {
        s_turn.msgs[0] = {};
        strcpy(s_turn.msgs[0].id, "m");
        s_turn.msgs[0].tts = TTS_ACTIVE;
        s_turn.msgs[0].len = 260;
        s_turn.pcm_out = 0; s_turn.tts_msg = 0; resets = 0;
        assert(native_speak(0));
        s_turn.native_bytes = s_turn.mp3_len = 105000; s_turn.native_first_us = s_turn.native_last_us = s_now;
        if (!stalls) s_turn.mp3_ended = true;   /* the VM ended it: all there is */
        for (int i = 0; i < 21 && s_turn.tts_msg == 0; i++) { decode(); assert(!stalls || !resets || i > 19); s_now += 1000000; }
        for (int i = 0; i < 2 && s_turn.tts_msg == 0; i++) decode();
        uint32_t said = 1050 * 1600;
        assert(resets == stalls && s_turn.tts_msg == -1 && s_turn.msgs[0].tts == TTS_FINISHED && !s_turn.silent);
        /* 100 bytes were spoken; the other 160 stay up 10 s, and then the usual 2 s. */
        assert(s_turn.pcm_out == said + (stalls ? 12 * MIC_RATE : 0));
        assert(s_turn.msgs[0].pcm_frames == said + (stalls ? 10 * MIC_RATE : 0) && s_turn.msgs[0].pcm_end == s_turn.pcm_out);
    }
    puts("PASS");
}
"""


class NativeTts(unittest.TestCase):
    def test_requests_and_buffering(self):
        source = (ROOT / "components/muse/muse_chat_session.cpp").read_text()
        block = source[source.index("#define NATIVE_TTS_WAIT_US"):source.index("/* Asks for message i to be spoken")]
        block = block[:block.rindex("#endif")]
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / "t.cpp", Path(tmp) / "t"
            src.write_text(FAKE + block + MAIN)
            built = subprocess.run([*shlex.split(os.environ.get("CXX", "c++")), "-std=gnu++17", "-Wall", "-Wno-unused-function",
                                    "-DCONFIG_MUSE_NATIVE_TTS=1", "-I", str(ROOT / "components/muse"),
                                    "-I", str(ROOT / "tests/link_fakes"), str(src), "-o", str(exe)],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            ran = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual((ran.returncode, ran.stdout.strip()), (0, "PASS"), ran.stderr)

    def test_speech_cut_short_plays_what_came_then_shows_the_rest(self):
        source = (ROOT / "components/muse/muse_chat_session.cpp").read_text()

        def function(signature):
            at = source.index(signature)
            return source[at:source.index("\n}\n", at) + 3]
        block = source[source.index("#define NATIVE_TTS_WAIT_US"):source.index("/* Asks for message i to be spoken")]
        block = block[:block.rindex("#endif")]
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / "t.cpp", Path(tmp) / "t"
            src.write_text(FAKE.split("struct stream_t")[0] + DECODE_FAKE + block
                           + "".join(function(f) for f in ("static void tts_cancel(void)\n{", "static void pace_shown(msg_t &m, int i)\n{",
                                                           "static void tts_pump(void)\n{", "static void pace_silently(void)\n{",
                                                           "static void decode(void)\n{")) + DECODE_MAIN)
            built = subprocess.run([*shlex.split(os.environ.get("CXX", "c++")), "-std=gnu++17", "-Wall",
                                    "-Wno-unused-function", "-DCONFIG_MUSE_NATIVE_TTS=1", "-I", str(ROOT / "components/muse"),
                                    "-I", str(ROOT / "tests/link_fakes"), str(src), "-o", str(exe)],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            ran = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual((ran.returncode, ran.stdout.strip()), (0, "PASS"), ran.stderr)

    def test_a_voice_note_asks_for_a_spoken_reply_only_with_it(self):
        for flag, modality in ((), "text"), (("-DCONFIG_MUSE_NATIVE_TTS=1",), "voice"):
            out = subprocess.run([*shlex.split(os.environ.get("CC", "cc")), "-E", "-P", *flag, "-I", str(ROOT / "components/muse"),
                                  "-I", str(ROOT / "tests/link_fakes"), "-x", "c", "-"],
                                 input='#include "muse_chat_priv.h"\nMARK MUSE_CHAT_SPOKEN_MODALITY\n', capture_output=True, text=True)
            self.assertIn(f'MARK "{modality}"', out.stdout, out.stderr)


if __name__ == "__main__":
    unittest.main()
