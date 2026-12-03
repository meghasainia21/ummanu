"""A head held on its CLI's login screen since launch, as the provider-failure reader sees it."""

from __future__ import annotations

import json
import time
import unittest
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from unittest import mock

from ummanu.runtime.head.local_pty import protocol

LOGIN_SCREEN = (
    " ▐▛███▜▌   Claude Code",
    "",
    "  Login expired · Please run /login",
    "",
    "> ",
)


def hold_on_login_screen(
    test: unittest.TestCase,
    root: Path,
    run_id: str,
    *,
    lines: Sequence[str] = LOGIN_SCREEN,
    settled: bool = True,
) -> None:
    """Give `run_id` a supervisor journal with no turn and a screen showing `lines`.

    Only the screen read is substituted, since it needs a live supervisor socket; every other run's
    screen answers unavailable, as a run with no supervisor does.
    """
    journal = protocol.run_dir_for(root, run_id) / protocol.JOURNAL_NAME
    journal.parent.mkdir(parents=True, exist_ok=True)
    started = {"schema_version": 1, "seq": 1, "run_id": run_id, "kind": "run.started", "at": time.time()}
    journal.write_text(json.dumps(started) + "\n", encoding="utf-8")

    def screen(_root: Any, wanted: str, *, timeout: float) -> dict[str, Any]:
        if wanted != run_id:
            return {"state": "unavailable", "reason": "no supervisor answers for this run"}
        return {"state": "observed", "run_id": run_id, "lines": list(lines), "settled": settled}

    patcher = mock.patch("ummanu.runtime.local_pty_head.head_run_screen_lines", side_effect=screen)
    patcher.start()
    test.addCleanup(patcher.stop)
