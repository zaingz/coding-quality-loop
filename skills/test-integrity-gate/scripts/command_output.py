"""Drain test output without retaining complete logs or extending the deadline."""

from __future__ import annotations

import os
import signal
import subprocess
import threading
import time
from concurrent.futures import Future, TimeoutError as ReadTimeout


def _reader(stream, read):
    result = Future()

    def drain():
        try:
            with stream:
                value = read(stream)
        except BaseException as exc:
            result.set_exception(exc)
        else:
            result.set_result(value)

    # An independently detached process can retain a pipe even after the
    # test group is gone. Never join a stuck reader on timeout or shutdown.
    threading.Thread(target=drain, daemon=True).start()
    return result


def capture(command, cwd, timeout, read, *, env=None, merge=False):
    """Return (exit code, stdout result, stderr result). A timeout gives three Nones."""
    proc = subprocess.Popen(
        command, cwd=cwd, env=env, shell=True, text=True, errors="replace",
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT if merge else subprocess.PIPE,
        start_new_session=os.name == "posix",
    )
    # Readers own the streams. Closing one here can block on a pending read.
    deadline = time.monotonic() + timeout
    code = None
    try:
        out = _reader(proc.stdout, read)
        err = _reader(proc.stderr, read) if not merge else None
        stdout = out.result(timeout=deadline - time.monotonic())
        stderr = err.result(timeout=deadline - time.monotonic()) if err else None
        code = proc.wait(timeout=deadline - time.monotonic())
        return code, stdout, stderr
    except (ReadTimeout, subprocess.TimeoutExpired):
        return None, None, None
    finally:
        if code is None:
            # Stop the test behind the shell on timeout or interruption.
            if os.name == "posix":
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    proc.kill()
            else:
                proc.kill()
            proc.wait()
