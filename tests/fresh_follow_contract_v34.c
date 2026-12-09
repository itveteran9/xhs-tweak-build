#include <assert.h>
#include "../Sources/XCAFreshFollowContractV34.h"

int main(void) {
    assert(XCAFreshFollowReturnContractSelectV34(0, 1, 1, 1, 1, 1, 1) == XCAFreshFollowReturnRejectedV34);
    assert(XCAFreshFollowReturnContractSelectV34(1, 1, 1, 0, 0, 0, 0) == XCAFreshFollowReturnSignalV34);
    assert(XCAFreshFollowReturnContractSelectV34(1, 1, 0, 0, 0, 0, 0) == XCAFreshFollowReturnRejectedV34);
    assert(XCAFreshFollowReturnContractSelectV34(1, 0, 1, 0, 0, 0, 0) == XCAFreshFollowReturnRejectedV34);
    assert(XCAFreshFollowReturnContractSelectV34(1, 0, 0, 1, 1, 0, 0) == XCAFreshFollowReturnRequestV34);
    assert(XCAFreshFollowReturnContractSelectV34(1, 0, 0, 1, 0, 0, 0) == XCAFreshFollowReturnRejectedV34);
    assert(XCAFreshFollowReturnContractSelectV34(1, 0, 0, 0, 1, 0, 0) == XCAFreshFollowReturnRejectedV34);
    assert(XCAFreshFollowReturnContractSelectV34(1, 1, 1, 1, 1, 1, 1) == XCAFreshFollowReturnSignalV34);
    assert(XCAFreshFollowReturnContractSelectV34(1, 0, 0, 0, 0, 1, 1) == XCAFreshFollowReturnURLV34);
    assert(XCAFreshFollowReturnContractSelectV34(1, 0, 0, 0, 0, 1, 0) == XCAFreshFollowReturnRejectedV34);
    assert(XCAFreshFollowReturnContractSelectV34(1, 0, 0, 0, 0, 0, 1) == XCAFreshFollowReturnRejectedV34);
    assert(XCAFreshFollowURLMayReadV34(1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1));
    for (int rejected = 0; rejected < 12; rejected++) {
        int flags[12];
        for (int index = 0; index < 12; index++) flags[index] = index != rejected;
        assert(!XCAFreshFollowURLMayReadV34(flags[0], flags[1], flags[2], flags[3], flags[4], flags[5],
            flags[6], flags[7], flags[8], flags[9], flags[10], flags[11]));
    }
    return 0;
}
