// Dah: Piece of Heart counts per map region, using the randomizer's vanilla location table.
#include "soh/Enhancements/randomizer/static_data.h"
#include "soh/OTRGlobals.h"
#include <vector>

extern "C" {
#include "z64.h"
#include "functions.h"
#include "macros.h"
extern PlayState* gPlayState;
extern SaveContext gSaveContext;
}

// Region index = index into gAreaGsFlags (same grouping as the pause map Skulltula icons).
static s32 DahMaps_AreaToRegion(RandomizerCheckArea area) {
    switch (area) {
        case RCAREA_DEKU_TREE: return 0;
        case RCAREA_DODONGOS_CAVERN: return 1;
        case RCAREA_JABU_JABUS_BELLY: return 2;
        case RCAREA_FOREST_TEMPLE: return 3;
        case RCAREA_FIRE_TEMPLE: return 4;
        case RCAREA_WATER_TEMPLE: return 5;
        case RCAREA_SPIRIT_TEMPLE: return 6;
        case RCAREA_SHADOW_TEMPLE: return 7;
        case RCAREA_BOTTOM_OF_THE_WELL: return 8;
        case RCAREA_ICE_CAVERN: return 9;
        case RCAREA_HYRULE_FIELD: return 10;
        case RCAREA_LON_LON_RANCH: return 11;
        case RCAREA_KOKIRI_FOREST: return 12;
        case RCAREA_LOST_WOODS:
        case RCAREA_SACRED_FOREST_MEADOW: return 13;
        case RCAREA_MARKET:
        case RCAREA_HYRULE_CASTLE: return 14;
        case RCAREA_DEATH_MOUNTAIN_TRAIL:
        case RCAREA_DEATH_MOUNTAIN_CRATER:
        case RCAREA_GORON_CITY: return 15;
        case RCAREA_KAKARIKO_VILLAGE:
        case RCAREA_GRAVEYARD: return 16;
        case RCAREA_ZORAS_RIVER:
        case RCAREA_ZORAS_DOMAIN:
        case RCAREA_ZORAS_FOUNTAIN: return 17;
        case RCAREA_LAKE_HYLIA: return 18;
        case RCAREA_GERUDO_VALLEY: return 19;
        case RCAREA_GERUDO_FORTRESS:
        case RCAREA_GERUDO_TRAINING_GROUND: return 20;
        case RCAREA_WASTELAND:
        case RCAREA_DESERT_COLOSSUS: return 21;
        default: return -1;
    }
}

static bool DahMaps_IsCollected(const Rando::SpoilerCollectionCheck& c) {
    switch (c.type) {
        case SPOILER_CHK_ITEM_GET_INF: return Flags_GetItemGetInf(c.flag);
        case SPOILER_CHK_EVENT_CHK_INF: return Flags_GetEventChkInf(c.flag);
        case SPOILER_CHK_INF_TABLE: return Flags_GetInfTable(c.flag);
        case SPOILER_CHK_CHEST:
            if (gPlayState != nullptr && gPlayState->sceneNum == c.scene) {
                return Flags_GetTreasure(gPlayState, c.flag);
            }
            return c.scene < ARRAY_COUNT(gSaveContext.sceneFlags) && (gSaveContext.sceneFlags[c.scene].chest & (1u << c.flag));
        case SPOILER_CHK_COLLECTABLE:
            if (gPlayState != nullptr && gPlayState->sceneNum == c.scene) {
                return Flags_GetCollectible(gPlayState, c.flag);
            }
            return c.flag < 32 && c.scene < ARRAY_COUNT(gSaveContext.sceneFlags) &&
                   (gSaveContext.sceneFlags[c.scene].collect & (1u << c.flag));
        default: return false;
    }
}

struct DahHeartPiece {
    s32 region;
    Rando::SpoilerCollectionCheck check;
};

static std::vector<DahHeartPiece>& DahMaps_HeartPieceList() {
    static std::vector<DahHeartPiece> list;
    static bool built = false;
    if (!built) {
        built = true;
        for (int rc = 0; rc < RC_MAX; rc++) {
            Rando::Location* loc = Rando::StaticData::GetLocation((RandomizerCheck)rc);
            if (loc == nullptr || loc->GetVanillaItem() != RG_PIECE_OF_HEART || loc->GetQuest() == RCQUEST_MQ) {
                continue;
            }
            s32 region = DahMaps_AreaToRegion(loc->GetArea());
            if (region >= 0) {
                list.push_back({ region, loc->GetCollectionCheck() });
            }
        }
    }
    return list;
}

extern "C" void DahMaps_GetHeartPieces(s32 region, s32* got, s32* total) {
    *got = 0;
    *total = 0;
    for (const DahHeartPiece& p : DahMaps_HeartPieceList()) {
        if (p.region != region) {
            continue;
        }
        (*total)++;
        if (DahMaps_IsCollected(p.check)) {
            (*got)++;
        }
    }
}
