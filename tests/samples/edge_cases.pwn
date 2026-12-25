#define EMPTY
public OnX(playerid)
{
    new a[10], Float:b = 1.5;
    new sz = sizeof a;
    label_here: a[0] = 1;
    goto label_here;
    for (new i = 0; i < 10; i++) { }
    do { b += 1.0; } while (b < 3.0);
    switch (sz)
    {
        case 1, 2: sz = 3;
        case 4..6: { sz = 0; }
        default: sz = -1;
    }
    exit;
}
native Foo(a) = Bar;
forward Baz();
stock const LIMIT = 10;
new x, y;
stock Float:Q[2][3] = {{1.0,2.0,3.0},{4.0,5.0,6.0}};
#emit PUSH.C 1
#if defined X
#else
#endif
main(){}
stock Float:Tagged(const Float:v, &ref, ...) { return 0; }
