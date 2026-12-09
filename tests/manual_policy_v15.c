#include "../Sources/XCAManualPolicyV15.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    XCAManualIdentity selected = {"user_a", "comment_a", "note_a"};
    XCAManualIdentity missing = {"user_a", "comment_a", ""};
    assert(XCAManualCardBindingForCapture(true, true, selected, "user_a", "comment_a", "note_a") == XCAManualCardExactNote);
    assert(XCAManualCardBindingForCapture(true, true, selected, "user_a", "comment_a", "") == XCAManualCardSelectedComment);
    assert(XCAManualCardBindingForCapture(true, true, selected, "user_a", "comment_a", NULL) == XCAManualCardSelectedComment);
    assert(XCAManualCardBindingForCapture(false, true, selected, "user_a", "comment_a", "") == XCAManualCardRejected);
    assert(XCAManualCardBindingForCapture(false, true, selected, "user_a", "comment_a", "note_a") == XCAManualCardExactNote);
    assert(XCAManualCardBindingForCapture(true, false, selected, "user_a", "comment_a", "") == XCAManualCardRejected);
    assert(XCAManualCardBindingForCapture(true, true, selected, "user_b", "comment_a", "") == XCAManualCardRejected);
    assert(XCAManualCardBindingForCapture(true, true, selected, "user_a", "comment_b", "") == XCAManualCardRejected);
    assert(XCAManualCardBindingForCapture(true, true, selected, "user_a", "comment_a", "note_b") == XCAManualCardRejected);
    assert(XCAManualCardBindingForCapture(true, true, missing, "user_a", "comment_a", "") == XCAManualCardRejected);
    assert(XCAManualCardBindingForCapture(true, true, selected, "", "comment_a", "") == XCAManualCardRejected);
    assert(XCAManualCardBindingForCapture(true, true, selected, "user_a", "", "") == XCAManualCardRejected);
    assert(XCAManualFollowTransitionForCapture(true, true, false, true, true, false));
    assert(!XCAManualFollowTransitionForCapture(false, true, false, true, true, false));
    assert(!XCAManualFollowTransitionForCapture(true, true, false, true, false, false));
    assert(!XCAManualFollowTransitionForCapture(true, true, true, true, true, false));
    assert(!XCAManualFollowTransitionForCapture(true, true, true, true, false, false));
    assert(!XCAManualFollowTransitionForCapture(true, false, false, true, true, false));
    assert(!XCAManualFollowTransitionForCapture(true, true, false, false, true, false));
    assert(XCAManualFollowTransitionForCapture(true, false, false, false, false, true));
    assert(!XCAManualFollowTransitionForCapture(false, false, false, false, false, true));
    puts("manual policy V15: 21 checks passed");
    return 0;
}
