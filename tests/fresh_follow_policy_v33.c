#include <assert.h>
#include "../Sources/XCAFreshFollowPolicyV33.h"

int main(void) {
    const char *target = "6733706a000000001d02c75e";
    assert(XCAFreshFollowCandidateV33(target, target, "none", 0, 0) == XCAFreshFollowNoneV33);
    assert(XCAFreshFollowCandidateV33(target, target, "follows", 0, 0) == XCAFreshFollowFollowsV33);
    assert(XCAFreshFollowCandidateV33(target, "other_user", "follows", 0, 0) == XCAFreshFollowUnknownV33);
    assert(XCAFreshFollowCandidateV33(target, "", "follows", 0, 0) == XCAFreshFollowUnknownV33);
    assert(XCAFreshFollowCandidateV33(target, target, "unknown", 0, 0) == XCAFreshFollowUnknownV33);
    assert(XCAFreshFollowCandidateV33(target, target, "true", 0, 0) == XCAFreshFollowUnknownV33);
    assert(XCAFreshFollowCandidateV33(target, target, "follows", 1, 0) == XCAFreshFollowUnknownV33);
    assert(XCAFreshFollowCandidateV33(target, target, "none", 0, 1) == XCAFreshFollowUnknownV33);
    assert(XCAFreshFollowCandidateV33(NULL, target, "follows", 0, 0) == XCAFreshFollowUnknownV33);
    assert(XCAFreshFollowCandidateV33(target, NULL, "follows", 0, 0) == XCAFreshFollowUnknownV33);
    assert(XCAFreshFollowCandidateV33(target, target, NULL, 0, 0) == XCAFreshFollowUnknownV33);
    assert(XCAFreshFollowMergeV33(XCAFreshFollowUnknownV33, XCAFreshFollowNoneV33) == XCAFreshFollowNoneV33);
    assert(XCAFreshFollowMergeV33(XCAFreshFollowNoneV33, XCAFreshFollowNoneV33) == XCAFreshFollowNoneV33);
    assert(XCAFreshFollowMergeV33(XCAFreshFollowNoneV33, XCAFreshFollowFollowsV33) == XCAFreshFollowConflictV33);
    assert(XCAFreshFollowMergeV33(XCAFreshFollowFollowsV33, XCAFreshFollowNoneV33) == XCAFreshFollowConflictV33);
    assert(XCAFreshFollowMergeV33(XCAFreshFollowConflictV33, XCAFreshFollowNoneV33) == XCAFreshFollowConflictV33);
    assert(!XCAFreshFollowMayResolveV33(1, 1, 0, XCAFreshFollowUnknownV33));
    assert(!XCAFreshFollowMayResolveV33(1, 1, 0, XCAFreshFollowConflictV33));
    assert(!XCAFreshFollowMayResolveV33(1, 0, 0, XCAFreshFollowFollowsV33));
    assert(!XCAFreshFollowMayResolveV33(1, 1, 1, XCAFreshFollowFollowsV33));
    assert(!XCAFreshFollowMayResolveV33(0, 1, 0, XCAFreshFollowNoneV33));
    assert(XCAFreshFollowMayResolveV33(1, 1, 0, XCAFreshFollowNoneV33));
    assert(XCAFreshFollowMayResolveV33(1, 1, 0, XCAFreshFollowFollowsV33));
    return 0;
}
