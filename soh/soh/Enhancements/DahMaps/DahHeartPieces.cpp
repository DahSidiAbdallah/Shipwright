// Dah: Piece of Heart and Gold Skulltula counts per map region, using the randomizer's vanilla location table.
// Outdoors, only what the current Link (child or adult) can get in the unmodified game is counted.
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

// Outdoor collectibles that only one age can get; everything else counts for both.
static bool DahMaps_OtherAgeOnly(int rc) {
    bool childOnly = false, adultOnly = false;
    switch (rc) {
        case RC_ZD_CHEST:
        case RC_MARKET_BOMBCHU_BOWLING_SECOND_PRIZE:
        case RC_MARKET_LOST_DOG:
        case RC_MARKET_TREASURE_CHEST_GAME_REWARD:
        case RC_LW_SKULL_KID:
        case RC_LW_OCARINA_MEMORY_GAME:
        case RC_LH_CHILD_FISHING:
        case RC_ZR_FROGS_IN_THE_RAIN:
        case RC_ZR_FROGS_OCARINA_GAME:
        case RC_GC_POT_FREESTANDING_POH:
        case RC_GRAVEYARD_DAMPE_GRAVEDIGGING_TOUR:
        case RC_LLR_FREESTANDING_POH:
        case RC_KF_GS_KNOW_IT_ALL_HOUSE:
        case RC_KF_GS_BEAN_PATCH:
        case RC_LW_GS_BEAN_PATCH_NEAR_BRIDGE:
        case RC_LW_GS_BEAN_PATCH_NEAR_THEATER:
        case RC_DMT_GS_BEAN_PATCH:
        case RC_COLOSSUS_GS_BEAN_PATCH:
        case RC_LH_GS_BEAN_PATCH:
        case RC_LH_GS_LAB_WALL:
        case RC_LH_GS_SMALL_ISLAND:
        case RC_GV_GS_BEAN_PATCH:
        case RC_GV_GS_SMALL_BRIDGE:
        case RC_DMC_GS_BEAN_PATCH:
        case RC_DMC_GS_CRATE:
        case RC_GRAVEYARD_GS_BEAN_PATCH:
        case RC_GRAVEYARD_GS_WALL:
        case RC_KAK_GS_HOUSE_UNDER_CONSTRUCTION:
        case RC_KAK_GS_SKULLTULA_HOUSE:
        case RC_KAK_GS_GUARDS_HOUSE:
        case RC_KAK_GS_TREE:
        case RC_KAK_GS_WATCHTOWER:
        case RC_ZF_GS_TREE:
        case RC_ZF_GS_ABOVE_THE_LOG:
        case RC_GC_GS_BOULDER_MAZE:
        case RC_MARKET_GS_GUARD_HOUSE:
        case RC_HC_GS_TREE:
        case RC_HC_GS_STORMS_GROTTO:
        case RC_LLR_GS_TREE:
        case RC_LLR_GS_RAIN_SHED:
        case RC_LLR_GS_HOUSE_WINDOW:
        case RC_LLR_GS_BACK_WALL:
        case RC_ZR_GS_TREE:
        case RC_ZR_GS_LADDER:
            childOnly = true;
            break;
        case RC_COLOSSUS_FREESTANDING_POH:
        case RC_ZF_ICEBERG_FREESTANDING_POH:
        case RC_ZF_BOTTOM_FREESTANDING_POH:
        case RC_LH_FREESTANDING_POH:
        case RC_GF_CHEST:
        case RC_GF_HBA_1000_POINTS:
        case RC_KAK_MAN_ON_ROOF:
        case RC_GRAVEYARD_FREESTANDING_POH:
        case RC_GRAVEYARD_DAMPE_RACE_FREESTANDING_POH:
        case RC_DMC_VOLCANO_FREESTANDING_POH:
        case RC_KF_GS_HOUSE_OF_TWINS:
        case RC_LW_GS_ABOVE_THEATER:
        case RC_SFM_GS:
        case RC_COLOSSUS_GS_TREE:
        case RC_COLOSSUS_GS_HILL:
        case RC_LH_GS_TREE:
        case RC_LH_GS_LAB_CRATE:
        case RC_GV_GS_BEHIND_TENT:
        case RC_GV_GS_PILLAR:
        case RC_KAK_GS_ABOVE_IMPAS_HOUSE:
        case RC_ZF_GS_HIDDEN_CAVE:
        case RC_GC_GS_CENTER_PLATFORM:
        case RC_ZD_GS_FROZEN_WATERFALL:
        case RC_DMT_GS_ABOVE_DODONGOS_CAVERN:
        case RC_DMT_GS_FALLING_ROCKS_PATH:
        case RC_ZR_GS_NEAR_RAISED_GROTTOS:
        case RC_ZR_GS_ABOVE_BRIDGE:
        case RC_GF_GS_TOP_FLOOR:
        case RC_GF_HBA_RANGE_GS:
        case RC_WASTELAND_GS:
        case RC_OGC_GS:
            adultOnly = true;
            break;
        default:
            break;
    }
    return gSaveContext.linkAge == LINK_AGE_CHILD ? adultOnly : childOnly;
}

struct DahHeartPiece {
    s32 rc;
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
            if (loc == nullptr || (loc->GetVanillaItem() != RG_PIECE_OF_HEART && loc->GetVanillaItem() != RG_TREASURE_GAME_HEART) ||
                loc->GetQuest() == RCQUEST_MQ) {
                continue;
            }
            s32 region = DahMaps_AreaToRegion(loc->GetArea());
            if (region >= 0) {
                list.push_back({ rc, region, loc->GetCollectionCheck() });
            }
        }
    }
    return list;
}

extern "C" void DahMaps_GetHeartPieces(s32 region, s32* got, s32* total) {
    *got = 0;
    *total = 0;
    for (const DahHeartPiece& p : DahMaps_HeartPieceList()) {
        if (p.region != region || DahMaps_OtherAgeOnly(p.rc)) {
            continue;
        }
        (*total)++;
        // The unmodified game keeps these two in different flags than the randomizer does.
        bool collected;
        if (p.rc == RC_HF_DEKU_SCRUB_GROTTO && !IS_RANDO) {
            collected = Flags_GetItemGetInf(ITEMGETINF_DEKU_SCRUB_HEART_PIECE);
        } else if (p.rc == RC_LH_CHILD_FISHING && !IS_RANDO) {
            collected = (HIGH_SCORE(HS_FISHING) & HS_FISH_PRIZE_CHILD) != 0;
        } else if (p.check.type == SPOILER_CHK_RANDOMIZER_INF) {
            collected = Flags_GetRandomizerInf((RandomizerInf)p.check.flag);
        } else {
            collected = DahMaps_IsCollected(p.check);
        }
        if (collected) {
            (*got)++;
        }
    }
}

// Bits of this region's Gold Skulltula flags that the current Link cannot get.
extern "C" u32 DahMaps_GetOtherAgeSkulls(s32 region) {
    u32 bits = 0;
    for (int rc = 0; rc < RC_MAX; rc++) {
        if (!DahMaps_OtherAgeOnly(rc)) {
            continue;
        }
        Rando::Location* loc = Rando::StaticData::GetLocation((RandomizerCheck)rc);
        if (loc == nullptr) {
            continue;
        }
        Rando::SpoilerCollectionCheck c = loc->GetCollectionCheck();
        if (c.type == SPOILER_CHK_GOLD_SKULLTULA && c.scene == region) {
            bits |= c.flag;
        }
    }
    return bits;
}
