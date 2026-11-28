// ---- Dah custom maps: illustrated pause maps, live Link arrow, Gold Skulltula counter ----
#include "dah_map_art.h"
#include "soh/ResourceManagerHelpers.h"

extern u8 gAreaGsFlags[];
extern const char* digitTextures[];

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

// Textured quad in the current page's coordinate space (y grows upwards). top > bottom.
static void DahMaps_TexQuad(GraphicsContext* gfxCtx, f32 left, f32 top, f32 right, f32 bottom, s16 texW, s16 texH) {
    Vtx* v = Graph_Alloc(gfxCtx, 4 * sizeof(Vtx));
    OPEN_DISPS(gfxCtx);
    DahMaps_SetVtx(&v[0], left, top, 0, 0);
    DahMaps_SetVtx(&v[1], right, top, texW << 5, 0);
    DahMaps_SetVtx(&v[2], left, bottom, 0, texH << 5);
    DahMaps_SetVtx(&v[3], right, bottom, texW << 5, texH << 5);
    gSPVertex(POLY_OPA_DISP++, v, 4, 0);
    gSP1Quadrangle(POLY_OPA_DISP++, 0, 2, 3, 1, 0);
    CLOSE_DISPS(gfxCtx);
}

// Draws an arrow (dark outline + yellow fill) centred on (x, y) pointing along (dx, dy).
static void DahMaps_DrawArrow(GraphicsContext* gfxCtx, f32 x, f32 y, f32 dx, f32 dy, f32 size, u8 alpha) {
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
    OPEN_DISPS(gfxCtx);
    gDPPipeSync(POLY_OPA_DISP++);
    gDPSetCombineMode(POLY_OPA_DISP++, G_CC_PRIMITIVE, G_CC_PRIMITIVE);
    gSPVertex(POLY_OPA_DISP++, v, 6, 0);
    gDPSetPrimColor(POLY_OPA_DISP++, 0, 0, 20, 12, 0, alpha);
    gSP1Triangle(POLY_OPA_DISP++, 0, 1, 2, 0);
    gDPPipeSync(POLY_OPA_DISP++);
    gDPSetPrimColor(POLY_OPA_DISP++, 0, 0, 255, 225, 40, alpha);
    gSP1Triangle(POLY_OPA_DISP++, 3, 4, 5, 0);
    gDPPipeSync(POLY_OPA_DISP++);
    CLOSE_DISPS(gfxCtx);
}

// Draws "got/total" with the HUD digit font. (x, top) = top-left. Returns the end x.
static f32 DahMaps_DrawCounter(GraphicsContext* gfxCtx, f32 x, f32 top, s32 got, s32 total, u8 alpha) {
    const f32 dw = 6.0f, dh = 11.0f;
    char buf[8];
    s32 n = 0;
    if (got >= 10) buf[n++] = '0' + (got / 10) % 10;
    buf[n++] = '0' + got % 10;
    buf[n++] = '/';
    if (total >= 10) buf[n++] = '0' + (total / 10) % 10;
    buf[n++] = '0' + total % 10;

    OPEN_DISPS(gfxCtx);
    for (s32 pass = 0; pass < 2; pass++) {
        f32 cx = x + (pass == 0 ? 1.0f : 0.0f);
        f32 cy = top - (pass == 0 ? 1.0f : 0.0f);
        gDPPipeSync(POLY_OPA_DISP++);
        if (pass == 0) {
            gDPSetPrimColor(POLY_OPA_DISP++, 0, 0, 0, 0, 0, alpha);
        } else if (got >= total) {
            gDPSetPrimColor(POLY_OPA_DISP++, 0, 0, 255, 215, 60, alpha);
        } else {
            gDPSetPrimColor(POLY_OPA_DISP++, 0, 0, 255, 255, 255, alpha);
        }
        for (s32 i = 0; i < n; i++) {
            if (buf[i] == '/') {
                gDPSetCombineMode(POLY_OPA_DISP++, G_CC_PRIMITIVE, G_CC_PRIMITIVE);
                Vtx* v = Graph_Alloc(gfxCtx, 4 * sizeof(Vtx));
                DahMaps_SetVtx(&v[0], cx + 3.0f, cy - 1.0f, 0, 0);
                DahMaps_SetVtx(&v[1], cx + 5.0f, cy - 1.0f, 0, 0);
                DahMaps_SetVtx(&v[2], cx + 0.0f, cy - dh + 1.0f, 0, 0);
                DahMaps_SetVtx(&v[3], cx + 2.0f, cy - dh + 1.0f, 0, 0);
                gSPVertex(POLY_OPA_DISP++, v, 4, 0);
                gSP1Quadrangle(POLY_OPA_DISP++, 0, 2, 3, 1, 0);
                cx += 6.0f;
                continue;
            }
            gDPSetCombineMode(POLY_OPA_DISP++, G_CC_MODULATEIA_PRIM, G_CC_MODULATEIA_PRIM);
            gDPLoadTextureBlock(POLY_OPA_DISP++, digitTextures[buf[i] - '0'], G_IM_FMT_I, G_IM_SIZ_8b, 8, 16, 0,
                                G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMASK, G_TX_NOMASK,
                                G_TX_NOLOD, G_TX_NOLOD);
            CLOSE_DISPS(gfxCtx);
            DahMaps_TexQuad(gfxCtx, cx, cy, cx + dw, cy - dh, 8, 16);
            OPEN_DISPS(gfxCtx);
            cx += dw;
        }
        if (pass == 1) x = cx;
    }
    CLOSE_DISPS(gfxCtx);
    return x;
}

// Skulltula icon + counter for a Gold Skulltula area index. Icon is dimmed until the area is complete.
void DahMaps_DrawSkullCounter(GraphicsContext* gfxCtx, s32 gsIndex, f32 x, f32 top, u8 alpha) {
    if (!CVarGetInteger(CVAR_ENHANCEMENT("DahSkullCounter"), 1) || gsIndex < 0 || gsIndex > 21) {
        return;
    }
    s32 total = DahMaps_PopCount(gAreaGsFlags[gsIndex]);
    s32 got = DahMaps_PopCount(GET_GS_FLAGS(gsIndex) & gAreaGsFlags[gsIndex]);
    OPEN_DISPS(gfxCtx);
    gDPPipeSync(POLY_OPA_DISP++);
    gDPSetCombineMode(POLY_OPA_DISP++, G_CC_MODULATEIA_PRIM, G_CC_MODULATEIA_PRIM);
    if (got >= total) {
        gDPSetPrimColor(POLY_OPA_DISP++, 0, 0, 255, 255, 255, alpha);
    } else {
        gDPSetPrimColor(POLY_OPA_DISP++, 0, 0, 150, 150, 150, alpha);
    }
    gDPLoadTextureBlock(POLY_OPA_DISP++, gQuestIconGoldSkulltulaTex, G_IM_FMT_RGBA, G_IM_SIZ_32b, 24, 24, 0,
                        G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMASK, G_TX_NOMASK, G_TX_NOLOD,
                        G_TX_NOLOD);
    CLOSE_DISPS(gfxCtx);
    DahMaps_TexQuad(gfxCtx, x, top, x + 14.0f, top - 14.0f, 24, 24);
    DahMaps_DrawCounter(gfxCtx, x + 15.0f, top - 1.5f, got, total, alpha);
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

// Corners of the dungeon map area on the pause page (from the original two map halves).
static void DahMaps_MapRect(PauseContext* pauseCtx, f32* l, f32* t, f32* r, f32* b) {
    *l = pauseCtx->mapPageVtx[60].v.ob[0];
    *t = pauseCtx->mapPageVtx[60].v.ob[1];
    *r = pauseCtx->mapPageVtx[65].v.ob[0];
    *b = pauseCtx->mapPageVtx[62].v.ob[1];
}

// Draws the illustrated rooms of the floor being viewed. Returns true if anything replaced the original map.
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

    for (s32 i = 0; i < DAH_PAUSE_LAYER_COUNT; i++) {
        const DahPauseLayer* layer = &sDahPauseLayers[i];
        if (layer->mapIndex != mi || layer->floor != floor) {
            continue;
        }
        any = true;
        bool seen = (visited & (1u << layer->room)) != 0;
        if (!seen && !hasMap) {
            continue;
        }
        u8 bright = seen ? 255 : 120;
        if (inThisDungeon && layer->room == curRoom) {
            bright = pulseVal;
        }
        OPEN_DISPS(gfxCtx);
        gDPPipeSync(POLY_OPA_DISP++);
        gDPSetTextureLUT(POLY_OPA_DISP++, G_TT_NONE);
        gDPSetTextureFilter(POLY_OPA_DISP++, G_TF_BILERP);
        gDPSetCombineMode(POLY_OPA_DISP++, G_CC_MODULATEIA_PRIM, G_CC_MODULATEIA_PRIM);
        gDPSetPrimColor(POLY_OPA_DISP++, 0, 0, bright, bright, bright, pauseCtx->alpha);
        gDPLoadTextureBlock_4b(POLY_OPA_DISP++, layer->tex, G_IM_FMT_I, 96, 85, 0, G_TX_NOMIRROR | G_TX_CLAMP,
                               G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMASK, G_TX_NOMASK, G_TX_NOLOD, G_TX_NOLOD);
        CLOSE_DISPS(gfxCtx);
        DahMaps_TexQuad(gfxCtx, l, t, r, b, 96, 85);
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
    DahMaps_DrawArrow(gfxCtx, x, y, dx, dy, 3.5f, pauseCtx->alpha);
}

static void DahMaps_DrawWorldArrow(PlayState* play, GraphicsContext* gfxCtx, f32 boxX, f32 boxTop, f32 boxW,
                                   f32 boxH) {
    PauseContext* pauseCtx = &play->pauseCtx;
    if (!CVarGetInteger(CVAR_ENHANCEMENT("DahMapArrow"), 1)) {
        return;
    }
    if (play->sceneNum < SCENE_HYRULE_FIELD || play->sceneNum > SCENE_OUTSIDE_GANONS_CASTLE) {
        return;
    }
    s32 idx = play->sceneNum - SCENE_HYRULE_FIELD;
    const f32* bd = sDahOwBounds[idx];
    Player* player = GET_PLAYER(play);
    f32 u = (player->actor.world.pos.x - bd[0]) / (bd[2] - bd[0]);
    f32 v = (player->actor.world.pos.z - bd[1]) / (bd[3] - bd[1]);
    u = CLAMP(u, 0.0f, 1.0f);
    v = CLAMP(v, 0.0f, 1.0f);
    f32 x = boxX + boxW * u;
    f32 y = boxTop - boxH * v;
    f32 dx = Math_SinS(player->actor.shape.rot.y);
    f32 dy = -Math_CosS(player->actor.shape.rot.y);
    DahMaps_DrawArrow(gfxCtx, x, y, dx, dy, 3.0f, pauseCtx->alpha);
}
