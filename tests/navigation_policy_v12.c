#include "../Sources/XCANavigationPolicyV12.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    const uintptr_t original[] = { 11, 22 };
    const uintptr_t current[] = { 11, 22 };
    const uintptr_t replaced[] = { 11, 24 };
    const uintptr_t pushed[] = { 11, 22, 33 };
    const uintptr_t changedRoot[] = { 12, 22, 33 };
    const uintptr_t extraPush[] = { 11, 22, 33, 44 };

    assert(XCANavigationRouteCurrent(true, true, true, true, false, current, 2, original, 2, 22));
    assert(!XCANavigationRouteCurrent(true, false, true, true, false, current, 2, original, 2, 22));
    assert(!XCANavigationRouteCurrent(true, true, false, true, false, current, 2, original, 2, 22));
    assert(!XCANavigationRouteCurrent(true, true, true, false, false, current, 2, original, 2, 22));
    assert(!XCANavigationRouteCurrent(true, true, true, true, true, current, 2, original, 2, 22));
    assert(!XCANavigationRouteCurrent(false, true, true, true, false, current, 2, original, 2, 22));
    assert(!XCANavigationRouteCurrent(true, true, true, true, false, replaced, 2, original, 2, 22));
    assert(!XCANavigationRouteCurrent(true, true, true, true, false, pushed, 3, original, 2, 22));
    assert(!XCANavigationRouteCurrent(true, true, true, true, false, current, 2, original, 2, 99));

    // The content may be a child of stack entry 33; ownership uses the stack anchor.
    assert(XCANavigationListOwned(true, false, pushed, 3, original, 2, 33));
    assert(!XCANavigationListOwned(false, false, pushed, 3, original, 2, 33));
    assert(!XCANavigationListOwned(true, true, pushed, 3, original, 2, 33));
    assert(!XCANavigationListOwned(true, false, changedRoot, 3, original, 2, 33));
    assert(!XCANavigationListOwned(true, false, extraPush, 4, original, 2, 33));
    assert(!XCANavigationListOwned(true, false, current, 2, original, 2, 33));
    assert(!XCANavigationListOwned(true, false, pushed, 3, original, 2, 44));
    assert(!XCANavigationListOwned(true, false, NULL, 3, original, 2, 33));
    assert(!XCANavigationListOwned(true, false, pushed, 3, original, 0, 33));

    const uintptr_t outerOriginal[] = { 101 };
    const uintptr_t outerPushed[] = { 101, 301 };
    const uintptr_t outerChanged[] = { 102, 301 };
    const uintptr_t outerExtra[] = { 101, 301, 302 };
    const uintptr_t innerOriginal[] = { 201 };
    const uintptr_t innerPushed[] = { 201, 301 };
    const uintptr_t innerChanged[] = { 202 };
    XCANavigationFrozenStack ancestors[] = {
        { 1, outerPushed, 2, outerOriginal, 1, false },
        { 2, innerOriginal, 1, innerOriginal, 1, false }
    };
    assert(XCANavigationNestedListOwned(ancestors, 2, 1, 301, true, true));
    assert(!XCANavigationNestedListOwned(ancestors, 2, 2, 301, true, true));
    assert(!XCANavigationNestedListOwned(ancestors, 2, 3, 301, true, true));
    assert(!XCANavigationNestedListOwned(ancestors, 2, 1, 301, false, true));
    assert(!XCANavigationNestedListOwned(ancestors, 2, 1, 301, true, false));
    ancestors[0].currentStack = outerChanged;
    assert(!XCANavigationNestedListOwned(ancestors, 2, 1, 301, true, true));
    ancestors[0].currentStack = outerExtra; ancestors[0].currentCount = 3;
    assert(!XCANavigationNestedListOwned(ancestors, 2, 1, 301, true, true));
    ancestors[0].currentStack = outerPushed; ancestors[0].currentCount = 2;
    ancestors[1].currentStack = innerChanged;
    assert(!XCANavigationNestedListOwned(ancestors, 2, 1, 301, true, true));
    ancestors[1].currentStack = innerOriginal; ancestors[1].transitionActive = true;
    assert(!XCANavigationNestedListOwned(ancestors, 2, 1, 301, true, true));
    ancestors[1].transitionActive = false; ancestors[0].transitionActive = true;
    assert(!XCANavigationNestedListOwned(ancestors, 2, 1, 301, true, true));
    ancestors[0].transitionActive = false;
    ancestors[0].currentStack = outerOriginal; ancestors[0].currentCount = 1;
    ancestors[1].currentStack = innerPushed; ancestors[1].currentCount = 2;
    assert(XCANavigationNestedListOwned(ancestors, 2, 2, 301, true, true));
    assert(!XCANavigationNestedListOwned(ancestors, 2, 2, 302, true, true));
    assert(!XCANavigationNestedListOwned(NULL, 2, 2, 301, true, true));
    assert(!XCANavigationNestedListOwned(ancestors, 0, 2, 301, true, true));
    assert(!XCANavigationNestedListOwned(ancestors, 9, 2, 301, true, true));
    assert(!XCANavigationNestedListOwned(ancestors, 2, 0, 301, true, true));
    ancestors[0].navigationID = 2;
    assert(!XCANavigationNestedListOwned(ancestors, 2, 2, 301, true, true));
    puts("35 navigation policy checks passed");
    return 0;
}
