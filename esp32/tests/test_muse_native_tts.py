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
static struct {
    msg_t msgs[2];
    bool spoken, native, filling, silent;
    int native_try, native_peak, native_gaps;
    int64_t native_us, native_first_us;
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

    def test_a_voice_note_asks_for_a_spoken_reply_only_with_it(self):
        for flag, modality in ((), "text"), (("-DCONFIG_MUSE_NATIVE_TTS=1",), "voice"):
            out = subprocess.run([*shlex.split(os.environ.get("CC", "cc")), "-E", "-P", *flag, "-I", str(ROOT / "components/muse"),
                                  "-I", str(ROOT / "tests/link_fakes"), "-x", "c", "-"],
                                 input='#include "muse_chat_priv.h"\nMARK MUSE_CHAT_SPOKEN_MODALITY\n', capture_output=True, text=True)
            self.assertIn(f'MARK "{modality}"', out.stdout, out.stderr)


if __name__ == "__main__":
    unittest.main()
