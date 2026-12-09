#include <assert.h>
#include <math.h>
#include "../Sources/XCADurableInboxPolicyV33.h"

int main(void) {
    assert(XCAD29LegacyBooleanConvertible(1, 0, 0));
    assert(XCAD29LegacyBooleanConvertible(1, 0, 1));
    assert(XCAD29LegacyBooleanConvertible(1, 0, -0.0));
    assert(!XCAD29LegacyBooleanConvertible(1, 0, 2));
    assert(!XCAD29LegacyBooleanConvertible(1, 0, -1));
    assert(!XCAD29LegacyBooleanConvertible(1, 0, 0.5));
    assert(!XCAD29LegacyBooleanConvertible(1, 0, NAN));
    assert(!XCAD29LegacyBooleanConvertible(1, 0, INFINITY));
    assert(!XCAD29LegacyBooleanConvertible(1, 0, -INFINITY));
    assert(!XCAD29LegacyBooleanConvertible(1, 1, 0));
    assert(!XCAD29LegacyBooleanConvertible(1, 1, 1));
    assert(!XCAD29LegacyBooleanConvertible(0, 0, 0));
    assert(!XCAD29LegacyBooleanConvertible(0, 0, 1));
    return 0;
}
