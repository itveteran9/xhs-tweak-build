#include "../Sources/XCAManualPolicyV14.h"
#include <assert.h>
#include <stdio.h>

static unsigned checks;
#define CHECK(condition) do { assert(condition); checks++; } while (0)

int main(void) {
    const XCAManualIdentity target = {"user_a", "comment_a", "note_a"};
    const XCAManualIdentity same = {"user_a", "comment_a", "note_a"};
    const XCAManualIdentity otherUser = {"user_b", "comment_a", "note_a"};
    const XCAManualIdentity otherComment = {"user_a", "comment_b", "note_a"};
    const XCAManualIdentity otherNote = {"user_a", "comment_a", "note_b"};
    const XCAManualIdentity missingUser = {NULL, "comment_a", "note_a"};
    const XCAManualIdentity missingComment = {"user_a", "", "note_a"};
    const XCAManualIdentity missingNote = {"user_a", "comment_a", NULL};
    const XCAManualIdentity whitespace = {"user a", "comment_a", "note_a"};
    const XCAManualIdentity control = {"user_a", "comment\na", "note_a"};

    // Eligibility is derived from the native label and absence of a parent.
    CHECK(XCAManualTargetValid(true, true, true, target));
    CHECK(!XCAManualTargetValid(false, true, true, target));
    CHECK(!XCAManualTargetValid(true, false, true, target));
    CHECK(!XCAManualTargetValid(true, true, false, target));
    CHECK(!XCAManualTargetValid(true, true, true, missingUser));
    CHECK(!XCAManualTargetValid(true, true, true, missingComment));
    CHECK(!XCAManualTargetValid(true, true, true, missingNote));
    CHECK(!XCAManualTargetValid(true, true, true, whitespace));
    CHECK(!XCAManualTargetValid(true, true, true, control));

    CHECK(XCAManualLockSame(target, same));
    CHECK(!XCAManualLockSame(target, otherUser));
    CHECK(!XCAManualLockSame(target, otherComment));
    CHECK(!XCAManualLockSame(target, otherNote));
    CHECK(!XCAManualLockSame(target, missingUser));
    CHECK(!XCAManualLockSame(missingComment, target));

    CHECK(XCAManualResultBindingValid(true, true, true, true, true));
    CHECK(!XCAManualResultBindingValid(false, true, true, true, true));
    CHECK(!XCAManualResultBindingValid(true, false, true, true, true));
    CHECK(!XCAManualResultBindingValid(true, true, false, true, true));
    CHECK(!XCAManualResultBindingValid(true, true, true, false, true));
    CHECK(!XCAManualResultBindingValid(true, true, true, true, false));

    // A transport error overrides a success flag and a populated message ID.
    CHECK(XCAManualResultClassification(true, false, true) == XCAManualResultSuccess);
    CHECK(XCAManualResultClassification(true, false, false) == XCAManualResultUnconfirmed);
    CHECK(XCAManualResultClassification(true, true, true) == XCAManualResultFailure);
    CHECK(XCAManualResultClassification(true, true, false) == XCAManualResultFailure);
    CHECK(XCAManualResultClassification(false, false, true) == XCAManualResultFailure);
    CHECK(XCAManualResultClassification(false, false, false) == XCAManualResultFailure);
    CHECK(XCAManualResultClassification(false, true, true) == XCAManualResultFailure);
    CHECK(XCAManualResultClassification(false, true, false) == XCAManualResultFailure);

    printf("manual policy V14: %u checks passed\n", checks);
    return 0;
}
