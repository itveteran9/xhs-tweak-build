"""Run the production reader restoration sequence against a deterministic clock.

The V42 log ending 063058 has valid reads before a pause, then an unbound
reader and no timer after resume. The V43 log ending 082801 loses its timer
after the retry reset. These scenarios must keep polling without another push.
"""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ReaderResumeV44Tests(unittest.TestCase):
    def test_actual_restoration_flow_survives_pause_and_retry_backoff(self):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("Host C compiler required")
        source = (ROOT / "Sources/XCAHeadlessReadV33.inc").read_text(encoding="utf-8")
        # Compile the actual scalar-only production orchestration, not a
        # duplicated model of its branch decisions.
        restore = re.search(
            r"static void XCAH44RestoreReaderAndTick\(BOOL readerBound, BOOL timerActive\) \{.*?\n\}",
            source, re.DOTALL,
        )
        self.assertIsNotNone(restore)
        harness = r'''
#include <assert.h>
#include "XCAHeadlessPolicyV33.h"
typedef int BOOL;
#define YES 1
static int bound, timer, inflight, requests, resets, timerStarts;
static int durableCursor, readerCursor, queueRevision;
static int gH28ForceRead;
static unsigned gH28PostPushReads;
static double now, lastRead, retryAt;

static void XCAResetHeadlessReadV33(void) {
    ++resets;
    bound = 1;
    timer = 0;
    readerCursor = durableCursor;
    lastRead = 0;
}
static void XCAHeadlessReadInitialProbeV33(void) {
    assert(bound);
    timer = 1;
    ++timerStarts;
}
static void XCAH27Tick(void) {
    if (!bound || now < retryAt) return;
    if (XCAH27ReadDue(1, 1, 1, inflight, 1, gH28ForceRead,
                     lastRead, now)) {
        ++requests;
        inflight = 1;
        lastRead = now;
    }
}
''' + restore.group(0) + r'''

static void advance(double at) {
    now = at;
    if (timer) XCAH27Tick();
}
static void prepare(int isBound, int hasTimer) {
    bound = isBound; timer = hasTimer; inflight = 0;
    requests = resets = timerStarts = 0;
    durableCursor = 731; readerCursor = isBound ? 731 : 0;
    queueRevision = 19; now = 100; lastRead = retryAt = 0;
    gH28ForceRead = 0; gH28PostPushReads = 0;
}
int main(void) {
    // Foreground pause cleared the binding and timer. Resume preserves the
    // durable historical cursor and the execution queue, then keeps polling.
    prepare(0, 0);
    XCAH44RestoreReaderAndTick(bound, timer);
    assert(bound && timer && requests == 1 && resets == 1 && timerStarts == 1);
    assert(readerCursor == 731 && queueRevision == 19);
    inflight = 0;
    advance(100.2);
    assert(requests == 1);
    advance(109.999);
    assert(requests == 1);
    advance(110);
    assert(requests == 2);

    // Watchdog reset already rebound the reader, but the next retry is not
    // due. A timer must remain to issue that request after the backoff.
    prepare(1, 0);
    retryAt = 102;
    XCAH44RestoreReaderAndTick(bound, timer);
    assert(timer && requests == 0 && resets == 0 && timerStarts == 1);
    advance(101);
    assert(requests == 0);
    advance(102);
    assert(requests == 1 && readerCursor == 731 && queueRevision == 19);

    // Repeated resume while a request is live must not reset the cursor,
    // duplicate the timer, or start a concurrent read.
    prepare(1, 1);
    inflight = 1;
    XCAH44RestoreReaderAndTick(bound, timer);
    assert(requests == 0 && resets == 0 && timerStarts == 0);
    assert(readerCursor == 731 && queueRevision == 19);
    assert(gH28ForceRead && gH28PostPushReads == 1);
    inflight = 0;
    advance(101);
    assert(requests == 1);

    // Even a stale timer cannot substitute for restoring an absent binding.
    prepare(0, 1);
    XCAH44RestoreReaderAndTick(bound, timer);
    assert(bound && timer && requests == 1 && resets == 1 && timerStarts == 1);
    assert(readerCursor == 731 && queueRevision == 19);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "resume.c"
            binary = Path(directory) / "resume"
            path.write_text(harness, encoding="utf-8")
            subprocess.run(
                [compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I",
                 str(ROOT / "Sources"), str(path), "-lm", "-o", str(binary)],
                check=True, capture_output=True, text=True,
            )
            subprocess.run([str(binary)], check=True, capture_output=True, text=True)

    def test_resume_remains_foreground_and_account_gated(self):
        source = (ROOT / "Sources/XCAHeadlessReadV33.inc").read_text(encoding="utf-8")
        method = source.split("static void XCAHeadlessReadResumeV33(void) {", 1)[1]
        method = method.split("static void XCAHeadlessReadSetPayloadObserverV33", 1)[0]
        for guard in ("NSThread.isMainThread", "gRuntime.analyzing", "XCAH25Scenario()",
                      "UIApplicationStateActive", "gRuntime.runID.length",
                      "gRuntime.runAccountID.length", "isEqual:XCAAccountID()"):
            self.assertIn(guard, method)
        self.assertIn("XCAH44RestoreReaderAndTick(readerBound, gH27PollTimer.valid)", method)


if __name__ == "__main__":
    unittest.main()
