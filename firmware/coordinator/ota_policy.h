#pragma once

#include <cstring>
#include "ota_version.h"

namespace home {
enum class OtaAssignment { invalid, downgrade, current, upgrade };

inline bool otaWifiConfigurationValid(const char* security, size_t passwordLength) {
    if (!strcmp(security, "open")) return passwordLength == 0;
    return !strcmp(security, "protected") && passwordLength >= 8 && passwordLength <= 63;
}

inline OtaAssignment otaAssignment(const char* title, const char* expectedTitle, const char* version,
                                   const char* installed, const char* algorithm, const char* checksum,
                                   size_t length, size_t capacity) {
    constexpr char hex[] = "abcdefABCDEF0123456789";
    if (strcmp(title, expectedTitle) || strcmp(algorithm, "SHA256") || strlen(checksum) != 64 ||
        strspn(checksum, hex) != 64 || !length || length > capacity) return OtaAssignment::invalid;
    const auto candidate = firmwareRank(version);
    const auto baseline = firmwareRank(installed);
    if (candidate <= 1 || baseline <= 1) return OtaAssignment::invalid;
    if (candidate < baseline) return OtaAssignment::downgrade;
    return candidate == baseline ? OtaAssignment::current : OtaAssignment::upgrade;
}

inline bool otaStartAllowed(bool configured, bool busy, bool pendingCommands, bool roomsReady) {
    return configured && !busy && !pendingCommands && roomsReady;
}

inline bool otaVerifiedTransfer(size_t received, size_t expected, bool imageValid, bool hashMatches) {
    return expected && received == expected && imageValid && hashMatches;
}

inline bool otaRoomRecovered(uint32_t seen, uint32_t uplinkReady, uint32_t now) {
    return static_cast<int32_t>(seen - uplinkReady) > 0 && now - seen < 10000;
}

inline const char* otaBootOutcome(bool expectedVersion, bool channelRestored, bool bothRooms) {
    if (!expectedVersion) return "FAILED";
    if (!channelRestored) return "RADIO_RECOVERY_FAILED";
    return bothRooms ? "UPDATED" : "WAITING_FOR_ROOMS";
}
}
