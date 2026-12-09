#include "../Sources/XCAWorkflowPolicyV11.h"
#include "../Sources/XCAWorkflowJournalPolicyV11.h"

#include <assert.h>
#include <stdio.h>

static void test_arrival_boundary(void) {
    assert(!XCAWorkflowArrivalFresh(100.49, 100.50, 101.0));
    assert(XCAWorkflowArrivalFresh(100.50, 100.50, 101.0));
    assert(XCAWorkflowArrivalFresh(100.75, 100.50, 101.0));
    assert(!XCAWorkflowArrivalFresh(NAN, 100.50, 101.0));
    assert(!XCAWorkflowArrivalFresh(INFINITY, 100.50, 101.0));
    assert(!XCAWorkflowArrivalFresh(101.0, NAN, 101.0));
    assert(!XCAWorkflowArrivalFresh(101.0, 100.50, NAN));
    assert(!XCAWorkflowArrivalFresh(402.0, 100.50, 101.0));
    assert(XCAWorkflowArrivalFresh(401.0, 100.50, 101.0));
}

static void test_comment_freshness(void) {
    assert(XCAWorkflowCommentFresh(100.0, 100.75, 101.0));
    assert(!XCAWorkflowCommentFresh(99.0, 100.75, 101.0));
    assert(!XCAWorkflowCommentFresh(NAN, 100.75, 101.0));
    assert(!XCAWorkflowCommentFresh(INFINITY, 100.75, 101.0));
    assert(!XCAWorkflowCommentFresh(402.0, 100.75, 101.0));
    assert(!XCAWorkflowCommentFresh(100.0, 0.0, 101.0));
}

static void test_arrival_during_batch_survives(void) {
    uint64_t current = XCAWorkflowNextGeneration(0);
    uint64_t processed = 0;
    uint64_t loaded = current;
    assert(XCAWorkflowHasPendingGeneration(current, processed));
    current = XCAWorkflowNextGeneration(current);
    current = XCAWorkflowNextGeneration(current);
    processed = XCAWorkflowCommitGeneration(processed, loaded, current);
    assert(processed == 1 && current == 3);
    assert(XCAWorkflowHasPendingGeneration(current, processed));
    loaded = current;
    processed = XCAWorkflowCommitGeneration(processed, loaded, current);
    assert(processed == 3);
    assert(!XCAWorkflowHasPendingGeneration(current, processed));
}

static void test_generation_does_not_regress(void) {
    assert(XCAWorkflowCommitGeneration(5, 3, 8) == 5);
    assert(XCAWorkflowCommitGeneration(5, 9, 8) == 8);
    assert(XCAWorkflowNextGeneration(UINT64_MAX) == UINT64_MAX);
}

static void test_restart_discards_old_callback(void) {
    uint64_t firstEpoch = 8;
    assert(XCAWorkflowCallbackCurrent(firstEpoch, firstEpoch, true));
    assert(!XCAWorkflowCallbackCurrent(firstEpoch, firstEpoch, false));
    assert(!XCAWorkflowCallbackCurrent(firstEpoch, 9, true));
    assert(!XCAWorkflowCallbackCurrent(firstEpoch, 10, true));
    assert(XCAWorkflowCallbackCurrent(10, 10, true));
}

static void test_journal_stage_transitions(void) {
    static const bool expected[9][9] = {
        {0,1,1,0,0,0,0,0,1},
        {0,0,1,0,0,0,0,0,1},
        {0,0,0,1,0,0,0,0,1},
        {0,0,0,0,1,0,0,0,1},
        {0,0,0,0,0,1,0,0,1},
        {0,0,0,0,0,0,1,0,1},
        {0,0,0,0,0,1,0,1,1},
        {0,0,0,0,0,0,0,0,0},
        {0,0,0,0,0,0,0,0,0}
    };
    for (int previous = 0; previous < 9; ++previous)
        for (int next = 0; next < 9; ++next)
            assert(XCAJournalTransitionAllowed((XCAJournalStage)previous, (XCAJournalStage)next) == expected[previous][next]);
    assert(!XCAJournalTransitionAllowed(XCAJournalUnknown, XCAJournalBlocked));
    assert(!XCAJournalTransitionAllowed(XCAJournalClaimed, XCAJournalUnknown));
    assert(XCAJournalParseStage("card_pending") == XCAJournalCardPending);
    assert(XCAJournalParseStage("submitted") == XCAJournalUnknown);
    assert(XCAJournalParseStage(NULL) == XCAJournalUnknown);
}

static void test_journal_ack_confirmation(void) {
    XCAJournalStage sendResults[] = {XCAJournalCardSent, XCAJournalTextSent};
    for (size_t i = 0; i < sizeof(sendResults) / sizeof(sendResults[0]); ++i) {
        assert(XCAJournalConfirmationAllowed(sendResults[i], true, true, false));
        assert(!XCAJournalConfirmationAllowed(sendResults[i], false, true, true));
        assert(!XCAJournalConfirmationAllowed(sendResults[i], true, false, true));
        assert(!XCAJournalConfirmationAllowed(sendResults[i], false, false, true));
    }
    assert(!XCAJournalConfirmationAllowed(XCAJournalFollowed, true, true, false));
    assert(XCAJournalConfirmationAllowed(XCAJournalFollowed, false, false, true));
    assert(!XCAJournalConfirmationAllowed(XCAJournalUnknown, true, true, true));
}

static void test_partial_text_completion(void) {
    size_t index = 0;
    assert(XCAJournalTextProgress(XCAJournalTextPending, index, 2, &index) && index == 0);
    assert(XCAJournalTextProgress(XCAJournalTextSent, index, 2, &index) && index == 1);
    assert(!XCAJournalTextProgress(XCAJournalCompleted, index, 2, &index) && index == 1);
    assert(XCAJournalTextProgress(XCAJournalTextPending, index, 2, &index) && index == 1);
    assert(XCAJournalTextProgress(XCAJournalTextSent, index, 2, &index) && index == 2);
    assert(XCAJournalTextProgress(XCAJournalCompleted, index, 2, &index) && index == 2);
    assert(!XCAJournalTextProgress(XCAJournalTextPending, index, 2, &index));
    assert(!XCAJournalTextProgress(XCAJournalTextSent, index, 2, &index));
    assert(!XCAJournalTextProgress(XCAJournalCompleted, 3, 2, NULL));
    assert(!XCAJournalTextProgress(XCAJournalCompleted, 0, 0, NULL));
}

static void test_restart_blocks_all_partial_stages(void) {
    for (int stage = XCAJournalClaimed; stage <= XCAJournalTextSent; ++stage)
        assert(XCAJournalNeedsRestartBlock((XCAJournalStage)stage));
    assert(!XCAJournalNeedsRestartBlock(XCAJournalCompleted));
    assert(!XCAJournalNeedsRestartBlock(XCAJournalBlocked));
    assert(!XCAJournalNeedsRestartBlock(XCAJournalUnknown));
    assert(!XCAJournalTransitionAllowed(XCAJournalBlocked, XCAJournalFollowPending));
    assert(!XCAJournalTransitionAllowed(XCAJournalCompleted, XCAJournalCardPending));
}

static void test_journal_single_template_boundary(void) {
    size_t index = 0;
    assert(XCAJournalTextProgress(XCAJournalTextPending, index, 1, &index));
    assert(XCAJournalTextProgress(XCAJournalTextSent, index, 1, &index) && index == 1);
    assert(XCAJournalTextProgress(XCAJournalCompleted, index, 1, &index));
    assert(!XCAJournalTextProgress(XCAJournalTextSent, SIZE_MAX, SIZE_MAX, NULL));
}

int main(void) {
    test_arrival_boundary();
    test_comment_freshness();
    test_arrival_during_batch_survives();
    test_generation_does_not_regress();
    test_restart_discards_old_callback();
    test_journal_stage_transitions();
    test_journal_ack_confirmation();
    test_partial_text_completion();
    test_restart_blocks_all_partial_stages();
    test_journal_single_template_boundary();
    puts("V11 workflow and journal policy: 10 scenarios passed");
    return 0;
}
