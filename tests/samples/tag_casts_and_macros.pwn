#define MAC(%0,%1) \
    printf("%d %d", %0, %1)

CMD:hello(playerid, params[])
{
    SendClientMessage(playerid, -1, "hi");
    return 1;
}

public OnGameModeInit()
{
    new Float:dist = Float:GetPlayerTotal() + Float:0;
    new bool:flag = bool:1;
    new c = 'ab';
    if (dist > Float:10) { }
    return 1;
}
