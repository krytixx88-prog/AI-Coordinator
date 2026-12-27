"""Lightweight child-process and filesystem counters. Never persist argv or content."""
from collections import defaultdict
from functools import wraps
from pathlib import Path
import shutil
import subprocess
import threading
import time


class Measures:
    def __init__(self):
        self.lock = threading.Lock()
        self.data = defaultdict(lambda: [0, 0.0])

    def record(self, key, elapsed):
        with self.lock:
            row = self.data[key]
            row[0] += 1
            row[1] += round(elapsed, 6)

    def take(self):
        with self.lock:
            result = dict(self.data)
            self.data.clear()
            return result

    def install(self):
        # Keep Popen's identity (some tests replace it). Time until first observed exit.
        init, wait = subprocess.Popen.__init__, subprocess.Popen.wait
        clock = time.perf_counter
        owner = self

        @wraps(init)
        def start(proc, args, *a, **kw):
            t = clock()
            init(proc, args, *a, **kw)
            words = args if isinstance(args, (list, tuple)) else []
            name = Path(str(words[0])).stem.lower() if words else ''
            if name == 'git':
                sub = iter(words[1:])
                for word in sub:
                    if word in ('-c', '-C', '--git-dir', '--work-tree'):
                        next(sub, None)
                    elif not str(word).startswith('-'):
                        name += '.' + str(word)
                        break
            elif name.startswith('python'):
                name = 'pytest' if 'pytest' in words else 'python'
            elif name == 'wxc-exec' or 'mxc' in name:
                name = 'mxc'
            else:
                name = 'other'
            proc._suite_measure = (name, t)
            owner.record('spawn', clock() - t)

        @wraps(wait)
        def finish(proc, *a, **kw):
            result = wait(proc, *a, **kw)
            mark = vars(proc).pop('_suite_measure', None)
            if mark:
                owner.record(mark[0], clock() - mark[1])
            return result

        subprocess.Popen.__init__, subprocess.Popen.wait = start, finish

        def timed(module, attr, key):
            original = getattr(module, attr)
            local = threading.local()

            @wraps(original)
            def call(*args, **kwargs):
                if getattr(local, 'inside', False):
                    return original(*args, **kwargs)
                local.inside = True
                t = clock()
                try:
                    return original(*args, **kwargs)
                finally:
                    local.inside = False
                    owner.record(key, clock() - t)
            setattr(module, attr, call)

        for attr in ('copytree', 'rmtree', 'copyfile'):
            timed(shutil, attr, attr)
        import enclosure
        for attr in ('__enter__', 'close', '_copy', 'command'):
            timed(enclosure.Enclosure, attr, 'box.' + attr)
        import orchestrator
        timed(orchestrator, 'run_allowlisted_command', 'box.execute')

