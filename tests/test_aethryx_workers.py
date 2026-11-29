import subprocess
import sys
import unittest

import psutil

from aethryx_workers import run_worker_checked, terminate_worker


class WorkerCancellationTests(unittest.TestCase):
    def test_terminates_real_worker_descendant(self):
        child_code = "import os,time; print(os.getpid(),flush=True);time.sleep(30)"
        parent_code = ("import subprocess,sys; subprocess.run([sys.executable,'-c',"
                       + repr(child_code) + "])")
        with subprocess.Popen([sys.executable, "-u", "-c", parent_code], stdout=subprocess.PIPE,
                              text=True) as worker:
            child = psutil.Process(int(worker.stdout.readline()))
            try:
                terminate_worker(worker)
                worker.wait(timeout=5)
                try:
                    child.wait(timeout=5)
                except psutil.NoSuchProcess:
                    pass
                self.assertFalse(child.is_running())
            finally:
                if child.is_running():
                    child.kill()

    def test_timeout_is_reported(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            run_worker_checked([sys.executable, "-c", "import time; time.sleep(5)"], timeout=.2)
