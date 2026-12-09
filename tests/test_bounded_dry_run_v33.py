from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class BoundedDryRunV33Tests(unittest.TestCase):
    def run_c(self, body):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("C compiler required")
        harness = '#include <assert.h>\n#include "XCABoundedDryRunPolicyV33.h"\nint main(void) {\n' + body + '\nreturn 0;\n}\n'
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "dry_run.c"
            binary = Path(directory) / "dry_run"
            source.write_text(harness, encoding="ascii")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I",
                            str(ROOT / "Sources"), str(source), "-lm", "-o", str(binary)],
                           check=True, capture_output=True)
            subprocess.run([str(binary)], check=True, capture_output=True)

    def test_limit_is_integer_one_to_twenty(self):
        self.run_c('''
            assert(XCAV33DryRunLimitValid(1, 0));
            assert(XCAV33DryRunLimitValid(20, 0));
            assert(!XCAV33DryRunLimitValid(0, 0));
            assert(!XCAV33DryRunLimitValid(21, 0));
            assert(!XCAV33DryRunLimitValid(1.5, 0));
            assert(!XCAV33DryRunLimitValid(1, 1));
            assert(!XCAV33DryRunLimitValid(NAN, 0));
            assert(!XCAV33DryRunLimitValid(INFINITY, 0));
        ''')

    def test_one_then_one_starts_second_while_first_active(self):
        self.run_c('''
            size_t active = 0, limit = 5;
            assert(XCAV33DryRunAvailableSlots(active, limit, 1) == 5);
            active++;
            assert(XCAV33DryRunAvailableSlots(active, limit, 1) == 4);
            active++;
            assert(active == 2);
            assert(XCAV33DryRunAvailableSlots(active, limit, 0) == 0);
        ''')

    def test_ten_with_limit_five_fills_slots_in_fifo_order(self):
        self.run_c('''
            size_t active = 0, next = 0, finished = 0, started[10];
            while (XCAV33DryRunAvailableSlots(active, 5, 1) && next < 10) {
                started[next] = next;
                next++; active++;
            }
            assert(next == 5 && active == 5);
            for (size_t index = 0; index < 5; index++) assert(started[index] == index);
            active--; finished++;
            while (XCAV33DryRunAvailableSlots(active, 5, 1) && next < 10) {
                started[next] = next;
                next++; active++;
            }
            assert(next == 6 && active == 5 && finished == 1);
            while (finished < 10) {
                active--; finished++;
                if (next < 10 && XCAV33DryRunAvailableSlots(active, 5, 1)) {
                    started[next] = next;
                    next++; active++;
                }
                assert(active <= 5);
            }
            assert(next == 10 && active == 0);
            for (size_t index = 0; index < 10; index++) assert(started[index] == index);
        ''')

    def test_simulated_failure_stops_remaining_stages(self):
        self.run_c('''
            XCAV33DryRunStage stage = XCAV33DryRunQueued;
            stage = XCAV33DryRunNextStage(stage, 0);
            assert(stage == XCAV33DryRunFollow);
            stage = XCAV33DryRunNextStage(stage, 1);
            assert(stage == XCAV33DryRunFailed);
            assert(XCAV33DryRunNextStage(stage, 0) == XCAV33DryRunFailed);
            stage = XCAV33DryRunQueued;
            for (int index = 0; index < 5; index++) stage = XCAV33DryRunNextStage(stage, 0);
            assert(stage == XCAV33DryRunCompleted);
        ''')

    def test_only_committed_eligible_current_account_root_candidates(self):
        self.run_c('''
            assert(XCAV33DryRunCandidateAllowed(1,1,1,1,1,1,1,0,0));
            assert(!XCAV33DryRunCandidateAllowed(0,1,1,1,1,1,1,0,0));
            assert(!XCAV33DryRunCandidateAllowed(1,0,1,1,1,1,1,0,0));
            assert(!XCAV33DryRunCandidateAllowed(1,1,0,1,1,1,1,0,0));
            assert(!XCAV33DryRunCandidateAllowed(1,1,1,0,1,1,1,0,0));
            assert(!XCAV33DryRunCandidateAllowed(1,1,1,1,0,1,1,0,0));
            assert(!XCAV33DryRunCandidateAllowed(1,1,1,1,1,0,1,0,0));
            assert(!XCAV33DryRunCandidateAllowed(1,1,1,1,1,1,0,0,0));
            assert(!XCAV33DryRunCandidateAllowed(1,1,1,1,1,1,1,1,0));
            assert(!XCAV33DryRunCandidateAllowed(1,1,1,1,1,1,1,0,1));
        ''')

    def test_queue_is_explicitly_simulation_and_never_calls_native_actions(self):
        source = (ROOT / "Sources" / "XCADryRunQueueV33.m").read_text(encoding="utf-8")
        self.assertIn('@"execution_rehearsal_no_send_v33"', source)
        self.assertIn('@"actionsInvoked":@NO', source)
        self.assertIn('@"queueStatePersisted":@NO', source)
        self.assertIn('@"networkResultObserved":@NO', source)
        self.assertIn('@"rehearsal_capacity_full_durable_candidate_unchanged"', source)
        self.assertIn('@"same_user_already_in_rehearsal"', source)
        self.assertIn('@"missing_template"', source)
        self.assertNotIn('objc_msgSend', source)
        self.assertNotIn('XCANativeActions', source)
        self.assertNotIn('NSURLSession', source)
        self.assertNotIn('XCAStore', source)


if __name__ == "__main__":
    unittest.main()
