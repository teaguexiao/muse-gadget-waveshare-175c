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
"""One ping of a gateway (main/ping_once.c): only its own answer counts, and a
packet cut short or with a bad header length is passed over, unread."""

import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))   # its helpers, also when run from esp32/ as tests.<module>
from host_sanitizers import sanitizer_flags  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

# lwIP, as far as ping_once.c uses it.
FAKE = r"""
#pragma once
#include <stdint.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <netinet/in.h>
#include <unistd.h>
struct icmp_echo_hdr { uint8_t type, code; uint16_t chksum, id, seqno; };
struct ip_hdr { uint8_t vhl, tos; uint16_t len, id, off; uint8_t ttl, proto; uint16_t sum; struct { uint32_t addr; } src, dest; };
#define ICMP_ECHO 8
#define ICMP_ER 0
#define IPH_HL_BYTES(h) (((h)->vhl & 15) * 4)
#define lwip_htons htons
#define inet_chksum(p, n) ((void)(p), (void)(n), (uint16_t)0)
int t_socket(int, int, int); int t_close(int);
long t_sendto(int, const void *, size_t, int, const struct sockaddr *, socklen_t);
long t_recv(int, void *, size_t, int);
#define socket t_socket
#define close t_close
#define sendto t_sendto
#define recv t_recv
static inline int t_setsockopt(int fd, int level, int name, const void *value, size_t size) {
    (void)fd, (void)level, (void)name, (void)value, (void)size;
    return 0;
}
#define setsockopt t_setsockopt
"""

HARNESS = r"""
#include "fake.h"
#include "ping_once.h"
#include <assert.h>
#include <stdio.h>
#undef assert
#define assert(c) do { if (!(c)) { fprintf(stderr, "line %d: %s\n", __LINE__, #c); return 1; } } while (0)
static struct icmp_echo_hdr asked;
static int opened, kind[8], kinds, at;
int t_socket(int a, int b, int c) { (void)a; (void)b; (void)c; opened++; return 3; }
int t_close(int fd) { (void)fd; opened--; return 0; }
long t_sendto(int fd, const void *p, size_t n, int f, const struct sockaddr *to, socklen_t l) {
    (void)fd; (void)f; (void)to; (void)l; memcpy(&asked, p, sizeof(asked)); return (long)n;
}
enum { GOOD, SHORT, NO_HEAD, LONG_HEAD, OTHER_HOST, OTHER_PING, ECHO, OPTIONS };
long t_recv(int fd, void *buf, size_t cap, int f) {
    (void)fd; (void)f;
    if (at == kinds) return -1;   /* timed out */
    int k = kind[at++], head = k == OPTIONS ? 24 : 20;
    uint8_t p[64] = {0};
    struct ip_hdr ip = {.vhl = 0x40 | (k == NO_HEAD ? 0 : k == LONG_HEAD ? 15 : head / 4), .src.addr = k == OTHER_HOST ? 9 : 7};
    struct icmp_echo_hdr e = asked;
    e.type = k == ECHO ? ICMP_ECHO : ICMP_ER;
    if (k == OTHER_PING) e.id ^= 1;
    memcpy(p, &ip, sizeof(ip)); memcpy(p + (k == NO_HEAD ? 0 : head), &e, sizeof(e));
    long n = k == SHORT ? 6 : head + (long)sizeof(e);
    assert((size_t)n <= cap);
    memcpy(buf, p, (size_t)n);
    return n;
}
static int ask(int n, const int *k) { for (int i = 0; i < n; i++) kind[i] = k[i]; kinds = n; at = 0; return ping_once(7, 1000); }
#define ASK(...) ask(sizeof((int[]){__VA_ARGS__}) / sizeof(int), (int[]){__VA_ARGS__})
int main(void) {
    assert(ASK(GOOD) == 1 && ASK(OPTIONS) == 1);
    assert(ask(0, NULL) == 0);
    assert(ASK(SHORT, NO_HEAD, LONG_HEAD, OTHER_HOST, OTHER_PING, ECHO) == 0);
    assert(ASK(SHORT, NO_HEAD, LONG_HEAD, GOOD) == 1);
    assert(!opened);
    puts("PASS");
    return 0;
}
"""


class PingOnce(unittest.TestCase):
    def test_only_the_gateways_own_answer_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            (stage / "lwip").mkdir()
            (stage / "fake.h").write_text(FAKE)
            for name in ("icmp.h", "inet_chksum.h", "ip4.h", "sockets.h"):
                (stage / "lwip" / name).write_text('#include "fake.h"\n')
            (stage / "t.c").write_text(HARNESS)
            built = subprocess.run([*shlex.split(os.environ.get("CC", "cc")), "-std=gnu11", "-Wall", "-Wextra", "-Werror",
                                    *sanitizer_flags(), "-I", tmp, "-I", str(ROOT / "main"), str(stage / "t.c"),
                                    str(ROOT / "main/ping_once.c"), "-o", str(stage / "t")], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            ran = subprocess.run([str(stage / "t")], capture_output=True, text=True)
            self.assertEqual((ran.returncode, ran.stdout.strip()), (0, "PASS"), ran.stderr)


if __name__ == "__main__":
    unittest.main()
