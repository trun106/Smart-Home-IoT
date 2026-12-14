#include "../common/room_node.h"

home::RoomNode node(2, SH_BEDROOM_FAN_PIN, -1, SH_BEDROOM_PIR_PIN, -1, SH_BEDROOM_RGB_PIN);

void setup() { node.begin(); }
void loop() { node.tick(); delay(1); }
