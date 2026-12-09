#include "../Sources/XCADryRunPolicyV17.h"
#include <assert.h>
#include <stdio.h>

static unsigned checks;
#define CHECK(expression) do { assert(expression); checks++; } while (0)

static XCADryRunInput readyInput(void) {
    XCADryRunInput input = {0};
    input.candidate = (XCAManualIdentity){"commenter-1", "comment-1", "note-1"};
    input.candidateAccountID = "account-1";
    input.currentAccountID = "account-1";
    input.candidateRunID = "run-1";
    input.currentRunID = "run-1";
    input.eligible = true;
    input.fresh = true;
    input.ownRoot = true;
    input.foreground = true;
    input.followUserID = "commenter-1";
    input.followAccountID = "account-1";
    input.followRunID = "run-1";
    input.followBefore = XCADryRunNotFollowed;
    input.followAfter = XCADryRunFollowed;
    input.followResult = XCADryRunFollowResultSuccess;
    input.explicitFollowEntryObserved = true;
    input.chatAvailable = true;
    input.chatUserID = "commenter-1";
    input.chatOwnerAccountID = "account-1";
    input.chatGroupKnown = true;
    input.cardCommentID = "comment-1";
    input.cardNoteID = "note-1";
    input.cardLinkNoteID = "note-1";
    input.cardEntryObserved = true;
    input.textEntryObserved = true;
    input.cardTemplatePresent = true;
    input.textTemplatePresent = true;
    return input;
}

static void checkScopeBlocked(XCADryRunInput input, uint64_t expectedReason) {
    XCADryRunPlan plan = XCADryRunEvaluate(input);
    CHECK(!plan.candidateAccepted);
    CHECK(plan.followDecision == XCADryRunFollowBlockedScope);
    CHECK(plan.sendDecision == XCADryRunSendBlockedScope);
    CHECK(plan.reasons & expectedReason);
    CHECK(plan.planOnly && !plan.recipientDeliveryProven);
}

static void checkSendDependencyBlocked(XCADryRunInput input, uint64_t expectedReason) {
    XCADryRunPlan plan = XCADryRunEvaluate(input);
    CHECK(plan.candidateAccepted);
    CHECK(plan.followDecision == XCADryRunFollowTransitionObserved);
    CHECK(plan.sendDecision == XCADryRunSendBlockedDependencies);
    CHECK(plan.reasons & expectedReason);
    CHECK(plan.planOnly && !plan.recipientDeliveryProven);
}

int main(void) {
    XCADryRunInput input = readyInput();
    XCADryRunPlan plan = XCADryRunEvaluate(input);
    CHECK(plan.candidateAccepted);
    CHECK(plan.followDecision == XCADryRunFollowTransitionObserved);
    CHECK(plan.sendDecision == XCADryRunSendPlanReady);
    CHECK(plan.chatDependency == XCADryRunChatObservedSameAccount);
    CHECK(plan.cardIdentitySource == XCADryRunCardIdentityNativeAndLink);
    CHECK(plan.reasons == 0);
    CHECK(plan.planOnly && !plan.recipientDeliveryProven);
    CHECK(!strcmp(plan.wouldBeFollowSelector, "followWithId:scene:subScene:parentSource:"));
    CHECK(!strcmp(plan.wouldBeCardSelector, "sendAttachmenetNoteCommentWithComment:text:baseChatModel:"));
    CHECK(!strcmp(plan.wouldBeTextSelector, "sendTextMessageWithText:chatUserModel:"));

    input = readyInput(); input.eligible = false;
    checkScopeBlocked(input, XCADryRunReasonCandidateIneligible);
    input = readyInput(); input.fresh = false;
    checkScopeBlocked(input, XCADryRunReasonCandidateStale);
    input = readyInput(); input.ownRoot = false;
    checkScopeBlocked(input, XCADryRunReasonNotOwnRoot);
    input = readyInput(); input.foreground = false;
    checkScopeBlocked(input, XCADryRunReasonNotForeground);
    input = readyInput(); input.candidate.commentID = NULL;
    checkScopeBlocked(input, XCADryRunReasonIncompleteIdentity);
    input = readyInput(); input.candidate.noteID = "note 1";
    checkScopeBlocked(input, XCADryRunReasonIncompleteIdentity);
    input = readyInput(); input.currentAccountID = "account-2";
    checkScopeBlocked(input, XCADryRunReasonAccountConflict);
    input = readyInput(); input.currentRunID = "run-2";
    checkScopeBlocked(input, XCADryRunReasonRunConflict);
    input = readyInput(); input.candidate.userID = "account-1";
    checkScopeBlocked(input, XCADryRunReasonSelfComment);
    input = readyInput(); input.identityConflict = true;
    checkScopeBlocked(input, XCADryRunReasonIdentityConflict);

    input = readyInput(); input.followBefore = XCADryRunFollowed;
    plan = XCADryRunEvaluate(input);
    CHECK(plan.followDecision == XCADryRunFollowSkipAlreadyFollowed);
    CHECK(plan.sendDecision == XCADryRunSendSkippedAlreadyFollowed);
    CHECK(plan.reasons & XCADryRunReasonAlreadyFollowed);
    input.followResult = XCADryRunFollowResultFailure;
    input.followAfter = XCADryRunNotFollowed;
    plan = XCADryRunEvaluate(input);
    CHECK(plan.sendDecision == XCADryRunSendSkippedAlreadyFollowed);
    CHECK(plan.followDecision == XCADryRunFollowSkipAlreadyFollowed);

    input = readyInput(); input.followBefore = XCADryRunFollowUnknown;
    plan = XCADryRunEvaluate(input);
    CHECK(plan.followDecision == XCADryRunFollowBlockedUnknown);
    CHECK(plan.sendDecision == XCADryRunSendBlockedFollow);
    CHECK(plan.reasons & XCADryRunReasonFollowUnknown);
    input = readyInput(); input.followBefore = (XCADryRunFollowState)99;
    plan = XCADryRunEvaluate(input);
    CHECK(plan.followDecision == XCADryRunFollowBlockedUnknown);
    CHECK(plan.sendDecision == XCADryRunSendBlockedFollow);
    CHECK(plan.reasons & XCADryRunReasonFollowUnknown);
    input = readyInput(); input.followAfter = XCADryRunFollowUnknown;
    plan = XCADryRunEvaluate(input);
    CHECK(plan.followDecision == XCADryRunFollowBlockedUnknown);
    CHECK(plan.sendDecision == XCADryRunSendBlockedFollow);
    CHECK(plan.reasons & XCADryRunReasonFollowUnknown);
    input = readyInput(); input.followAfter = (XCADryRunFollowState)99;
    plan = XCADryRunEvaluate(input);
    CHECK(plan.followDecision == XCADryRunFollowBlockedUnknown);
    CHECK(plan.sendDecision == XCADryRunSendBlockedFollow);
    CHECK(plan.reasons & XCADryRunReasonFollowUnknown);
    input = readyInput(); input.followAfter = XCADryRunNotFollowed;
    plan = XCADryRunEvaluate(input);
    CHECK(plan.followDecision == XCADryRunFollowBlockedConflict);
    CHECK(plan.reasons & XCADryRunReasonFollowStateConflict);
    CHECK(plan.sendDecision == XCADryRunSendBlockedFollow);
    input = readyInput(); input.followResult = XCADryRunFollowResultFailure;
    plan = XCADryRunEvaluate(input);
    CHECK(plan.followDecision == XCADryRunFollowBlockedFailure);
    CHECK(plan.reasons & XCADryRunReasonFollowFailed);
    CHECK(plan.sendDecision == XCADryRunSendBlockedFollow);
    input = readyInput(); input.followResult = XCADryRunFollowResultNone;
    plan = XCADryRunEvaluate(input);
    CHECK(plan.followDecision == XCADryRunFollowIfNotFollowed);
    CHECK(plan.reasons & XCADryRunReasonFollowUnconfirmed);
    CHECK(plan.sendDecision == XCADryRunSendBlockedFollow);
    input = readyInput(); input.followResult = XCADryRunFollowResultUnconfirmed;
    plan = XCADryRunEvaluate(input);
    CHECK(plan.sendDecision == XCADryRunSendBlockedFollow);
    CHECK(plan.reasons & XCADryRunReasonFollowUnconfirmed);
    input = readyInput(); input.explicitFollowEntryObserved = false;
    plan = XCADryRunEvaluate(input);
    CHECK(plan.followDecision == XCADryRunFollowBlockedEntry);
    CHECK(plan.reasons & XCADryRunReasonFollowEntryMissing);
    CHECK(!plan.wouldBeFollowSelector);

    input = readyInput(); input.followUserID = "commenter-2";
    plan = XCADryRunEvaluate(input);
    CHECK(plan.followDecision == XCADryRunFollowBlockedUnknown);
    CHECK(plan.reasons & XCADryRunReasonFollowIdentityConflict);
    input = readyInput(); input.followAccountID = "account-2";
    plan = XCADryRunEvaluate(input);
    CHECK(plan.sendDecision == XCADryRunSendBlockedFollow);
    CHECK(plan.reasons & XCADryRunReasonFollowIdentityConflict);
    input = readyInput(); input.followRunID = "run-2";
    plan = XCADryRunEvaluate(input);
    CHECK(plan.sendDecision == XCADryRunSendBlockedFollow);
    CHECK(plan.reasons & XCADryRunReasonFollowIdentityConflict);

    input = readyInput(); input.chatAvailable = false;
    checkSendDependencyBlocked(input, XCADryRunReasonChatMissing);
    input = readyInput(); input.chatUserID = "commenter-2";
    checkSendDependencyBlocked(input, XCADryRunReasonChatIdentityConflict);
    input = readyInput(); input.chatOwnerAccountID = "account-2";
    checkSendDependencyBlocked(input, XCADryRunReasonChatIdentityConflict);
    input = readyInput(); input.chatOwnerAccountID = NULL;
    checkSendDependencyBlocked(input, XCADryRunReasonChatIdentityConflict);
    input = readyInput(); input.chatGroupKnown = false;
    checkSendDependencyBlocked(input, XCADryRunReasonChatGroupOrUnknown);
    input = readyInput(); input.chatIsGroup = true;
    checkSendDependencyBlocked(input, XCADryRunReasonChatGroupOrUnknown);

    input = readyInput(); input.cardNoteID = NULL;
    plan = XCADryRunEvaluate(input);
    CHECK(plan.sendDecision == XCADryRunSendPlanReady);
    CHECK(plan.cardIdentitySource == XCADryRunCardIdentityLinkNoteID);
    input.cardNoteID = "";
    plan = XCADryRunEvaluate(input);
    CHECK(plan.sendDecision == XCADryRunSendPlanReady);
    CHECK(plan.cardIdentitySource == XCADryRunCardIdentityLinkNoteID);
    input = readyInput(); input.cardLinkNoteID = NULL;
    plan = XCADryRunEvaluate(input);
    CHECK(plan.sendDecision == XCADryRunSendPlanReady);
    CHECK(plan.cardIdentitySource == XCADryRunCardIdentityNativeNoteID);
    input.cardNoteID = NULL;
    checkSendDependencyBlocked(input, XCADryRunReasonCardIdentityMissing);
    input = readyInput(); input.cardCommentID = NULL;
    checkSendDependencyBlocked(input, XCADryRunReasonCardIdentityMissing);
    input = readyInput(); input.cardCommentID = "comment-2";
    checkSendDependencyBlocked(input, XCADryRunReasonCardIdentityConflict);
    input = readyInput(); input.cardNoteID = "note-2";
    checkSendDependencyBlocked(input, XCADryRunReasonCardIdentityConflict);
    input = readyInput(); input.cardLinkNoteID = "note-2";
    checkSendDependencyBlocked(input, XCADryRunReasonCardIdentityConflict);
    input = readyInput(); input.cardCommentID = "comment 1";
    checkSendDependencyBlocked(input, XCADryRunReasonCardIdentityConflict);
    input = readyInput(); input.cardNoteID = "note 1";
    checkSendDependencyBlocked(input, XCADryRunReasonCardIdentityConflict);
    input = readyInput(); input.cardLinkNoteID = "note 1";
    checkSendDependencyBlocked(input, XCADryRunReasonCardIdentityConflict);
    input = readyInput(); input.cardNoteID = NULL; input.cardLinkNoteID = "prefix-note-1-suffix";
    checkSendDependencyBlocked(input, XCADryRunReasonCardIdentityConflict);
    input = readyInput(); input.cardEntryObserved = false;
    checkSendDependencyBlocked(input, XCADryRunReasonCardEntryMissing);
    CHECK(!XCADryRunEvaluate(input).wouldBeCardSelector);
    input = readyInput(); input.textEntryObserved = false;
    checkSendDependencyBlocked(input, XCADryRunReasonTextEntryMissing);
    CHECK(!XCADryRunEvaluate(input).wouldBeTextSelector);
    input = readyInput(); input.cardTemplatePresent = false;
    checkSendDependencyBlocked(input, XCADryRunReasonCardTemplateMissing);
    input = readyInput(); input.textTemplatePresent = false;
    checkSendDependencyBlocked(input, XCADryRunReasonTextTemplateMissing);

    input = readyInput(); input.followBefore = XCADryRunFollowed;
    input.chatAvailable = false;
    input.cardNoteID = NULL; input.cardLinkNoteID = NULL;
    plan = XCADryRunEvaluate(input);
    CHECK(plan.sendDecision == XCADryRunSendSkippedAlreadyFollowed);
    CHECK(plan.reasons & XCADryRunReasonAlreadyFollowed);
    CHECK(plan.reasons & XCADryRunReasonChatMissing);
    CHECK(plan.reasons & XCADryRunReasonCardIdentityMissing);
    CHECK(plan.planOnly && !plan.recipientDeliveryProven);

    CHECK(!strcmp(XCADryRunFollowDecisionName(XCADryRunFollowIfNotFollowed), "follow_if_not_followed"));
    CHECK(!strcmp(XCADryRunSendDecisionName(XCADryRunSendPlanReady), "card_and_text_plan_ready"));
    CHECK(!strcmp(XCADryRunChatDependencyName(XCADryRunChatMissing), "missing_observed_chat"));
    CHECK(!strcmp(XCADryRunCardIdentitySourceName(XCADryRunCardIdentityLinkNoteID), "parsed_link_note_id"));
    printf("dry run policy V17: %u checks passed\n", checks);
    return 0;
}
