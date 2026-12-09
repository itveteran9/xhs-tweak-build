#include "../Sources/XCADependencyABI.h"
#include <assert.h>
#include <stdio.h>

static unsigned checks;
#define CHECK(condition) do { assert(condition); checks++; } while (0)

int main(void) {
    CHECK(XCADependencyEncodingMatches("@24@0:8@16", XCADependencyObjectLookup));
    CHECK(XCADependencyEncodingMatches("@16@0:8", XCADependencyObjectGetter));
    CHECK(XCADependencyEncodingMatches("B16@0:8", XCADependencyBoolGetter));
    CHECK(!XCADependencyEncodingMatches(NULL, XCADependencyObjectLookup));
    CHECK(!XCADependencyEncodingMatches("", XCADependencyObjectLookup));
    CHECK(!XCADependencyEncodingMatches("@16@0:8", XCADependencyObjectLookup));
    CHECK(!XCADependencyEncodingMatches("@24@0:8@16", XCADependencyObjectGetter));
    CHECK(!XCADependencyEncodingMatches("v24@0:8@16", XCADependencyObjectLookup));
    CHECK(!XCADependencyEncodingMatches("@24@0:8q16", XCADependencyObjectLookup));
    CHECK(!XCADependencyEncodingMatches("@24@0:8@?16", XCADependencyObjectLookup));
    CHECK(!XCADependencyEncodingMatches("@32@0:8@16@24", XCADependencyObjectLookup));
    CHECK(!XCADependencyEncodingMatches("@24@0:8@16extra", XCADependencyObjectLookup));
    CHECK(!XCADependencyEncodingMatches("@?16@0:8", XCADependencyObjectGetter));
    CHECK(!XCADependencyEncodingMatches("q16@0:8", XCADependencyBoolGetter));
    CHECK(!XCADependencyEncodingMatches("c16@0:8", XCADependencyBoolGetter));
    CHECK(!XCADependencyEncodingMatches("B16@0:8", (XCADependencyABIKind)99));
    printf("dependency ABI V17: %u checks passed\n", checks);
    return 0;
}
