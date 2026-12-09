#include "../Sources/XCANativeCandidatePolicyV16.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>

int main(void) {
    assert(XCANativeCandidateEligible(true, true, false, 100.0, 100.8, 105.0));
    assert(!XCANativeCandidateEligible(false, true, false, 101.0, 100.8, 105.0));
    assert(!XCANativeCandidateEligible(true, false, false, 101.0, 100.8, 105.0));
    assert(!XCANativeCandidateEligible(true, true, true, 101.0, 100.8, 105.0));
    assert(!XCANativeCandidateEligible(true, true, false, 99.0, 100.8, 105.0));
    assert(!XCANativeCandidateEligible(true, true, false, 406.0, 100.8, 105.0));
    assert(!XCANativeCandidateEligible(true, true, false, NAN, 100.8, 105.0));
    assert(!XCANativeCandidateEligible(true, true, false, 101.0, 0.0, 105.0));

    assert(XCANativeCandidateScopeAllowed(true, true, true, true, false, 1));
    assert(XCANativeCandidateScopeAllowed(true, true, true, true, false, 2));
    assert(XCANativeCandidateScopeAllowed(true, true, true, true, false, 128));
    assert(!XCANativeCandidateScopeAllowed(false, true, true, true, false, 1));
    assert(!XCANativeCandidateScopeAllowed(true, false, true, true, false, 1));
    assert(!XCANativeCandidateScopeAllowed(true, true, false, true, false, 1));
    assert(!XCANativeCandidateScopeAllowed(true, true, true, false, false, 1));
    assert(!XCANativeCandidateScopeAllowed(true, true, true, true, true, 1));
    assert(!XCANativeCandidateScopeAllowed(true, true, true, true, false, 0));

    assert(XCANativeCandidateTargetMatched(true, true, true));
    assert(!XCANativeCandidateTargetMatched(false, true, true));
    assert(!XCANativeCandidateTargetMatched(false, false, true));
    assert(!XCANativeCandidateTargetMatched(true, false, true));
    assert(!XCANativeCandidateTargetMatched(true, true, false));
    assert(!XCANativeCandidateTargetMatched(true, false, false));
    assert(!XCANativeCandidateTargetMatched(false, false, false));
    puts("native candidate policy V16: 24 checks passed");
    return 0;
}
