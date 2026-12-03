// ---- Dah custom maps: illustrated pause maps, live Link arrow, region marker, collectible counters ----
#include "dah_map_art.h"
#include "soh/ResourceManagerHelpers.h"
#include "dah_doors.h"

extern u8 gAreaGsFlags[];
extern const char* digitTextures[];
void DahMaps_GetHeartPieces(s32 gsIndex, s32* got, s32* total);
u32 DahMaps_GetOtherAgeSkulls(s32 gsIndex);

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

// The same arrow picture the corner minimap uses, turned to face (dx, dy). Falls back to the plain triangle.
static void DahMaps_DrawArrowIcon(GraphicsContext* gfxCtx, Gfx** gfx, f32 x, f32 y, f32 dx, f32 dy, f32 half, u8 alpha) {
    static const char tex[] = "__OTR__dah/icons/player_arrow";
    if (!ResourceMgr_FileExists(tex)) {
        DahMaps_DrawArrow(gfxCtx, gfx, x, y, dx, dy, 3.5f, alpha);
        return;
    }
    f32 len = sqrtf(dx * dx + dy * dy);
    if (len < 0.0001f) {
        dx = 0.0f;
        dy = 1.0f;
    } else {
        dx /= len;
        dy /= len;
    }
    f32 rx = dy, ry = -dx; // right-hand side of the facing direction
    Vtx* v = Graph_Alloc(gfxCtx, 4 * sizeof(Vtx));
    f32 cx[4] = { -1, 1, -1, 1 }, cy[4] = { 1, 1, -1, -1 };
    for (s32 i = 0; i < 4; i++) {
        DahMaps_SetVtx(&v[i], x + (cx[i] * rx + cy[i] * dx) * half, y + (cx[i] * ry + cy[i] * dy) * half,
                       (cx[i] > 0) ? (16 << 5) : 0, (cy[i] > 0) ? 0 : (16 << 5));
    }
    gDPPipeSync((*gfx)++);
    gDPSetTextureLUT((*gfx)++, G_TT_NONE);
    gDPSetTextureFilter((*gfx)++, G_TF_BILERP);
    gDPSetCombineMode((*gfx)++, G_CC_MODULATEIA_PRIM, G_CC_MODULATEIA_PRIM);
    gDPSetPrimColor((*gfx)++, 0, 0, 255, 255, 255, alpha);
    gDPLoadTextureBlock((*gfx)++, tex, G_IM_FMT_RGBA, G_IM_SIZ_32b, 16, 16, 0, G_TX_NOMIRROR | G_TX_CLAMP,
                        G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMASK, G_TX_NOMASK, G_TX_NOLOD, G_TX_NOLOD);
    gSPVertex((*gfx)++, v, 4, 0);
    gSP1Quadrangle((*gfx)++, 0, 2, 3, 1, 0);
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
    if (CVarGetInteger(CVAR_ENHANCEMENT("DahSkullCounter"), 0)) {
        u32 mine = gAreaGsFlags[gsIndex] & ~DahMaps_GetOtherAgeSkulls(gsIndex);
        s32 total = DahMaps_PopCount(mine);
        s32 got = DahMaps_PopCount(GET_GS_FLAGS(gsIndex) & mine);
        if (total > 0) {
            DahMaps_DrawIconCounter(gfxCtx, gfx, gQuestIconGoldSkulltulaTex, x, top, got, total, alpha);
        }
    }
    if (CVarGetInteger(CVAR_ENHANCEMENT("DahHeartCounter"), 0)) {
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

// ---- Zoom (display only): A cycles 1x / 2x / 3x on the dungeon floor page, the right stick moves the view. ----
static f32 sDahZoom = 1.0f, sDahCenU = 48.0f, sDahCenV = 42.5f;
static s32 sDahZoomFloor = -1;

static void DahMaps_View(f32* u0, f32* v0, f32* w, f32* h) {
    *w = 96.0f / sDahZoom;
    *h = 85.0f / sDahZoom;
    *u0 = CLAMP(sDahCenU - *w * 0.5f, 0.0f, 96.0f - *w);
    *v0 = CLAMP(sDahCenV - *h * 0.5f, 0.0f, 85.0f - *h);
}

static void DahMaps_UpdateZoom(PlayState* play, s32 floor) {
    Input* input = &play->state.input[0];
    if (floor != sDahZoomFloor) {
        sDahZoomFloor = floor;
        sDahZoom = 1.0f;
        sDahCenU = 48.0f;
        sDahCenV = 42.5f;
    }
    if (!CVarGetInteger(CVAR_ENHANCEMENT("DahMapZoom"), 0)) {
        sDahZoom = 1.0f;
        sDahCenU = 48.0f;
        sDahCenV = 42.5f;
        return;
    }
    if (CHECK_BTN_ALL(input->press.button, BTN_A)) {
        sDahZoom = (sDahZoom >= 3.0f) ? 1.0f : sDahZoom + 1.0f;
        if (sDahZoom == 1.0f) {
            sDahCenU = 48.0f;
            sDahCenV = 42.5f;
        }
    }
    if (sDahZoom > 1.0f) {
        f32 sx = input->cur.right_stick_x, sy = input->cur.right_stick_y;
        if (fabsf(sx) > 15.0f || fabsf(sy) > 15.0f) {
            sDahCenU += sx * 0.012f / sDahZoom * 3.0f;
            sDahCenV -= sy * 0.012f / sDahZoom * 3.0f;
        }
        f32 u0, v0, w, h;
        DahMaps_View(&u0, &v0, &w, &h);
        sDahCenU = u0 + w * 0.5f;
        sDahCenV = v0 + h * 0.5f;
    }
}

// Solid rectangle centred on (x, y): half-size "along" in direction (ax, ay), "across" at right angles to it.
// Vertices are in eighths of a page unit (see the scale matrix in DahMaps_DrawPauseDoors) so thin bars stay thin.
static void DahMaps_Bar(GraphicsContext* gfxCtx, Gfx** gfx, f32 x, f32 y, f32 ax, f32 ay, f32 along, f32 across, u8 r,
                        u8 g, u8 b, u8 alpha) {
    f32 px = -ay, py = ax;
    Vtx* v = Graph_Alloc(gfxCtx, 4 * sizeof(Vtx));
    for (s32 i = 0; i < 4; i++) {
        f32 sa = (i & 1) ? along : -along;
        f32 sc = (i & 2) ? across : -across;
        DahMaps_SetVtx(&v[i], roundf((x + ax * sa + px * sc) * 8.0f), roundf((y + ay * sa + py * sc) * 8.0f), 0, 0);
    }
    gDPPipeSync((*gfx)++);
    gDPSetPrimColor((*gfx)++, 0, 0, r, g, b, alpha);
    gSPVertex((*gfx)++, v, 4, 0);
    gSP2Triangles((*gfx)++, 0, 1, 3, 0, 0, 3, 2, 0);
}

// The game's own rule for showing a floor-map area as visited (see Map_SetFloorPalettesData).
static bool DahMaps_AreaSeen(s32 mi, s32 floor, s32 palette) {
    for (s32 i = 0; i < gMapData->maxPaletteCount[mi]; i++) {
        s32 room = gMapData->paletteRoom[mi][floor][i];
        if (room != 0xFF && (gSaveContext.sceneFlags[mi].rooms & gBitFlags[room]) &&
            gMapData->roomPalette[mi][room] == palette) {
            return true;
        }
    }
    return false;
}

static bool DahMaps_RoomSeen(s32 mi, s32 room) {
    return room >= 0 && room < 32 && (gSaveContext.sceneFlags[mi].rooms & gBitFlags[room]) != 0;
}

// The drawing of a room on this floor (any room of the floor if it has none of its own).
static const DahPauseLayer* DahMaps_Layer(s32 mi, s32 floor, s32 room) {
    const DahPauseLayer* any = NULL;
    s32 palette = (room >= 0 && room < 32) ? gMapData->roomPalette[mi][room] : -1;
    for (s32 i = 0; i < DAH_PAUSE_LAYER_COUNT; i++) {
        const DahPauseLayer* layer = &sDahPauseLayers[i];
        if (layer->mapIndex != mi || layer->floor != floor) {
            continue;
        }
        if (layer->palette == palette) {
            return layer;
        }
        if (any == NULL) {
            any = layer;
        }
    }
    return any;
}

// Door markers for the floor being viewed.
static void DahMaps_DrawPauseDoors(PlayState* play, GraphicsContext* gfxCtx, s32 floor) {
    PauseContext* pauseCtx = &play->pauseCtx;
    s32 mi = gSaveContext.mapIndex;
    bool hasMap = CHECK_DUNGEON_ITEM(DUNGEON_MAP, mi);
    if (!CVarGetInteger(CVAR_ENHANCEMENT("DahMapDoors"), 0)) {
        return;
    }
    f32 l, t, r, b;
    DahMaps_MapRect(pauseCtx, &l, &t, &r, &b);
    f32 vu0, vv0, vw, vh;
    DahMaps_View(&vu0, &vv0, &vw, &vh);
    f32 unitX = (r - l) / vw, unitY = (b - t) / vh; // page units per map pixel (unitY is negative)
    u8 a = pauseCtx->alpha;
    DahDoor doors[DAH_MAX_DOORS];
    s32 count = DahMaps_CollectDoors(play, mi, doors);

    Matrix_Push();
    Matrix_Scale(0.125f, 0.125f, 0.125f, MTXMODE_NEW);
    Mtx* eighth = MATRIX_NEWMTX(gfxCtx);
    Matrix_Pop();

    OPEN_DISPS(gfxCtx);
    gDPPipeSync(POLY_OPA_DISP++);
    gSPMatrix(POLY_OPA_DISP++, eighth, G_MTX_PUSH | G_MTX_MUL | G_MTX_MODELVIEW);
    gDPSetCombineMode(POLY_OPA_DISP++, G_CC_PRIMITIVE, G_CC_PRIMITIVE);
    for (s32 i = 0; i < count; i++) {
        const DahDoor* door = &doors[i];
        if (DahMaps_FloorOfHeight(mi, door->pos.y) != floor) {
            continue;
        }
        if (!hasMap && !DahMaps_RoomSeen(mi, door->frontRoom) && !DahMaps_RoomSeen(mi, door->backRoom)) {
            continue;
        }
        const DahPauseLayer* layer = DahMaps_Layer(mi, floor, door->frontRoom);
        if (layer == NULL) {
            continue;
        }
        f32 estU = layer->xf[0] * door->pos.x + layer->xf[1];
        f32 estV = layer->xf[2] * door->pos.z + layer->xf[3];
        // where this doorway sits on the original floor drawing
        const DahDoorSpot* spot = NULL;
        f32 best = 64.0f;
        for (s32 k = 0; k < DAH_DOOR_SPOT_COUNT; k++) {
            const DahDoorSpot* s = &sDahDoorSpots[k];
            if (s->mapIndex != mi || s->floor != floor ||
                !((s->frontRoom == door->frontRoom && s->backRoom == door->backRoom) ||
                  (s->frontRoom == door->backRoom && s->backRoom == door->frontRoom))) {
                continue;
            }
            f32 d = SQ(s->u - estU) + SQ(s->v - estV);
            if (d < best) {
                best = d;
                spot = s;
            }
        }
        f32 u = estU, v = estV, width = 3.0f, tx, ty;
        if (spot != NULL) {
            u = spot->u;
            v = spot->v;
            tx = spot->tx;
            ty = spot->ty;
            width = spot->width;
        } else if (ResourceMgr_IsSceneMasterQuest(mi)) {
            // Master Quest doors that are not in the normal layout
            tx = -layer->xf[2] * Math_CosS(door->rotY);
            ty = layer->xf[0] * Math_SinS(door->rotY);
        } else {
            continue;
        }
        if (u < 0.0f || u > 96.0f || v < 0.0f || v > 85.0f) {
            continue;
        }
        f32 ax = tx * unitX, ay = ty * unitY;
        f32 len = sqrtf(ax * ax + ay * ay);
        if (len < 0.000001f) {
            continue;
        }
        ax /= len;
        ay /= len;
        if (u < vu0 + 0.5f || u > vu0 + vw - 0.5f || v < vv0 + 0.5f || v > vv0 + vh - 0.5f) {
            continue; // outside the zoomed view
        }
        f32 x = l + unitX * (u - vu0), y = t + unitY * (v - vv0);
        f32 along = width * 0.5f * unitX;
        DahDoorState state = DahMaps_DoorState(play, mi, door);
        u8 cr, cg, cb;
        DahMaps_DoorColor(state, &cr, &cg, &cb);
        DahMaps_Bar(gfxCtx, &POLY_OPA_DISP, x, y, ax, ay, along + 0.35f, 0.85f, 20, 12, 4, a);
        DahMaps_Bar(gfxCtx, &POLY_OPA_DISP, x, y, ax, ay, along, 0.5f, cr, cg, cb, a);
        if (state == DAH_DOOR_LOCKED) { // keyhole
            DahMaps_Bar(gfxCtx, &POLY_OPA_DISP, x, y, ax, ay, 0.35f, 0.5f, 20, 12, 4, a);
        } else if (state == DAH_DOOR_BARRED) { // bars
            for (s32 k = -1; k <= 1; k += 2) {
                DahMaps_Bar(gfxCtx, &POLY_OPA_DISP, x + ax * along * 0.4f * k, y + ay * along * 0.4f * k, ax, ay, 0.2f,
                            0.5f, 40, 40, 50, a);
            }
        }
    }
    gDPPipeSync(POLY_OPA_DISP++);
    gSPPopMatrix(POLY_OPA_DISP++, G_MTX_MODELVIEW);
    CLOSE_DISPS(gfxCtx);
}

// One full-size floor-map texture (a 96x85 picture stored at a higher resolution).
static void DahMaps_DrawSheet(GraphicsContext* gfxCtx, const char* tex, u8 bright, u8 alpha, f32 l, f32 t, f32 r,
                              f32 b) {
    f32 vu0, vv0, vw, vh;
    DahMaps_View(&vu0, &vv0, &vw, &vh);
    OPEN_DISPS(gfxCtx);
    gDPPipeSync(POLY_OPA_DISP++);
    gDPSetTextureLUT(POLY_OPA_DISP++, G_TT_NONE);
    gDPSetTextureFilter(POLY_OPA_DISP++, G_TF_BILERP);
    gDPSetCombineMode(POLY_OPA_DISP++, G_CC_MODULATEIA_PRIM, G_CC_MODULATEIA_PRIM);
    gDPSetPrimColor(POLY_OPA_DISP++, 0, 0, bright, bright, bright, alpha);
    gDPLoadTextureBlock_4b(POLY_OPA_DISP++, tex, G_IM_FMT_I, 96, 85, 0, G_TX_NOMIRROR | G_TX_CLAMP,
                           G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMASK, G_TX_NOMASK, G_TX_NOLOD, G_TX_NOLOD);
    {
        Vtx* v = Graph_Alloc(gfxCtx, 4 * sizeof(Vtx));
        s16 s0 = (s16)(vu0 * 32.0f), s1 = (s16)((vu0 + vw) * 32.0f);
        s16 t0 = (s16)(vv0 * 32.0f), t1 = (s16)((vv0 + vh) * 32.0f);
        DahMaps_SetVtx(&v[0], l, t, s0, t0);
        DahMaps_SetVtx(&v[1], r, t, s1, t0);
        DahMaps_SetVtx(&v[2], l, b, s0, t1);
        DahMaps_SetVtx(&v[3], r, b, s1, t1);
        gSPVertex(POLY_OPA_DISP++, v, 4, 0);
        gSP1Quadrangle(POLY_OPA_DISP++, 0, 2, 3, 1, 0);
    }
    CLOSE_DISPS(gfxCtx);
}

// Illustrated version of the floor being viewed. Same visibility rules as the original: with the dungeon map every
// room's outline shows and unvisited rooms stay blank; visited rooms are filled in. Returns true if it replaced the
// original map.
static bool DahMaps_DrawPauseFloor(PlayState* play, GraphicsContext* gfxCtx) {
    PauseContext* pauseCtx = &play->pauseCtx;
    s32 mi = gSaveContext.mapIndex;
    s32 floor = DahMaps_ViewedFloor();
    if (floor < 0 || mi < 0 || mi >= 10) {
        return false;
    }
    const DahPauseOutline* outline = NULL;
    for (s32 i = 0; i < DAH_PAUSE_OUTLINE_COUNT; i++) {
        if (sDahPauseOutlines[i].mapIndex == mi && sDahPauseOutlines[i].floor == floor) {
            outline = &sDahPauseOutlines[i];
        }
    }
    // keep the original map if the art pack is not installed
    if (outline == NULL || !ResourceMgr_FileExists(outline->tex)) {
        return false;
    }
    DahMaps_UpdateZoom(play, floor);
    bool onLinksFloor = (play->sceneNum == mi) && (floor == VREG(30));
    s32 curRoom = play->roomCtx.curRoom.num;
    s32 curPalette = (onLinksFloor && curRoom >= 0 && curRoom < 32) ? gMapData->roomPalette[mi][curRoom] : -1;
    f32 l, t, r, b;
    DahMaps_MapRect(pauseCtx, &l, &t, &r, &b);
    static s16 pulse = 0;
    pulse = (pulse + 1) % 60;
    u8 pulseVal = 190 + (u8)(65 * (pulse < 30 ? pulse : 60 - pulse) / 30);

    if (CHECK_DUNGEON_ITEM(DUNGEON_MAP, mi)) {
        DahMaps_DrawSheet(gfxCtx, outline->tex, 255, pauseCtx->alpha, l, t, r, b);
    }
    for (s32 i = 0; i < DAH_PAUSE_LAYER_COUNT; i++) {
        const DahPauseLayer* layer = &sDahPauseLayers[i];
        if (layer->mapIndex != mi || layer->floor != floor || !DahMaps_AreaSeen(mi, floor, layer->palette)) {
            continue;
        }
        u8 bright = (layer->palette == curPalette) ? pulseVal : 255;
        DahMaps_DrawSheet(gfxCtx, layer->tex, bright, pauseCtx->alpha, l, t, r, b);
    }
    DahMaps_DrawPauseDoors(play, gfxCtx, floor);
    return true;
}

static void DahMaps_DrawPauseArrow(PlayState* play, GraphicsContext* gfxCtx) {
    PauseContext* pauseCtx = &play->pauseCtx;
    s32 mi = gSaveContext.mapIndex;
    if (!CVarGetInteger(CVAR_ENHANCEMENT("DahMapArrow"), 0) || !ResourceMgr_FileExists("__OTR__dah/icons/player_arrow") ||
        mi < 0 || mi >= 10 || play->sceneNum != mi) {
        return;
    }
    s32 floor = DahMaps_ViewedFloor();
    if (floor != VREG(30)) {
        return; // only on the floor Link is standing on
    }
    const DahPauseLayer* layer = DahMaps_Layer(mi, floor, play->roomCtx.curRoom.num);
    if (layer == NULL) {
        return;
    }
    Player* player = GET_PLAYER(play);
    f32 u = layer->xf[0] * player->actor.world.pos.x + layer->xf[1];
    f32 v = layer->xf[2] * player->actor.world.pos.z + layer->xf[3];
    f32 l, t, r, b;
    DahMaps_MapRect(pauseCtx, &l, &t, &r, &b);
    f32 vu0, vv0, vw, vh;
    DahMaps_View(&vu0, &vv0, &vw, &vh);
    if (u < vu0 || u > vu0 + vw || v < vv0 || v > vv0 + vh) {
        return; // Link is outside the zoomed view
    }
    f32 x = l + (r - l) * (u - vu0) / vw;
    f32 y = t + (b - t) * (v - vv0) / vh;
    f32 sx = Math_SinS(player->actor.shape.rot.y), sz = Math_CosS(player->actor.shape.rot.y);
    f32 dx = layer->xf[0] * sx * (r - l) / vw;
    f32 dy = layer->xf[2] * sz * (b - t) / vh;
    OPEN_DISPS(gfxCtx);
    DahMaps_DrawArrowIcon(gfxCtx, &POLY_OPA_DISP, x, y, dx, dy, 5.0f, pauseCtx->alpha);
    CLOSE_DISPS(gfxCtx);
}

// Link's face over the region he is currently in, on the overworld pause map.
static void DahMaps_DrawWorldRegionMarker(PlayState* play, GraphicsContext* gfxCtx, f32 boxX, f32 boxTop, f32 boxW,
                                          f32 boxH) {
    PauseContext* pauseCtx = &play->pauseCtx;
    if (!CVarGetInteger(CVAR_ENHANCEMENT("DahMapArrow"), 0)) {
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
