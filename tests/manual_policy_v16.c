#include "../Sources/XCAManualPolicyV16.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    XCAManualIdentity candidate={"user_a","comment_a","note_a"};
    XCAManualIdentity second={"user_a","comment_b","note_b"};
    XCAManualIdentity incomplete={"user_a","comment_a",""};
    assert(XCAV16CardMatchesCandidate(candidate,"user_a","comment_a","note_a","note_a"));
    assert(XCAV16CardMatchesCandidate(candidate,"user_a","comment_a","","note_a"));
    assert(XCAV16CardMatchesCandidate(candidate,"user_a","comment_a","note_a",NULL));
    assert(!XCAV16CardMatchesCandidate(candidate,"user_b","comment_a","","note_a"));
    assert(!XCAV16CardMatchesCandidate(candidate,"user_a","comment_b","","note_a"));
    assert(!XCAV16CardMatchesCandidate(candidate,"user_a","comment_a","note_b","note_a"));
    assert(!XCAV16CardMatchesCandidate(candidate,"user_a","comment_a","note_a","note_b"));
    assert(!XCAV16CardMatchesCandidate(candidate,"user_a","comment_a",NULL,NULL));
    assert(!XCAV16CardMatchesCandidate(incomplete,"user_a","comment_a","","note_a"));
    assert(!XCAV16CardMatchesCandidate(candidate,"","comment_a","","note_a"));
    assert(!XCAV16CardMatchesCandidate(candidate,"user_a","","","note_a"));
    assert(!XCAV16CardMatchesCandidate(second,"user_a","comment_a","","note_a"));
    assert(XCAV16CardMatchesCandidate(second,"user_a","comment_b","","note_b"));
    const char *path="/discovery.6a859be9000000000502a559";
    assert(XCAV16CardLinkShapeValid("xhsdiscover","item",path,false,true));
    assert(!XCAV16CardLinkShapeValid("https","item",path,false,true));
    assert(!XCAV16CardLinkShapeValid("xhsdiscover","example.com",path,false,true));
    assert(!XCAV16CardLinkShapeValid("xhsdiscover","item",path,true,true));
    assert(!XCAV16CardLinkShapeValid("xhsdiscover","item",path,false,false));
    assert(!XCAV16CardLinkShapeValid("xhsdiscover","item","/discovery.6a859be9000000000502a55",false,true));
    assert(!XCAV16CardLinkShapeValid("xhsdiscover","item","/discovery.6a859be9000000000502a559/",false,true));
    assert(!XCAV16CardLinkShapeValid("xhsdiscover","item","/discovery.6a859be9000000000502a55g",false,true));
    assert(!XCAV16CardLinkShapeValid("xhsdiscover","item","/wrongnote.6a859be9000000000502a559",false,true));
    assert(!XCAV16CardLinkShapeValid(NULL,"item",path,false,true));
    assert(!XCAV16CardLinkShapeValid("xhsdiscover",NULL,path,false,true));
    assert(!XCAV16CardLinkShapeValid("xhsdiscover","item",NULL,false,true));
    assert(XCAV16CardLinkShapeValid("xhsdiscover","item","/discovery.6A859BE9000000000502A559",false,true));
    puts("manual policy V16: 26 checks passed");
    return 0;
}
