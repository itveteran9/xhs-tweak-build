#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../Sources/XCAHistoryProbePolicyV33.h"

#define CAPACITY 4096U
typedef struct {
    unsigned long long rows[CAPACITY];
    size_t count;
    unsigned long long saved[CAPACITY];
    size_t savedCount;
    unsigned long long observed[CAPACITY];
    size_t observedCount;
    unsigned long long boundary;
    unsigned long long stagedHead;
    unsigned long long cursor;
    size_t pages;
    size_t slicePages;
    size_t yields;
    size_t acceptedEpochs;
    int scanning;
    int bootstrapCutoff;
} Model;

static int contains(const unsigned long long *values, size_t count,
                    unsigned long long value) {
    for (size_t i = 0; i < count; ++i) if (values[i] == value) return 1;
    return 0;
}

static void remember(Model *model, unsigned long long value) {
    if (contains(model->saved, model->savedCount, value)) return;
    assert(model->savedCount < CAPACITY);
    model->saved[model->savedCount++] = value;
}

static void initialize(Model *model, size_t fresh) {
    memset(model, 0, sizeof(*model));
    model->boundary = 100;
    model->count = fresh + 20;
    assert(model->count < CAPACITY);
    for (size_t i = 0; i < model->count; ++i)
        model->rows[i] = 100 + fresh - i;
    for (size_t i = fresh; i < model->count; ++i) remember(model, model->rows[i]);
    model->scanning = 1;
}

static void prepend(Model *model, size_t fresh) {
    assert(model->count + fresh < CAPACITY);
    unsigned long long previous = model->rows[0];
    memmove(model->rows + fresh, model->rows, model->count * sizeof(model->rows[0]));
    for (size_t i = 0; i < fresh; ++i) model->rows[i] = previous + fresh - i;
    model->count += fresh;
}

static XCAHistoryDecisionV33 read_page(Model *model, int accepted, int committed) {
    size_t offset = 0;
    if (model->cursor) {
        for (; offset < model->count; ++offset)
            if (model->rows[offset] == model->cursor) break;
        assert(offset < model->count);
        offset++;
    }
    size_t rows = model->count - offset;
    if (rows > 20) rows = 20;
    size_t unseen = 0;
    int boundaryFound = 0;
    for (size_t i = 0; i < rows; ++i) {
        unsigned long long value = model->rows[offset + i];
        boundaryFound |= model->bootstrapCutoff ? value <= 100 : value == model->boundary;
        unseen += !contains(model->observed, model->observedCount, value);
    }
    model->pages++;
    XCAHistoryDecisionV33 decision = XCAHistoryDecisionForPageV33(
        accepted, committed, 1, rows, boundaryFound, unseen,
        rows != 0, rows && model->rows[offset + rows - 1] == model->cursor,
        model->slicePages + 1);
    if (decision == XCAHistoryRetryV33) return decision;
    assert(accepted && committed);
    for (size_t i = 0; i < rows; ++i) {
        unsigned long long value = model->rows[offset + i];
        remember(model, value);
        if (!contains(model->observed, model->observedCount, value)) {
            assert(model->observedCount < CAPACITY);
            model->observed[model->observedCount++] = value;
        }
    }
    if (!model->cursor && rows) model->stagedHead = model->rows[offset];
    model->slicePages++;
    if (decision == XCAHistoryBoundaryReachedV33) {
        model->boundary = model->stagedHead;
        model->bootstrapCutoff = 0;
        model->scanning = 0;
        model->cursor = 0;
        model->acceptedEpochs++;
    } else if (decision == XCAHistoryContinueV33 || decision == XCAHistorySliceYieldV33) {
        model->cursor = model->rows[offset + rows - 1];
        if (decision == XCAHistorySliceYieldV33) {
            model->slicePages = 0;
            model->yields++;
        }
    } else if (decision != XCAHistoryEndedV33) {
        model->scanning = 0;
    }
    return decision;
}

static void drain(Model *model) {
    size_t guard = 0;
    while (model->scanning) {
        assert(++guard < CAPACITY);
        XCAHistoryDecisionV33 decision = read_page(model, 1, 1);
        assert(decision != XCAHistoryRetryV33 && decision != XCAHistoryCursorStalledV33);
    }
}

static void test_decisions(void) {
    assert(XCAHistoryDecisionForPageV33(1, 1, 1, 20, 0, 20, 1, 0, 1) == XCAHistoryContinueV33);
    assert(XCAHistoryDecisionForPageV33(1, 1, 1, 20, 0, 20, 1, 0, 4) == XCAHistoryContinueV33);
    assert(XCAHistoryDecisionForPageV33(1, 1, 1, 3, 0, 3, 1, 0, 1) == XCAHistoryContinueV33);
    assert(XCAHistoryDecisionForPageV33(1, 1, 1, 20, 0, 20, 1, 0, 31) == XCAHistoryContinueV33);
    assert(XCAHistoryDecisionForPageV33(1, 1, 1, 20, 0, 20, 1, 0, 32) == XCAHistorySliceYieldV33);
    assert(XCAHistoryDecisionForPageV33(1, 1, 1, 20, 1, 0, 1, 1, 32) == XCAHistoryBoundaryReachedV33);
    assert(XCAHistoryDecisionForPageV33(1, 1, 1, 0, 0, 0, 0, 0, 1) == XCAHistoryEndedV33);
    assert(XCAHistoryDecisionForPageV33(0, 1, 1, 20, 1, 20, 1, 0, 1) == XCAHistoryRetryV33);
    assert(XCAHistoryDecisionForPageV33(1, 0, 1, 20, 1, 20, 1, 0, 1) == XCAHistoryRetryV33);
    assert(XCAHistoryDecisionForPageV33(1, 1, 0, 20, 1, 20, 1, 0, 1) == XCAHistoryRetryV33);
    assert(XCAHistoryDecisionForPageV33(1, 1, 1, 129, 0, 20, 1, 0, 1) == XCAHistoryRetryV33);
    assert(XCAHistoryDecisionForPageV33(1, 1, 1, 20, 0, 20, 1, 1, 1) == XCAHistoryCursorStalledV33);
    assert(XCAHistoryDecisionForPageV33(1, 1, 1, 20, 0, 0, 1, 0, 1) == XCAHistoryCursorStalledV33);
    assert(XCAHistoryDecisionForPageV33(1, 1, 1, 20, 0, 20, 0, 0, 1) == XCAHistoryCursorStalledV33);
    assert(XCAHistoryMinimumPagesV33(0) == 0);
    assert(XCAHistoryMinimumPagesV33(10) == 1);
    assert(XCAHistoryMinimumPagesV33(20) == 1);
    assert(XCAHistoryMinimumPagesV33(21) == 2);
    assert(XCAHistoryMinimumPagesV33(90) == 5);
    assert(XCAHistoryMinimumPagesV33(110) == 6);
}

static void test_burst(size_t fresh, size_t expectedPages) {
    Model model;
    initialize(&model, fresh);
    drain(&model);
    assert(model.savedCount == fresh + 20);
    assert(model.pages == expectedPages);
    assert(model.boundary == 100 + fresh);
    assert(model.acceptedEpochs == 1);
}

static void test_arrivals_during_history(void) {
    Model model;
    initialize(&model, 90);
    assert(read_page(&model, 1, 1) == XCAHistoryContinueV33);
    assert(read_page(&model, 1, 1) == XCAHistoryContinueV33);
    unsigned long long originalCursor = model.cursor;
    prepend(&model, 90);
    assert(model.cursor == originalCursor);
    drain(&model);
    assert(model.savedCount == 110);
    assert(model.boundary == 190);
    model.scanning = 1;
    model.slicePages = 0;
    model.observedCount = 0;
    drain(&model);
    assert(model.savedCount == 200);
    assert(model.boundary == 280);
    assert(model.pages == 10);
    model.scanning = 1;
    assert(read_page(&model, 1, 1) == XCAHistoryBoundaryReachedV33);
    assert(model.savedCount == 200);
}

static void test_failed_page_and_restart(void) {
    Model model;
    initialize(&model, 110);
    assert(read_page(&model, 1, 1) == XCAHistoryContinueV33);
    unsigned long long cursor = model.cursor, boundary = model.boundary;
    size_t count = model.savedCount;
    assert(read_page(&model, 0, 0) == XCAHistoryRetryV33);
    assert(model.cursor == cursor && model.boundary == boundary && model.savedCount == count);
    assert(read_page(&model, 1, 0) == XCAHistoryRetryV33);
    assert(model.cursor == cursor && model.boundary == boundary && model.savedCount == count);
    Model restored = model;
    drain(&restored);
    assert(restored.savedCount == 130);
    assert(restored.boundary == 210);
    assert(restored.pages == 8);
}

static void test_scheduling_slice_is_not_total_cap(void) {
    Model model;
    initialize(&model, 1000);
    for (size_t i = 0; i < 32; ++i) read_page(&model, 1, 1);
    assert(model.yields == 1 && model.scanning && model.cursor);
    assert(model.boundary == 100 && model.savedCount == 660);
    Model restored = model;
    drain(&restored);
    assert(restored.savedCount == 1020 && restored.pages == 51);
    assert(restored.boundary == 1100 && restored.yields == 1);
}

static void test_empty_history_gap_recovery(void) {
    Model model;
    initialize(&model, 90);
    model.count = 90;
    for (size_t i = 0; i < 5; ++i)
        assert(read_page(&model, 1, 1) == XCAHistoryContinueV33);
    unsigned long long cursor = model.cursor;
    assert(read_page(&model, 1, 1) == XCAHistoryEndedV33);
    assert(model.boundary == 100 && model.cursor == cursor && model.scanning);
    model.count = 110;
    prepend(&model, 10);
    model.cursor = 0;
    model.stagedHead = 0;
    model.observedCount = 0;
    Model restored = model;
    drain(&restored);
    assert(restored.boundary == 200 && restored.savedCount == 120);
    assert(restored.acceptedEpochs == 1);
}

static void test_initial_130_new_messages_before_first_read(void) {
    Model model;
    initialize(&model, 130);
    model.savedCount = 0;
    model.boundary = 0;
    model.bootstrapCutoff = 1;
    assert(read_page(&model, 1, 1) == XCAHistoryContinueV33);
    assert(!model.boundary && model.scanning && model.savedCount == 20);
    drain(&model);
    size_t eligible = 0;
    for (size_t i = 0; i < model.savedCount; ++i) eligible += model.saved[i] > 100;
    assert(eligible == 130 && model.pages == 7);
    assert(model.boundary == 230 && model.acceptedEpochs == 1);
}

static void replay(int argc, char **argv) {
    assert(argc > 4 && (argc - 2) % 20 == 0);
    Model model = {0};
    model.count = (size_t)argc - 2;
    assert(model.count < CAPACITY);
    for (size_t i = 0; i < model.count; ++i) {
        model.rows[i] = strtoull(argv[i + 2], NULL, 10);
        assert(model.rows[i]);
        assert(!contains(model.rows, i, model.rows[i]));
    }
    model.boundary = model.rows[model.count - 1];
    remember(&model, model.boundary);
    model.scanning = 1;
    drain(&model);
    assert(model.savedCount == model.count);
    assert(model.pages == model.count / 20);
    assert(model.boundary == model.rows[0]);
    printf("{\"pages\":%zu,\"distinctMessageIDs\":%zu}\n", model.pages, model.savedCount);
}

int main(int argc, char **argv) {
    assert(argc >= 2);
    if (!strcmp(argv[1], "decisions")) test_decisions();
    else if (!strcmp(argv[1], "burst10")) test_burst(10, 1);
    else if (!strcmp(argv[1], "burst90")) test_burst(90, 5);
    else if (!strcmp(argv[1], "burst110")) test_burst(110, 6);
    else if (!strcmp(argv[1], "burst180")) test_burst(180, 10);
    else if (!strcmp(argv[1], "during")) test_arrivals_during_history();
    else if (!strcmp(argv[1], "failure")) test_failed_page_and_restart();
    else if (!strcmp(argv[1], "long")) test_scheduling_slice_is_not_total_cap();
    else if (!strcmp(argv[1], "gap")) test_empty_history_gap_recovery();
    else if (!strcmp(argv[1], "bootstrap")) test_initial_130_new_messages_before_first_read();
    else if (!strcmp(argv[1], "replay")) replay(argc, argv);
    else return 2;
    return 0;
}
