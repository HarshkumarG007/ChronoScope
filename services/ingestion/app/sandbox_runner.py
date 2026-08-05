"""Sandbox runner — wraps ingestion parsing inside an isolated subprocess.

In production, the ingestion service itself runs in a Docker container
with seccomp + no-network. This module provides an additional in-process
isolation layer for the parsing stage: parsing runs in a separate process
with resource limits, and any crash is caught without killing the service.
"""

import resource
import multiprocessing
import traceback
from typing import Any, Callable


def _worker(fn: Callable, args: tuple, result_queue: multiprocessing.Queue) -> None:
    """Worker process entry point.

    Sets resource limits, runs the function, and puts the result (or
    exception) into result_queue.

    Args:
        fn: Callable to run in the sandbox.
        args: Positional arguments for fn.
        result_queue: Queue to return results through.
    """
    try:
        # Limit virtual memory to 512 MB
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
        # Limit CPU time to 30 seconds
        resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
        result = fn(*args)
        result_queue.put(("ok", result))
    except Exception as exc:
        result_queue.put(("error", f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"))


def run_in_sandbox(
    fn: Callable,
    args: tuple = (),
    timeout_seconds: int = 60,
) -> Any:
    """Run a callable in an isolated subprocess with resource limits.

    Args:
        fn: The function to execute (must be picklable).
        args: Positional arguments for fn (must be picklable).
        timeout_seconds: Maximum wall-clock time before SIGKILL.

    Returns:
        Return value of fn(*args).

    Raises:
        TimeoutError: If execution exceeds timeout_seconds.
        RuntimeError: If the subprocess crashes or raises an exception.
    """
    ctx = multiprocessing.get_context("spawn")
    queue: multiprocessing.Queue = ctx.Queue()
    proc = ctx.Process(target=_worker, args=(fn, args, queue), daemon=True)
    proc.start()
    proc.join(timeout=timeout_seconds)

    if proc.is_alive():
        proc.kill()
        proc.join()
        raise TimeoutError(f"Sandbox execution exceeded {timeout_seconds}s limit.")

    if not queue.empty():
        status, payload = queue.get_nowait()
        if status == "ok":
            return payload
        raise RuntimeError(f"Sandbox execution failed:\n{payload}")

    raise RuntimeError(f"Sandbox process exited with code {proc.exitcode} and no result.")
