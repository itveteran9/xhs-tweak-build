#include "../Sources/XCASingleVerificationPolicyV19.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    XCASingleOfferInput valid = {.active=true,.sameRun=true,.sameAccount=true,.fresh=true,
        .ownRoot=true,.identityComplete=true,.chatVerified=true,.cardVerified=true,
        .textPresent=true,.abiVerified=true,.accountID="64da351c000000000100d766",
        .userID="6733706a000000001d02c75e",.followState=XCASingleFollowNone};
    assert(XCASingleDecideOffer(valid)==XCASingleOfferReady);
    XCASingleOfferInput input=valid;
    input.userID="other"; assert(XCASingleDecideOffer(input)==XCASingleOfferInvalid);
    input=valid; input.accountID="other"; assert(XCASingleDecideOffer(input)==XCASingleOfferInvalid);
    input=valid; input.fresh=false; assert(XCASingleDecideOffer(input)==XCASingleOfferInvalid);
    input=valid; input.ownRoot=false; assert(XCASingleDecideOffer(input)==XCASingleOfferInvalid);
    input=valid; input.sameRun=false; assert(XCASingleDecideOffer(input)==XCASingleOfferInvalid);
    input=valid; input.sameAccount=false; assert(XCASingleDecideOffer(input)==XCASingleOfferInvalid);
    input=valid; input.identityComplete=false; assert(XCASingleDecideOffer(input)==XCASingleOfferInvalid);
    input=valid; input.active=false; assert(XCASingleDecideOffer(input)==XCASingleOfferInvalid);
    input=valid; input.consumed=true; assert(XCASingleDecideOffer(input)==XCASingleOfferConsumed);
    input=valid; input.journaled=true; assert(XCASingleDecideOffer(input)==XCASingleOfferJournaled);
    input=valid; input.followState=XCASingleFollowAlready;
    assert(XCASingleDecideOffer(input)==XCASingleOfferAlreadyFollowed);
    input=valid; input.followState=XCASingleFollowUnknown;
    assert(XCASingleDecideOffer(input)==XCASingleOfferBlocked);
    input=valid; input.chatVerified=false; assert(XCASingleDecideOffer(input)==XCASingleOfferBlocked);
    input=valid; input.cardVerified=false; assert(XCASingleDecideOffer(input)==XCASingleOfferBlocked);
    input=valid; input.textPresent=false; assert(XCASingleDecideOffer(input)==XCASingleOfferBlocked);
    input=valid; input.abiVerified=false; assert(XCASingleDecideOffer(input)==XCASingleOfferBlocked);
    for (unsigned bits=0;bits<32;bits++) {
        bool active=bits&1,positive=bits&2,completed=bits&4,error=bits&8,timeout=bits&16;
        assert(XCASingleFollowConfirmed(active,positive,completed,error,timeout)==
            (active&&positive&&completed&&!error&&!timeout));
    }
    assert(XCASingleAckMatches(true,"uuid","uuid",valid.accountID,valid.accountID,valid.userID,valid.userID));
    assert(!XCASingleAckMatches(true,"uuid","different",valid.accountID,valid.accountID,valid.userID,valid.userID));
    assert(!XCASingleAckMatches(true,"uuid","uuid",valid.accountID,"other",valid.userID,valid.userID));
    assert(!XCASingleAckMatches(true,"uuid","uuid",valid.accountID,valid.accountID,valid.userID,"other"));
    assert(!XCASingleAckMatches(false,"uuid","uuid",valid.accountID,valid.accountID,valid.userID,valid.userID));
    assert(!XCASingleAckMatches(true,"","",valid.accountID,valid.accountID,valid.userID,valid.userID));
    for (unsigned bits=0;bits<16;bits++) {
        bool matched=bits&1,success=bits&2,error=bits&4,server=bits&8;
        assert(XCASingleAckSuccessful(matched,success,error,server)==(matched&&success&&!error&&server));
    }
    for (unsigned bits=0;bits<8;bits++) {
        bool exists=bits&1,success=bits&2,error=bits&4;
        assert(XCASinglePreferIncomingAck(exists,success,error)==(!exists||(success&&!error)));
    }
    puts("79 single verification policy assertions passed");
    return 0;
}
