#define MAC(%0,%1) \
    printf("%d %d", %0, %1)
main() { MAC(1,2); }
