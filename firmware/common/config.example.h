#pragma once

// Copy to config.local.h. Use actual station MACs and exactly 16 random bytes
// per key, represented here as C strings of 16 printable characters.
#define SH_COORDINATOR_MAC "00:00:00:00:00:00"
#define SH_LIVING_MAC "00:00:00:00:00:00"
#define SH_BEDROOM_MAC "00:00:00:00:00:00"
#define SH_PRIMARY_KEY ""
#define SH_LIVING_KEY ""
#define SH_BEDROOM_KEY ""
#define SH_CHANNEL 6
#define SH_AP_PASSWORD ""
#define SH_WEB_PASSWORD ""

// External signals remain disabled until the enclosure and wiring are verified.
#define SH_LIVING_FAN_PIN -1
#define SH_LIVING_LED_PIN -1
#define SH_LIVING_PIR_PIN -1
#define SH_LIVING_LIGHT_PIN -1
#define SH_BEDROOM_FAN_PIN -1
#define SH_BEDROOM_PIR_PIN -1
#define SH_BEDROOM_RGB_PIN -1
#define SH_FAN_ACTIVE_LEVEL HIGH
#define SH_LED_ACTIVE_LEVEL HIGH
#ifndef SH_FW_VERSION
#define SH_FW_VERSION "2.1.0"
#endif
