#include "../common/room_node.h"

home::RoomNode node(1, SH_LIVING_FAN_PIN, SH_LIVING_LED_PIN, SH_LIVING_PIR_PIN, SH_LIVING_LIGHT_PIN, -1);

void setup() { node.begin(); }
void loop() { node.tick(); delay(1); }
