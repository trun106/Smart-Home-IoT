#include "../common/diagnostics.h"

home::BoardDiagnostic board;
uint32_t nextReport;

void setup() {
    Serial.begin(115200);
    board.begin();
}

void loop() {
    if (home::due(millis(), nextReport)) {
        nextReport = millis() + 1200;
        board.serialReport("diagnostic");
    }
    delay(5);
}
