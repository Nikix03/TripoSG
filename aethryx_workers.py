"""Process ownership and cancellation for native Studio workers."""

import subprocess


def terminate_worker(process):
    """Terminate the Studio-owned process and descendants of a venv launcher."""
    if process.poll() is not None:
        return
    from psutil import AccessDenied, NoSuchProcess, Process

    try:
        root = Process(process.pid)
        descendants = root.children(recursive=True)
    except (AccessDenied, NoSuchProcess):
        descendants = []
    try:
        for child in reversed(descendants):
            try:
                child.terminate()
            except (AccessDenied, NoSuchProcess):
                continue
    finally:
        if process.poll() is None:
            process.terminate()


def run_worker_checked(command, *, timeout, **kwargs):
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kwargs) as process:
        try:
            output, error = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            terminate_worker(process)
            process.communicate()
            raise
        if process.returncode:
            raise subprocess.CalledProcessError(process.returncode, command, output, error)
        return output
