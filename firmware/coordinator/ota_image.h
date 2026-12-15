#pragma once
#include <esp_app_format.h>
#include <string.h>

#if CONFIG_IDF_TARGET_ESP32S3
#define SH_COORDINATOR_TITLE "smart-home-coordinator-yolouno"
#else
#define SH_COORDINATOR_TITLE "smart-home-coordinator"
#endif

namespace home {
constexpr char releasePrefix[] = SH_COORDINATOR_TITLE "@";
constexpr char coordinatorRelease[] = SH_COORDINATOR_TITLE "@" SH_FW_VERSION;
constexpr size_t imageHeaderBytes = sizeof(esp_image_header_t);

class OtaImageCheck {
public:
    explicit OtaImageCheck(const char* version) {
        snprintf(marker, sizeof(marker), "%s%s", releasePrefix, version);
        markerLength = strlen(marker) + 1;
    }

    bool feed(const uint8_t* data, size_t size) {
        if (headerSize < imageHeaderBytes) {
            const size_t bytes = std::min(size, imageHeaderBytes - headerSize);
            memcpy(header + headerSize, data, bytes);
            headerSize += bytes;
            if (headerSize < imageHeaderBytes) return true;
            esp_image_header_t parsed;
            memcpy(&parsed, header, sizeof(parsed));
            if (parsed.magic != ESP_IMAGE_HEADER_MAGIC || parsed.chip_id != CONFIG_IDF_FIRMWARE_CHIP_ID ||
                parsed.spi_size != ESP_IMAGE_FLASH_SIZE_4MB) {
                return false;
            }
        }
        if (!releaseFound) {
            for (size_t i = 0; i < size; ++i) {
                const char byte = static_cast<char>(data[i]);
                matched = byte == marker[matched] ? matched + 1 : (byte == marker[0] ? 1 : 0);
                if (matched == markerLength) {
                    releaseFound = true;
                    break;
                }
            }
        }
        return true;
    }

    bool complete() const { return headerSize == imageHeaderBytes && releaseFound; }

private:
    uint8_t header[imageHeaderBytes]{};
    char marker[sizeof(releasePrefix) + 18]{};
    size_t headerSize{}, markerLength{}, matched{};
    bool releaseFound{};
};
}
