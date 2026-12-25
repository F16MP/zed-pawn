main()
{
    new a = 1, b = 2;
    new r = a > 1 ? a : b;
    new Float:f = a ? Float:b : Float:a;
    goto done;
done:
    return r;
}
