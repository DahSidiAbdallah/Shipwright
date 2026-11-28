// Dah maps: doorway markers shared by the pause map and the corner minimap. Reads game state only.
#pragma once

#define DAH_MAX_DOORS 64

typedef struct {
    s32 frontRoom;
    s32 backRoom;
    Vec3s pos;
    s16 rotY;
    u16 params;
    s16 id;
} DahDoor;

typedef enum { DAH_DOOR_OPEN, DAH_DOOR_LOCKED, DAH_DOOR_BOSS, DAH_DOOR_BARRED } DahDoorState;

s32 DahMaps_CollectDoors(PlayState* play, s32 mapIndex, DahDoor* out);
DahDoorState DahMaps_DoorState(PlayState* play, s32 mapIndex, const DahDoor* door);
s32 DahMaps_FloorOfHeight(s32 mapIndex, f32 y);
void DahMaps_DoorColor(DahDoorState state, u8* r, u8* g, u8* b);
