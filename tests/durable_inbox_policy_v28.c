#include <assert.h>
#include <math.h>
#include "../Sources/XCADurableInboxPolicyV33.h"
int main(void) {
    assert(XCAD28ValidBatch(1) && XCAD28ValidBatch(20));
    assert(!XCAD28ValidBatch(0) && !XCAD28ValidBatch(21) && !XCAD28ValidBatch(1.5));
    assert(!XCAD28ValidBatch(NAN) && !XCAD28ValidBatch(INFINITY));
    assert(XCAD28Classify(1, 101, 100, 102) == XCAD28PendingAnalysis);
    assert(XCAD28Classify(1, 99, 100, 102) == XCAD28Historical);
    assert(XCAD28Classify(1, 100, 100, 102) == XCAD28FreshnessUnresolved);
    assert(XCAD28Classify(0, 101, 100, 102) == XCAD28StructureExcluded);
    assert(XCAD28Classify(1, 100, 100.8, 102) == XCAD28FreshnessUnresolved);
    assert(XCAD28Classify(1, 105, 100.8, 102) == XCAD28FreshnessUnresolved);
    assert(XCAD28Classify(1, NAN, 100.8, 102) == XCAD28FreshnessUnresolved);
    assert(XCAD28Classify(1, 3601, 100.8, 3602) == XCAD28PendingAnalysis);
    /* A startup baseline arriving late must retain comments since enable. */
    double startup_rows[] = {80, 90, 99, 100, 101, 102, 103};
    unsigned long pending = 0, unresolved = 0, historical = 0;
    for (size_t i = 0; i < sizeof(startup_rows)/sizeof(startup_rows[0]); i++) {
        XCAD28Disposition d = XCAD28Classify(1, startup_rows[i], 100.8, 104);
        pending += d == XCAD28PendingAnalysis;
        unresolved += d == XCAD28FreshnessUnresolved;
        historical += d == XCAD28Historical;
    }
    assert(pending == 3 && unresolved == 1 && historical == 3);
    /* Relaunch cannot classify the same unseen post-enable row as history. */
    assert(XCAD28Classify(1, 103, 100.8, 3700) == XCAD28PendingAnalysis);
    /* Re-enabling starts a fresh cutoff and excludes comments while disabled. */
    assert(XCAD28Classify(1, 103, 200.8, 201) == XCAD28Historical);
    assert(XCAD28CoverageUnknown(1, 0, 20, 0));
    assert(XCAD28CoverageUnknown(0, 0, 20, 1));
    assert(!XCAD28CoverageUnknown(1, 1, 20, 0));
    assert(XCAD28MayAdvanceCheckpoint(1, 1, 0, 102, 100));
    assert(!XCAD28MayAdvanceCheckpoint(0, 1, 0, 102, 100));
    assert(!XCAD28MayAdvanceCheckpoint(1, 0, 0, 102, 100));
    assert(!XCAD28MayAdvanceCheckpoint(1, 1, 1, 102, 100));
    assert(!XCAD28MayAdvanceCheckpoint(1, 1, 0, 99, 100));
    assert(XCAD28CanInsert(4, 5, 0) && XCAD28CanInsert(5, 5, 1));
    assert(!XCAD28CanInsert(5, 5, 0));
    assert(XCAD28RequestMayAdvance(200, 100));
    assert(!XCAD28RequestMayAdvance(90, 100));
    assert(!XCAD28RequestMayAdvance(NAN, 100));
    /* The later response belongs to an old request predating a new push. */
    assert(!XCAD28ReadResolvesArrival(90, 100));
    assert(XCAD28ReadResolvesArrival(100, 100));
    return 0;
}
