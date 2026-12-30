/*
 * Copyright 2026 teaguexiao
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

#include "ping_once.h"

#include <stdatomic.h>
#include <string.h>

#include "lwip/icmp.h"
#include "lwip/inet_chksum.h"
#include "lwip/ip4.h"
#include "lwip/sockets.h"

bool ping_once(uint32_t addr, int timeout_ms) {
    int fd = socket(AF_INET, SOCK_RAW, IPPROTO_ICMP);
    if (fd < 0) return true;   // no telling: say nothing of it
    struct timeval wait = {.tv_sec = timeout_ms / 1000, .tv_usec = timeout_ms % 1000 * 1000};
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &wait, sizeof(wait));
    static _Atomic uint16_t s_seq;   // the heartbeat and >net.check may both be here
    struct icmp_echo_hdr echo = {.type = ICMP_ECHO, .id = 0x4d47, .seqno = lwip_htons((uint16_t)(atomic_fetch_add(&s_seq, 1) + 1))};
    echo.chksum = inet_chksum(&echo, sizeof(echo));
    struct sockaddr_in to = {.sin_family = AF_INET, .sin_addr.s_addr = addr};
    bool answered = false;
    if (sendto(fd, &echo, sizeof(echo), 0, (struct sockaddr *)&to, sizeof(to)) == (int)sizeof(echo)) {
        uint8_t in[64];
        int n;
        for (int i = 0; i < 8 && !answered && (n = recv(fd, in, sizeof(in), 0)) > 0; i++) {   // others' pings come here too
            const struct ip_hdr *ip = (const struct ip_hdr *)in;
            int head = n < (int)sizeof(*ip) ? 0 : IPH_HL_BYTES(ip);
            if (head < (int)sizeof(*ip) || n < head + (int)sizeof(echo) || ip->src.addr != addr) continue;
            struct icmp_echo_hdr got;
            memcpy(&got, in + head, sizeof(got));
            answered = got.type == ICMP_ER && got.id == echo.id && got.seqno == echo.seqno;
        }
    }
    close(fd);
    return answered;
}
