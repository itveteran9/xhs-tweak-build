#include "../Sources/XCAInteractionPolicyV12.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    assert(XCAInteractionLabel("\u8bc4\u8bba\u4e86\u4f60\u7684\u7b14\u8bb0") == XCAInteractionOwnComment);
    assert(XCAInteractionLabel("\u8bc4\u8bba\u4e86\u4f60\u7684\u4f5c\u54c1") == XCAInteractionOwnComment);
    assert(XCAInteractionLabel("\u56de\u590d\u4e86\u4f60\u7684\u8bc4\u8bba") == XCAInteractionReply);
    assert(XCAInteractionLabel(NULL) == XCAInteractionUnknown);
    assert(XCAInteractionLabel("") == XCAInteractionUnknown);
    assert(XCAInteractionLabel("\u4f60\u597d") == XCAInteractionUnknown);
    assert(XCAInteractionLabel("\u8bc4\u8bba\u4e86\u4f60\u7684\u7b14\u8bb0 \u521a\u521a") == XCAInteractionUnknown);
    puts("V12 native semantic labels: 7 assertions passed");
    return 0;
}
