#include <assert.h>
#include "../Sources/XCAMessagePagingPolicyV33.h"

int main(void) {
    assert(XCAMP30ScopeAllowed(1,1,1,0,0,1,1,1,1));
    assert(!XCAMP30ScopeAllowed(1,1,0,0,0,1,1,1,1));
    assert(!XCAMP30ScopeAllowed(1,1,1,1,0,1,1,1,1));
    assert(!XCAMP30ScopeAllowed(1,1,1,0,0,0,1,1,1));
    assert(!XCAMP30ScopeAllowed(1,1,1,0,0,1,1,0,1));
    assert(!XCAMP30ScopeAllowed(1,1,1,0,0,1,1,1,0));
    assert(XCAMP30DistinctHistoryEvidence(1,1,1,1,1,20,20,20,0));
    assert(!XCAMP30DistinctHistoryEvidence(0,1,1,1,1,20,20,20,0));
    assert(!XCAMP30DistinctHistoryEvidence(1,1,1,1,0,20,20,20,0));
    assert(!XCAMP30DistinctHistoryEvidence(1,1,0,1,1,20,20,20,0));
    assert(!XCAMP30DistinctHistoryEvidence(1,1,1,1,1,20,20,0,0));
    assert(!XCAMP30DistinctHistoryEvidence(1,1,1,1,1,20,20,20,1));
    assert(XCAMP30WindowWithoutOverlap(20,20,0));
    assert(!XCAMP30WindowWithoutOverlap(20,20,19));
    assert(!XCAMP30WindowWithoutOverlap(0,20,0));
    assert(XCAMP30KeepObservation(128,128));
    assert(!XCAMP30KeepObservation(127,128));
    return 0;
}
