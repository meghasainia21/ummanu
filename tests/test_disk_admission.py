"""The claim pass holds Ready `code` cards while the workspaces filesystem is short of space."""

from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, mock

from ummanu.dispatch import production
from ummanu.infra.host_space_policy import ROOT_FREE_MIN_BYTES

CODE = {"ref": "alpha-1", "type": "code", "project": "alpha"}
RESEARCH = {"ref": "alpha-2", "type": "research", "project": "alpha"}


class DiskAdmissionClaimTests(TestCase):
    def claim_pass(self, free, *ready):
        runtime = SimpleNamespace(
            data_dir=Path("data"), catalog=SimpleNamespace(code_concurrency=lambda project: 1)
        )
        with (
            mock.patch.object(production, "_production_tasks",
                              side_effect=lambda _runtime, states: list(ready) if states == {"ready"} else []),
            mock.patch.object(production, "pending_wait_blockers", return_value=[]),
            mock.patch.object(production, "claim_ready_task",
                              side_effect=lambda _runtime, task, *_, **__: {"status": "ok", "ref": task["ref"]}) as claim,
            mock.patch("ummanu.status.disk_free_bytes", return_value=free) as probe,
        ):
            result = production._production_claim_ready(runtime, {}, {})
        return result, [call.args[1]["ref"] for call in claim.call_args_list], probe

    def test_low_space_holds_code_card_with_free_and_threshold_in_reason(self):
        result, claimed, probe = self.claim_pass(ROOT_FREE_MIN_BYTES - 1, CODE)
        self.assertEqual(claimed, [])
        self.assertEqual(result["status"], "skipped")
        self.assertEqual(result["skipped_ready"], [{
            "ref": "alpha-1",
            "reason": "workspaces filesystem has 9 GiB free, below the 10 GiB admission minimum",
        }])
        probe.assert_called_once_with(Path("data") / "workspaces")

    def test_unknown_space_holds_code_card(self):
        result, claimed, _ = self.claim_pass(None, CODE)
        self.assertEqual(claimed, [])
        self.assertEqual(result["skipped_ready"], [{
            "ref": "alpha-1", "reason": "free space on the workspaces filesystem is unknown",
        }])

    def test_low_space_still_claims_a_non_code_card(self):
        result, claimed, _ = self.claim_pass(0, CODE, RESEARCH)
        self.assertEqual(claimed, ["alpha-2"])
        self.assertEqual([skip["ref"] for skip in result["skipped_ready"]], ["alpha-1"])

    def test_space_at_threshold_claims_code_card(self):
        result, claimed, _ = self.claim_pass(ROOT_FREE_MIN_BYTES, CODE)
        self.assertEqual(claimed, ["alpha-1"])
        self.assertNotIn("skipped_ready", result)
