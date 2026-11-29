"""Control-host disk policy shared by scheduled maintenance, doctor and admission.

The configured data directory identifies the filesystem doctor measures. A maintenance run
expires unused build cache after seven days; doctor raises a finding below 10 GiB free, and
below the same floor on the workspaces filesystem no `code` card is claimed and no checkpoint runs.
"""

from pathlib import Path

BUILD_CACHE_MAX_AGE_HOURS = 7 * 24
ROOT_FREE_MIN_BYTES = 10 * 1024**3
GIB = 1024**3


def workspaces_admission_refusal(data_dir: Path) -> str | None:
    """Why work may not start for lack of space under `<data_dir>/workspaces`, or None when it may.

    Whole GiB keep the reason stable across ticks, so a Ready card's skip streak can mature.
    """
    # ummanu.status imports this package at module level.
    from ummanu.status import disk_free_bytes

    free = disk_free_bytes(Path(data_dir) / "workspaces")
    if free is None:
        return "free space on the workspaces filesystem is unknown"
    if free < ROOT_FREE_MIN_BYTES:
        return (
            f"workspaces filesystem has {free // GIB} GiB free, "
            f"below the {ROOT_FREE_MIN_BYTES // GIB} GiB admission minimum"
        )
    return None
