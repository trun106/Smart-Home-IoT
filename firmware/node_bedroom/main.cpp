#include "../common/room_node.h"

home::RoomNode node(2, home::bedroomHardware);

void setup() { node.begin(); }
void loop() { node.tick(); delay(1); }
