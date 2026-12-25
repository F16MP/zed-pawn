// samp_mode.pwn: sample SA-MP gamemode for testing highlighting and pawncc.
// Requires the SA-MP 0.3.7 include (a_samp.inc) in pawno/include or qawno/include.

#include <a_samp>

#define MAX_GREETING_LEN    (64)
#define COLOR_WHITE         0xFFFFFFFF

enum PlayerInfo
{
    pName[MAX_PLAYER_NAME],
    pScore,
    Float:pHealthBackup
}

new PlayerData[MAX_PLAYERS][PlayerInfo];
new Float:g_SpawnX = 1958.33, g_SpawnY = 1343.12, Float:g_SpawnZ = 15.36;
static g_Greeted;

forward SendWelcome(playerid);
public SendWelcome(playerid)
{
    new greeting[MAX_GREETING_LEN];
    format(greeting, sizeof(greeting), "Welcome, %s!", PlayerData[playerid][pName]);
    SendClientMessage(playerid, COLOR_WHITE, greeting);
    return 1;
}

public OnGameModeInit()
{
    SetGameModeText("Blank Mode");
    AddPlayerClass(0, 1958.33, 1343.12, 15.36, 270.0, 0, 0, 0, 0, 0, 0);
    CreateVehicle(411, 1960.0, 1344.0, 15.0, 90.0, -1, -1, -1);
    return 1;
}

public OnPlayerConnect(playerid)
{
    GetPlayerName(playerid, PlayerData[playerid][pName], MAX_PLAYER_NAME);
    g_Greeted++;
    SendWelcome(playerid);
    return 1;
}

public OnPlayerSpawn(playerid)
{
    SetPlayerPos(playerid, g_SpawnX, g_SpawnY, g_SpawnZ);
    SetPlayerHealth(playerid, 100.0);
    return 1;
}

public OnPlayerCommandText(playerid, cmdtext[])
{
    if (!strcmp(cmdtext, "/heal", true))
    {
        SetPlayerHealth(playerid, 100.0);
        SendClientMessage(playerid, 0x00FF00FF, "Healed!");
        return 1;
    }
    return 0;
}

main()
{
    print("samp_mode.pwn loaded");
}
