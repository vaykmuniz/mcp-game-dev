"""Workspace-wide exclusive lease for the image and audio CUDA pipelines."""
import fcntl
from pathlib import Path

LOCK = Path(__file__).resolve().parents[1] / ".pixel-workspace" / "inference-gpu.lock"


def acquire_gpu(*, wait):
    LOCK.parent.mkdir(exist_ok=True)
    lease = LOCK.open("a")
    try:
        fcntl.flock(lease, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lease.close()
        return None
    except BaseException:
        lease.close()
        raise
    return lease
