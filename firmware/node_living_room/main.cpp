#include "../common/room_node.h"

home::RoomNode node(1, home::livingHardware);

void setup() { node.begin(); }
void loop() { node.tick(); delay(1); }
