#pragma once
#include <stdint.h>

namespace home {
// Decimal triplets, each component at most five digits. Zero denotes invalid.
constexpr uint64_t firmwareRank(const char* text, unsigned part = 0, unsigned digits = 0,
                                uint64_t current = 0, uint64_t rank = 0) {
    return *text >= '0' && *text <= '9' && digits < 5
        ? firmwareRank(text + 1, part, digits + 1, current * 10 + (*text - '0'), rank)
        : *text == '.' && digits && part < 2
            ? firmwareRank(text + 1, part + 1, 0, 0, rank * 100000 + current)
            : *text == '\0' && digits && part == 2 ? rank * 100000 + current + 1 : 0;
}

static_assert(firmwareRank("2.1.1") > firmwareRank("2.1.0"), "Accept forward updates");
static_assert(firmwareRank("2.1.9") < firmwareRank("2.1.10"), "Compare components numerically");
static_assert(firmwareRank("2.0.9") < firmwareRank("2.1.0"), "Identify downgrade");
static_assert(firmwareRank("2.1.1-beta") == 0 && firmwareRank("2..1") == 0, "Reject invalid versions");
}
