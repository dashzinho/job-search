"""All the tests, side by side: python tests/run.py [--real-pace] [-j 5]

Each browser test runs in a process of its own (its own data folder, its own browser); the rest go file by file.
Forms are filled at a tenth of a person's pace; --real-pace fills them as the app does.
"""
import argparse, concurrent.futures, os, re, subprocess, sys, time, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def units():
    """what unittest itself finds, as groups of names"""
    def each(suite):
        for t in suite:
            yield from each(t) if isinstance(t, unittest.TestSuite) else [t.id()]
    files = {}
    for name in each(unittest.TestLoader().discover(HERE)):
        module, cls, _ = name.rsplit(".", 2)
        files.setdefault(name if cls == "Browser" else module, []).append(name)
    return list(files.values())


def run(names, env):
    began = time.time()
    r = subprocess.run([sys.executable, "-m", "unittest", *names], cwd=HERE, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    ran = re.search(r"^Ran (\d+) tests?", r.stderr, re.M)
    return names, r.returncode, int(ran[1]) if ran else 0, time.time() - began, r.stderr


def main():
    a = argparse.ArgumentParser()
    a.add_argument("-j", type=int, default=min(5, os.cpu_count() or 2))
    a.add_argument("--real-pace", action="store_true")
    a = a.parse_args()
    env = {k: v for k, v in os.environ.items() if k not in ("JOBS_HOME", "JOBS_PACE")}      # each process makes its own empty data folder
    env.update(JOBS_STRICT="1", PYTHONUTF8="1", **({} if a.real_pace else {"JOBS_PACE": "0.1"}))
    began, total, bad = time.time(), 0, 0
    todo = sorted(units(), key=lambda u: ".Browser." not in u[0])          # the slow ones first
    with concurrent.futures.ThreadPoolExecutor(a.j) as pool:
        for names, code, ran, took, err in pool.map(lambda u: run(u, env), todo):
            total += ran
            if code or not ran:
                bad += 1
                print(f"FAILED {' '.join(names)}\n{err}")
            elif took > 10:
                print(f"{took:5.1f}s {names[0]}")
    found = sum(map(len, todo))
    if total != found:
        bad += 1
        print(f"{found} tests were found and {total} ran")
    print(f"{total} tests, {bad} group(s) failed, {time.time() - began:.0f}s")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
