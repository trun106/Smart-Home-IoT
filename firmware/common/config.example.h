#pragma once

// Use scripts/setup_hardware.py to generate config.local.h for the three roles.
#define SH_COORDINATOR_MAC "00:00:00:00:00:00"
#define SH_LIVING_MAC "00:00:00:00:00:00"
#define SH_BEDROOM_MAC "00:00:00:00:00:00"
#define SH_PRIMARY_KEY ""
#define SH_LIVING_KEY ""
#define SH_BEDROOM_KEY ""
#define SH_CHANNEL 6
#define SH_AP_PASSWORD ""
#define SH_WEB_PASSWORD ""

// Non-secret mode defaults and the fixed room pins live in hardware_profile.h.
#define SH_FW_VERSION "3.0.0"
