#include <assert.h>
#include <stdio.h>
#include <stdlib.h>

#include "../Sources/XCACandidatePolicyV13.h"

typedef struct {
    XCACandidateFacts slots[16];
    size_t count;
} QueueFixture;

static XCACandidateFacts candidate(const char *userID, const char *commentID,
                                   const char *noteID, double timestamp) {
    return (XCACandidateFacts){"current", userID, commentID, noteID, timestamp, 1, 1, 1, 1, 0};
}

static XCACandidateDecision observe(QueueFixture *queue, XCACandidateFacts incoming) {
    size_t index = queue->count;
    for (size_t i = 0; i < queue->count; i++) {
        if (incoming.userID && !strcmp(incoming.userID, queue->slots[i].userID)) {
            index = i;
            break;
        }
    }
    XCACandidateDecision decision = XCACandidateDecide(&incoming,
        index < queue->count ? &queue->slots[index] : NULL, "current", 1000.0, 1100.0);
    decision = XCACandidateApplyCapacity(decision, queue->count);
    if (decision.disposition == XCACandidateAccepted || decision.disposition == XCACandidateReplaced) {
        assert(index < sizeof(queue->slots) / sizeof(queue->slots[0]));
        queue->slots[index] = incoming;
        if (index == queue->count) queue->count++;
    }
    return decision;
}

static int compareForSort(const void *left, const void *right) {
    return -XCACandidateCompare(left, right);
}

int main(void) {
    QueueFixture multi = {0};
    assert(observe(&multi, candidate("A", "A1", "note1", 1001)).disposition == XCACandidateAccepted);
    assert(observe(&multi, candidate("B", "B1", "note2", 1002)).disposition == XCACandidateAccepted);
    assert(multi.count == 2);
    assert(observe(&multi, candidate("A", "A2", "note1", 1003)).disposition == XCACandidateReplaced);
    assert(multi.count == 2);
    assert(observe(&multi, candidate("A", "A2", "note1", 1003)).disposition == XCACandidateDuplicate);
    assert(observe(&multi, candidate("A", "A1", "note1", 1001)).disposition == XCACandidateDuplicate);
    assert(observe(&multi, candidate("A", "A3", "another-owned-note", 1004)).disposition == XCACandidateReplaced);
    assert(!strcmp(multi.slots[0].noteID, "another-owned-note"));
    assert(multi.count == 2);

    QueueFixture tieForward = {0}, tieReverse = {0};
    observe(&tieForward, candidate("A", "comment01", "note1", 1001));
    observe(&tieForward, candidate("A", "comment02", "note1", 1001));
    observe(&tieReverse, candidate("A", "comment02", "note1", 1001));
    observe(&tieReverse, candidate("A", "comment01", "note1", 1001));
    assert(!strcmp(tieForward.slots[0].commentID, "comment02"));
    assert(!strcmp(tieForward.slots[0].commentID, tieReverse.slots[0].commentID));

    QueueFixture rejection = {0};
    XCACandidateFacts input = candidate("current", "C1", "note1", 1001);
    assert(observe(&rejection, input).disposition == XCACandidateExcluded);
    input = candidate("A", "A1", "note1", 999);
    assert(observe(&rejection, input).disposition == XCACandidateStale);
    input.timestamp = 1106;
    assert(observe(&rejection, input).reason == XCACandidateReasonFutureTimestamp);
    input.timestamp = NAN;
    assert(observe(&rejection, input).disposition == XCACandidateMissing);
    input.timestamp = 1001;
    input.accountID = "different-account";
    assert(observe(&rejection, input).disposition == XCACandidateConflict);
    input.accountID = "current";
    input.noteID = "";
    assert(observe(&rejection, input).disposition == XCACandidateMissing);
    input.noteID = "note1";
    input.userID = "bad id";
    assert(observe(&rejection, input).disposition == XCACandidateMissing);
    input.userID = "A";
    input.timestampAvailable = 0;
    assert(observe(&rejection, input).disposition == XCACandidateMissing);
    input.timestampAvailable = 1;
    input.eligible = 0;
    assert(observe(&rejection, input).disposition == XCACandidateExcluded);
    input.eligible = 1;
    input.ownershipVerified = 0;
    assert(observe(&rejection, input).disposition == XCACandidateExcluded);
    input.ownershipVerified = 1;
    input.firstLevelVerified = 0;
    assert(observe(&rejection, input).disposition == XCACandidateExcluded);
    input.firstLevelVerified = 1;
    input.referencePresent = 1;
    assert(observe(&rejection, input).disposition == XCACandidateExcluded);
    assert(rejection.count == 0);

    QueueFixture identityConflict = {0};
    observe(&identityConflict, candidate("A", "same-comment", "note1", 1001));
    assert(observe(&identityConflict, candidate("A", "same-comment", "different-note", 1002)).disposition == XCACandidateConflict);
    assert(!strcmp(identityConflict.slots[0].noteID, "note1"));

    QueueFixture sorted = {0};
    observe(&sorted, candidate("B", "comment1", "note1", 1003));
    observe(&sorted, candidate("A", "comment3", "note2", 1004));
    observe(&sorted, candidate("C", "comment2", "note1", 1003));
    qsort(sorted.slots, sorted.count, sizeof(XCACandidateFacts), compareForSort);
    assert(!strcmp(sorted.slots[0].userID, "A"));
    assert(!strcmp(sorted.slots[1].userID, "C"));
    assert(!strcmp(sorted.slots[2].userID, "B"));

    QueueFixture boundary = {0};
    assert(observe(&boundary, candidate("A", "start-second", "note1", 1000)).disposition == XCACandidateAccepted);
    assert(observe(&boundary, candidate("B", "clock-tolerance", "note1", 1105)).disposition == XCACandidateAccepted);
    XCACandidateDecision accepted = {XCACandidateAccepted, XCACandidateReasonNewUser};
    XCACandidateDecision replaced = {XCACandidateReplaced, XCACandidateReasonNewerComment};
    XCACandidateDecision duplicate = {XCACandidateDuplicate, XCACandidateReasonSameComment};
    assert(XCACandidateApplyCapacity(accepted, 255).disposition == XCACandidateAccepted);
    assert(XCACandidateApplyCapacity(accepted, 256).disposition == XCACandidateCapacity);
    assert(XCACandidateApplyCapacity(accepted, 300).reason == XCACandidateReasonCapacity);
    assert(XCACandidateApplyCapacity(replaced, 256).disposition == XCACandidateReplaced);
    assert(XCACandidateApplyCapacity(duplicate, 256).disposition == XCACandidateDuplicate);
    assert(!strcmp(XCACandidateDispositionName(XCACandidateCapacity), "capacity"));
    assert(!strcmp(XCACandidateReasonName(XCACandidateReasonCapacity), "candidate_queue_capacity_requires_new_run"));
    puts("candidate_policy_v13: multi-user queue, per-user dedup, cross-note replacement, stable ties, exclusions, freshness and conflicts passed");
    return 0;
}
