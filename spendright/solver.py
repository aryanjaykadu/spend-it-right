"""Runs the optimiser in a helper process. HiGHS, the solver inside SciPy, once ran for minutes past its own time limit and froze the app.

Here a run that overstays is stopped with its process, and the caller gets no answer (x is None) instead of waiting for ever.
"""
import atexit, os, pickle, queue, subprocess, sys, threading
from pathlib import Path
from types import SimpleNamespace

GRACE = 3                       # seconds allowed beyond the solver's own limit
_lock, _now = threading.Lock(), {}


def _start():
    p = subprocess.Popen([sys.executable, "-m", "spendright.solver"], cwd=Path(__file__).resolve().parent.parent, stdin=subprocess.PIPE, stdout=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    q = queue.Queue()

    def read():
        try:
            while True: q.put(pickle.load(p.stdout))
        except Exception: q.put(None)               # the helper ended
    threading.Thread(target=read, daemon=True).start()
    if q.get(timeout=60) != "ready": raise OSError("the solver helper did not start")
    _now.update(p=p, q=q)


def stop():
    p = _now.pop("p", None); _now.clear()
    if p and p.poll() is None: p.kill()


atexit.register(stop)


def milp(c, **k):
    """Same arguments and answers as scipy.optimize.milp, but always back in time. late is True when the run had to be stopped."""
    with _lock:
        for again in (True, False):
            try:
                if "p" not in _now or _now["p"].poll() is not None: _start()
                pickle.dump((c, k), _now["p"].stdin, -1); _now["p"].stdin.flush()
                r = _now["q"].get(timeout=k["options"]["time_limit"] + GRACE)
            except queue.Empty:
                stop(); return SimpleNamespace(x=None, status=1, late=True)
            except OSError:
                r = None
            if r is not None: return SimpleNamespace(x=r[0], status=r[1], late=False)
            stop()                                  # the helper died: start a new one and try once more
        return SimpleNamespace(x=None, status=4, late=True)


def _serve():
    from scipy.optimize import milp as run
    out = os.fdopen(os.dup(1), "wb"); os.dup2(2, 1)          # anything the solver prints must not mix with the answers
    send = lambda x: (pickle.dump(x, out, -1), out.flush())
    send("ready")
    while True:
        try: c, k = pickle.load(sys.stdin.buffer)
        except EOFError: return
        r = run(c, **k); send((r.x, r.status))


if __name__ == "__main__":
    _serve()
