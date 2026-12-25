// openmp_snippet.pwn: open.mp-style snippet for testing highlighting and grammar coverage.
// Adjust the include line to match your open.mp installation.

#include <open.mp>

#pragma tabsize 4

#if defined OMP_TEST_MODE
    #define DEBUG_PRINT(%0) print(%0)
#else
    #define DEBUG_PRINT(%0)
#endif

const MAX_DAMAGE_LOG = 32;
static Float:g_TotalDamage[MAX_PLAYERS];

stock Float:GetPlayerTotalDamage(playerid)
{
    return g_TotalDamage[playerid];
}

public OnGameModeInit()
{
    print("open.mp snippet loaded");
    return 1;
}

public OnPlayerSpawn(playerid)
{
    GivePlayerWeapon(playerid, 24, 50);
    SetPlayerArmour(playerid, 100.0);
    return 1;
}

public OnPlayerGiveDamage(playerid, damagedid, Float:amount, weaponid, bodypart)
{
    g_TotalDamage[playerid] += amount;

    switch (weaponid)
    {
        case 22..24:
        {
            DEBUG_PRINT("Pistol-class hit");
        }
        default:
            DEBUG_PRINT("Other hit");
    }
    return 1;
}
