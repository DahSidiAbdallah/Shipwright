// ---- Dah custom maps: illustrated pause maps, live Link arrow, region marker, collectible counters ----
#include "dah_map_art.h"
#include "soh/ResourceManagerHelpers.h"
#include "overlays/actors/ovl_Door_Shutter/z_door_shutter.h"

extern u8 gAreaGsFlags[];
extern const char* digitTextures[];
void DahMaps_GetHeartPieces(s32 gsIndex, s32* got, s32* total);

static s32 DahMaps_PopCount(u32 v) {
    s32 c = 0;
    while (v) {
        c += v & 1;
        v >>= 1;
    }
    return c;
}

static void DahMaps_SetVtx(Vtx* v, f32 x, f32 y, s16 s, s16 t) {
    v->v.ob[0] = (s16)x;
    v->v.ob[1] = (s16)y;
    v->v.ob[2] = 0;
    v->v.flag = 0;
    v->v.tc[0] = s;
    v->v.tc[1] = t;
    v->v.cn[0] = v->v.cn[1] = v->v.cn[2] = v->v.cn[3] = 255;
}

// Emits a textured quad into *gfx (page coordinates, y up; top > bottom). Texture must already be loaded.
static void DahMaps_TexQuad(GraphicsContext* gfxCtx, Gfx** gfx, f32 left, f32 top, f32 right, f32 bottom, s16 texW,
                            s16 texH) {
    Vtx* v = Graph_Alloc(gfxCtx, 4 * sizeof(Vtx));
    DahMaps_SetVtx(&v[0], left, top, 0, 0);
    DahMaps_SetVtx(&v[1], right, top, texW << 5, 0);
    DahMaps_SetVtx(&v[2], left, bottom, 0, texH << 5);
    DahMaps_SetVtx(&v[3], right, bottom, texW << 5, texH << 5);
    gSPVertex((*gfx)++, v, 4, 0);
    gSP1Quadrangle((*gfx)++, 0, 2, 3, 1, 0);
}

// Arrow (dark outline + yellow fill) centred on (x, y) pointing along (dx, dy).
static void DahMaps_DrawArrow(GraphicsContext* gfxCtx, Gfx** gfx, f32 x, f32 y, f32 dx, f32 dy, f32 size, u8 alpha) {
    f32 len = sqrtf(dx * dx + dy * dy);
    if (len < 0.0001f) {
        dx = 0.0f;
        dy = 1.0f;
    } else {
        dx /= len;
        dy /= len;
    }
    f32 px = -dy, py = dx;
    Vtx* v = Graph_Alloc(gfxCtx, 6 * sizeof(Vtx));
    for (s32 k = 0; k < 2; k++) {
        f32 s = (k == 0) ? size * 1.45f : size;
        DahMaps_SetVtx(&v[k * 3 + 0], x + dx * s, y + dy * s, 0, 0);
        DahMaps_SetVtx(&v[k * 3 + 1], x - dx * s * 0.7f + px * s * 0.75f, y - dy * s * 0.7f + py * s * 0.75f, 0, 0);
        DahMaps_SetVtx(&v[k * 3 + 2], x - dx * s * 0.7f - px * s * 0.75f, y - dy * s * 0.7f - py * s * 0.75f, 0, 0);
    }
    gDPPipeSync((*gfx)++);
    gDPSetCombineMode((*gfx)++, G_CC_PRIMITIVE, G_CC_PRIMITIVE);
    gSPVertex((*gfx)++, v, 6, 0);
    gDPSetPrimColor((*gfx)++, 0, 0, 20, 12, 0, alpha);
    gSP1Triangle((*gfx)++, 0, 1, 2, 0);
    gDPPipeSync((*gfx)++);
    gDPSetPrimColor((*gfx)++, 0, 0, 255, 225, 40, alpha);
    gSP1Triangle((*gfx)++, 3, 4, 5, 0);
    gDPPipeSync((*gfx)++);
}

// "got/total" in the HUD digit font, (x, top) = top-left.
static void DahMaps_DrawCounter(GraphicsContext* gfxCtx, Gfx** gfx, f32 x, f32 top, s32 got, s32 total, u8 alpha) {
    const f32 dw = 6.0f, dh = 11.0f;
    s32 d[5];
    s32 n = 0;
    if (got >= 10) d[n++] = (got / 10) % 10;
    d[n++] = got % 10;
    d[n++] = -1; // slash
    if (total >= 10) d[n++] = (total / 10) % 10;
    d[n++] = total % 10;

    for (s32 pass = 0; pass < 2; pass++) {
        f32 cx = x + (pass == 0 ? 1.0f : 0.0f);
        f32 cy = top - (pass == 0 ? 1.0f : 0.0f);
        u8 r = 255, g = 255, b = 255;
        if (pass == 0) {
            r = g = b = 0;
        } else if (got >= total) {
            r = 255;
            g = 215;
            b = 60;
        }
        for (s32 i = 0; i < n; i++) {
            gDPPipeSync((*gfx)++);
            gDPSetPrimColor((*gfx)++, 0, 0, r, g, b, alpha);
            if (d[i] < 0) {
                gDPSetCombineMode((*gfx)++, G_CC_PRIMITIVE, G_CC_PRIMITIVE);
                Vtx* v = Graph_Alloc(gfxCtx, 4 * sizeof(Vtx));
                DahMaps_SetVtx(&v[0], cx + 3.0f, cy - 1.0f, 0, 0);
                DahMaps_SetVtx(&v[1], cx + 5.0f, cy - 1.0f, 0, 0);
                DahMaps_SetVtx(&v[2], cx + 0.0f, cy - dh + 1.0f, 0, 0);
                DahMaps_SetVtx(&v[3], cx + 2.0f, cy - dh + 1.0f, 0, 0);
                gSPVertex((*gfx)++, v, 4, 0);
                gSP1Quadrangle((*gfx)++, 0, 2, 3, 1, 0);
            } else {
                gDPSetCombineMode((*gfx)++, G_CC_MODULATEIA_PRIM, G_CC_MODULATEIA_PRIM);
                gDPLoadTextureBlock((*gfx)++, digitTextures[d[i]], G_IM_FMT_I, G_IM_SIZ_8b, 8, 16, 0,
                                    G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMASK, G_TX_NOMASK,
                                    G_TX_NOLOD, G_TX_NOLOD);
                DahMaps_TexQuad(gfxCtx, gfx, cx, cy, cx + dw, cy - dh, 8, 16);
            }
            cx += dw;
        }
    }
}

static void DahMaps_DrawIconCounter(GraphicsContext* gfxCtx, Gfx** gfx, const char* icon, f32 x, f32 top, s32 got,
                                    s32 total, u8 alpha) {
    gDPPipeSync((*gfx)++);
    gDPSetCombineMode((*gfx)++, G_CC_MODULATEIA_PRIM, G_CC_MODULATEIA_PRIM);
    if (got >= total) {
        gDPSetPrimColor((*gfx)++, 0, 0, 255, 255, 255, alpha);
    } else {
        gDPSetPrimColor((*gfx)++, 0, 0, 160, 160, 160, alpha);
    }
    gDPLoadTextureBlock((*gfx)++, icon, G_IM_FMT_RGBA, G_IM_SIZ_32b, 24, 24, 0, G_TX_NOMIRROR | G_TX_CLAMP,
                        G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMASK, G_TX_NOMASK, G_TX_NOLOD, G_TX_NOLOD);
    DahMaps_TexQuad(gfxCtx, gfx, x, top, x + 14.0f, top - 14.0f, 24, 24);
    DahMaps_DrawCounter(gfxCtx, gfx, x + 15.0f, top - 1.5f, got, total, alpha);
}

// Gold Skulltula + Piece of Heart counters for an area (index into gAreaGsFlags).
// Skulltulas at (x, top); heart pieces at (hx, htop) when the area has any.
void DahMaps_DrawAreaCounters(GraphicsContext* gfxCtx, Gfx** gfx, s32 gsIndex, f32 x, f32 top, f32 hx, f32 htop,
                              u8 alpha) {
    if (gsIndex < 0 || gsIndex > 21) {
        return;
    }
    if (CVarGetInteger(CVAR_ENHANCEMENT("DahSkullCounter"), 1)) {
        s32 total = DahMaps_PopCount(gAreaGsFlags[gsIndex]);
        s32 got = DahMaps_PopCount(GET_GS_FLAGS(gsIndex) & gAreaGsFlags[gsIndex]);
        DahMaps_DrawIconCounter(gfxCtx, gfx, gQuestIconGoldSkulltulaTex, x, top, got, total, alpha);
    }
    if (CVarGetInteger(CVAR_ENHANCEMENT("DahHeartCounter"), 1)) {
        s32 got = 0, total = 0;
        DahMaps_GetHeartPieces(gsIndex, &got, &total);
        if (total > 0) {
            DahMaps_DrawIconCounter(gfxCtx, gfx, gQuestIconHeartPieceTex, hx, htop, got, total, alpha);
        }
    }
}

static s32 DahMaps_ViewedFloor(void) {
    s32 mi = gSaveContext.mapIndex;
    for (s32 f = 0; f < 8; f++) {
        if (gMapData->floorID[mi][f] != 0 &&
            R_MAP_TEX_INDEX == R_MAP_TEX_INDEX_BASE + gMapData->floorTexIndexOffset[mi][f]) {
            return f;
        }
    }
    return -1;
}

static void DahMaps_MapRect(PauseContext* pauseCtx, f32* l, f32* t, f32* r, f32* b) {
    *l = pauseCtx->mapPageVtx[60].v.ob[0];
    *t = pauseCtx->mapPageVtx[60].v.ob[1];
    *r = pauseCtx->mapPageVtx[65].v.ob[0];
    *b = pauseCtx->mapPageVtx[62].v.ob[1];
}

// Solid rectangle centred on (x, y): half-size "along" in direction (ax, ay), "across" at right angles to it.
static void DahMaps_Bar(GraphicsContext* gfxCtx, Gfx** gfx, f32 x, f32 y, f32 ax, f32 ay, f32 along, f32 across, u8 r,
                        u8 g, u8 b, u8 alpha) {
    f32 px = -ay, py = ax;
    Vtx* v = Graph_Alloc(gfxCtx, 4 * sizeof(Vtx));
    for (s32 i = 0; i < 4; i++) {
        f32 sa = (i & 1) ? along : -along;
        f32 sc = (i & 2) ? across : -across;
        DahMaps_SetVtx(&v[i], roundf(x + ax * sa + px * sc), roundf(y + ay * sa + py * sc), 0, 0);
    }
    gDPPipeSync((*gfx)++);
    gDPSetPrimColor((*gfx)++, 0, 0, r, g, b, alpha);
    gSPVertex((*gfx)++, v, 4, 0);
    gSP2Triangles((*gfx)++, 0, 1, 3, 0, 0, 3, 2, 0);
}

static bool DahMaps_SwitchSet(PlayState* play, s32 mi, s32 flag) {
    if (play->sceneNum == mi) {
        return Flags_GetSwitch(play, flag) != 0;
    }
    return flag < 32 && (gSaveContext.sceneFlags[mi].swch & (1u << flag)) != 0;
}

static bool DahMaps_RoomCleared(PlayState* play, s32 mi, s32 room) {
    if (room < 0 || room >= 32) {
        return true;
    }
    u32 clear = (play->sceneNum == mi) ? play->actorCtx.flags.clear : gSaveContext.sceneFlags[mi].clear;
    return (clear & (1u << room)) != 0;
}

typedef enum { DAH_DOOR_OPEN, DAH_DOOR_LOCKED, DAH_DOOR_BOSS, DAH_DOOR_BARRED } DahDoorState;

static DahDoorState DahMaps_DoorState(PlayState* play, const DahDoor* door) {
    s32 mi = door->mapIndex;
    if (door->kind == 2) {
        return DAH_DOOR_BOSS;
    }
    if (door->kind == 1) {
        return DahMaps_SwitchSet(play, mi, door->flag) ? DAH_DOOR_OPEN : DAH_DOOR_LOCKED;
    }
    bool barred = false;
    if (door->shutter == SHUTTER_FRONT_CLEAR) {
        barred = !DahMaps_RoomCleared(play, mi, door->backRoom);
    } else if (door->shutter == SHUTTER_FRONT_SWITCH) {
        barred = !DahMaps_SwitchSet(play, mi, door->flag);
    } else if (door->shutter == SHUTTER_FRONT_SWITCH_BACK_CLEAR) {
        barred = !DahMaps_SwitchSet(play, mi, door->flag) || !DahMaps_RoomCleared(play, mi, door->frontRoom);
    }
    return barred ? DAH_DOOR_BARRED : DAH_DOOR_OPEN;
}

static bool DahMaps_RoomSeen(u32 visited, s32 room) {
    return room >= 0 && room < 32 && (visited & (1u << room)) != 0;
}

// Door markers for the floor being viewed: tan = open, gold with keyhole = small key,
// grey with stripes = barred for now, red = boss door.
static void DahMaps_DrawPauseDoors(PlayState* play, GraphicsContext* gfxCtx, s32 floor) {
    PauseContext* pauseCtx = &play->pauseCtx;
    s32 mi = gSaveContext.mapIndex;
    bool hasMap = CHECK_DUNGEON_ITEM(DUNGEON_MAP, mi);
    u32 visited = gSaveContext.sceneFlags[mi].rooms;
    // door data comes from the normal dungeons, so skip Master Quest layouts
    if (!CVarGetInteger(CVAR_ENHANCEMENT("DahMapDoors"), 1) || ResourceMgr_IsSceneMasterQuest(mi)) {
        return;
    }
    f32 l, t, r, b;
    DahMaps_MapRect(pauseCtx, &l, &t, &r, &b);
    u8 a = pauseCtx->alpha;

    OPEN_DISPS(gfxCtx);
    gDPPipeSync(POLY_OPA_DISP++);
    gDPSetCombineMode(POLY_OPA_DISP++, G_CC_PRIMITIVE, G_CC_PRIMITIVE);
    for (s32 i = 0; i < DAH_DOOR_COUNT; i++) {
        const DahDoor* door = &sDahDoors[i];
        if (door->mapIndex != mi || door->floor != floor) {
            continue;
        }
        if (!hasMap && !DahMaps_RoomSeen(visited, door->frontRoom) && !DahMaps_RoomSeen(visited, door->backRoom)) {
            continue;
        }
        f32 x = l + (r - l) * door->u / 96.0f;
        f32 y = t + (b - t) * door->v / 85.0f;
        // the marker lies across the doorway, at right angles to the walking direction
        f32 nx = door->nx * (r - l) / 96.0f;
        f32 ny = door->ny * (b - t) / 85.0f;
        f32 len = sqrtf(nx * nx + ny * ny);
        if (len < 0.0001f) {
            continue;
        }
        f32 ax = -ny / len, ay = nx / len;
        DahDoorState state = DahMaps_DoorState(play, door);
        f32 along = (state == DAH_DOOR_OPEN) ? 2.0f : 3.0f;
        f32 across = (state == DAH_DOOR_OPEN) ? 1.0f : 1.5f;
        DahMaps_Bar(gfxCtx, &POLY_OPA_DISP, x, y, ax, ay, along + 0.8f, across + 0.8f, 20, 12, 4, a);
        switch (state) {
            case DAH_DOOR_LOCKED:
                DahMaps_Bar(gfxCtx, &POLY_OPA_DISP, x, y, ax, ay, along, across, 255, 205, 30, a);
                DahMaps_Bar(gfxCtx, &POLY_OPA_DISP, x, y, ax, ay, 1.0f, 1.0f, 20, 12, 4, a);
                break;
            case DAH_DOOR_BOSS:
                DahMaps_Bar(gfxCtx, &POLY_OPA_DISP, x, y, ax, ay, along, across, 230, 35, 35, a);
                DahMaps_Bar(gfxCtx, &POLY_OPA_DISP, x, y, ax, ay, 1.0f, 1.0f, 255, 235, 120, a);
                break;
            case DAH_DOOR_BARRED:
                DahMaps_Bar(gfxCtx, &POLY_OPA_DISP, x, y, ax, ay, along, across, 190, 195, 205, a);
                for (s32 k = -1; k <= 1; k++) {
                    DahMaps_Bar(gfxCtx, &POLY_OPA_DISP, x + ax * 1.8f * k, y + ay * 1.8f * k, ax, ay, 0.4f, across,
                                40, 40, 50, a);
                }
                break;
            default:
                DahMaps_Bar(gfxCtx, &POLY_OPA_DISP, x, y, ax, ay, along, across, 240, 205, 135, a);
                break;
        }
    }
    gDPPipeSync(POLY_OPA_DISP++);
    CLOSE_DISPS(gfxCtx);
}

// Illustrated rooms of the floor being viewed. Returns true if it replaced the original map.
static bool DahMaps_DrawPauseFloor(PlayState* play, GraphicsContext* gfxCtx) {
    PauseContext* pauseCtx = &play->pauseCtx;
    s32 mi = gSaveContext.mapIndex;
    s32 floor = DahMaps_ViewedFloor();
    if (floor < 0 || mi < 0 || mi >= 10) {
        return false;
    }
    bool hasMap = CHECK_DUNGEON_ITEM(DUNGEON_MAP, mi);
    u32 visited = gSaveContext.sceneFlags[mi].rooms;
    bool inThisDungeon = (play->sceneNum == mi);
    s32 curRoom = play->roomCtx.curRoom.num;
    bool any = false;
    f32 l, t, r, b;
    DahMaps_MapRect(pauseCtx, &l, &t, &r, &b);
    static s16 pulse = 0;
    pulse = (pulse + 1) % 60;
    u8 pulseVal = 215 + (u8)(40 * (pulse < 30 ? pulse : 60 - pulse) / 30);

    OPEN_DISPS(gfxCtx);
    // unvisited rooms first (dark, like the original map), visited rooms on top
    for (s32 pass = 0; pass < 2; pass++) {
        for (s32 i = 0; i < DAH_PAUSE_LAYER_COUNT; i++) {
            const DahPauseLayer* layer = &sDahPauseLayers[i];
            if (layer->mapIndex != mi || layer->floor != floor) {
                continue;
            }
            any = true;
            bool current = inThisDungeon && layer->room == curRoom;
            bool seen = current || DahMaps_RoomSeen(visited, layer->room);
            if (seen != (pass == 1) || (!seen && !hasMap)) {
                continue;
            }
            u8 bright = current ? pulseVal : 255;
            const char* tex = seen ? layer->tex : layer->texUnseen;
            gDPPipeSync(POLY_OPA_DISP++);
            gDPSetTextureLUT(POLY_OPA_DISP++, G_TT_NONE);
            gDPSetTextureFilter(POLY_OPA_DISP++, G_TF_BILERP);
            gDPSetCombineMode(POLY_OPA_DISP++, G_CC_MODULATEIA_PRIM, G_CC_MODULATEIA_PRIM);
            gDPSetPrimColor(POLY_OPA_DISP++, 0, 0, bright, bright, bright, pauseCtx->alpha);
            gDPLoadTextureBlock_4b(POLY_OPA_DISP++, tex, G_IM_FMT_I, 96, 85, 0, G_TX_NOMIRROR | G_TX_CLAMP,
                                   G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMASK, G_TX_NOMASK, G_TX_NOLOD, G_TX_NOLOD);
            DahMaps_TexQuad(gfxCtx, &POLY_OPA_DISP, l, t, r, b, 96, 85);
        }
    }
    CLOSE_DISPS(gfxCtx);
    if (any) {
        DahMaps_DrawPauseDoors(play, gfxCtx, floor);
    }
    return any;
}

static void DahMaps_DrawPauseArrow(PlayState* play, GraphicsContext* gfxCtx) {
    PauseContext* pauseCtx = &play->pauseCtx;
    s32 mi = gSaveContext.mapIndex;
    if (!CVarGetInteger(CVAR_ENHANCEMENT("DahMapArrow"), 1) || mi < 0 || mi >= 10 || play->sceneNum != mi) {
        return;
    }
    if (DahMaps_ViewedFloor() != VREG(30)) {
        return; // only on the floor Link is standing on
    }
    Player* player = GET_PLAYER(play);
    const f32* xf = sDahPauseXf[mi];
    f32 u = xf[0] * player->actor.world.pos.x + xf[1];
    f32 v = xf[2] * player->actor.world.pos.z + xf[3];
    f32 l, t, r, b;
    DahMaps_MapRect(pauseCtx, &l, &t, &r, &b);
    f32 x = l + (r - l) * u / 96.0f;
    f32 y = t + (b - t) * v / 85.0f;
    f32 sx = Math_SinS(player->actor.shape.rot.y), sz = Math_CosS(player->actor.shape.rot.y);
    f32 dx = xf[0] * sx * (r - l) / 96.0f;
    f32 dy = xf[2] * sz * (b - t) / 85.0f;
    OPEN_DISPS(gfxCtx);
    DahMaps_DrawArrow(gfxCtx, &POLY_OPA_DISP, x, y, dx, dy, 3.5f, pauseCtx->alpha);
    CLOSE_DISPS(gfxCtx);
}

// Link's face over the region he is currently in, on the overworld pause map.
static void DahMaps_DrawWorldRegionMarker(PlayState* play, GraphicsContext* gfxCtx, f32 boxX, f32 boxTop, f32 boxW,
                                          f32 boxH) {
    PauseContext* pauseCtx = &play->pauseCtx;
    if (!CVarGetInteger(CVAR_ENHANCEMENT("DahMapArrow"), 1)) {
        return;
    }
    static s16 bob = 0;
    bob = (bob + 1) % 40;
    f32 lift = (bob < 20 ? bob : 40 - bob) * 0.1f;
    f32 cx = boxX + boxW * 0.5f;
    f32 cy = boxTop - boxH * 0.5f + 6.0f + lift;
    OPEN_DISPS(gfxCtx);
    gDPPipeSync(POLY_OPA_DISP++);
    gDPSetTextureLUT(POLY_OPA_DISP++, G_TT_NONE);
    gDPSetCombineMode(POLY_OPA_DISP++, G_CC_MODULATEIA_PRIM, G_CC_MODULATEIA_PRIM);
    gDPSetPrimColor(POLY_OPA_DISP++, 0, 0, 255, 255, 255, pauseCtx->alpha);
    gDPLoadTextureBlock(POLY_OPA_DISP++, gDungeonMapLinkHeadTex, G_IM_FMT_RGBA, G_IM_SIZ_16b, 16, 16, 0,
                        G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMASK, G_TX_NOMASK, G_TX_NOLOD,
                        G_TX_NOLOD);
    DahMaps_TexQuad(gfxCtx, &POLY_OPA_DISP, cx - 8.0f, cy + 8.0f, cx + 8.0f, cy - 8.0f, 16, 16);
    gDPPipeSync(POLY_OPA_DISP++);
    CLOSE_DISPS(gfxCtx);
}
