"""XI: Forever Offline hub: why is the armory slow? (2026-12-18: /armory/api/list 5-7 s, launcher syncs timed out)

Run on the hub:  python3 /root/hub_slow.py            (--quick: only how fast it answers)
Reads only. Prints how fast the armory answers (five times), how big its state files are, how busy the machine is, and
what every thread of the armory is doing at three moments (the service writes its stacks to the journal on SIGUSR1;
that does not stop or change it). No names, keys or character data are printed.
"""
import collections
import os
import re
import subprocess
import sys
import time
import urllib.request

DATA = "/var/lib/xifo-armory"


def sh(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception as e:
        return f"({e})"


def timed(path):
    start = time.time()
    try:
        with urllib.request.urlopen("http://127.0.0.1:54302" + path, timeout=30) as res:
            res.read()
            return f"{time.time() - start:.1f}s"
    except Exception as e:
        return f"FAILED {time.time() - start:.1f}s ({type(e).__name__})"


print("load:", sh("cat", "/proc/loadavg"), "| cpus:", os.cpu_count())
pid = sh("systemctl", "show", "-p", "MainPID", "--value", "xifo-armory")
print("armory pid", pid, "| started", sh("systemctl", "show", "-p", "ActiveEnterTimestamp", "--value", "xifo-armory"))
print("cpu% rss(kB) threads:", sh("ps", "-o", "%cpu=,rss=,nlwp=", "-p", pid))
print("health:", [timed("/armory/health") for _ in range(3)])
print("list:  ", [timed("/armory/api/list") for _ in range(5)])

if "--quick" in sys.argv:
    sys.exit(0)

sizes = []
for root, _dirs, files in os.walk(DATA):
    if os.path.basename(root) in ("icons", "market"):
        continue
    for name in files:
        if name.endswith(".json"):
            path = os.path.join(root, name)
            sizes.append((os.path.getsize(path), os.path.relpath(path, DATA), time.time() - os.path.getmtime(path)))
sizes.sort(reverse=True)
print("biggest state files (KB, name, seconds since written):")
for size, name, age in sizes[:8]:
    print(f"  {size // 1024:>7}  {name}  {age:.0f}s")
market = os.path.join(DATA, "market")
if os.path.isdir(market):
    all_sizes = [os.path.getsize(os.path.join(market, n)) for n in os.listdir(market)]
    print("market files:", len(all_sizes), "total", sum(all_sizes) // (1024 * 1024), "MB")

# what the threads are doing, three times
if pid.isdigit() and int(pid) > 0:
    for shot in range(3):
        since = time.strftime("%Y-%m-%d %H:%M:%S")
        os.kill(int(pid), 10)                       # SIGUSR1: faulthandler writes every thread's stack
        time.sleep(1.2)
        text = sh("journalctl", "-u", "xifo-armory", "--since", since, "-o", "cat", "--no-pager")
        threads, cur = [], None
        for line in text.splitlines():
            if line.startswith(("Thread ", "Current thread ")):
                cur = []
                threads.append(cur)
            elif cur is not None:
                m = re.match(r'\s*File "(.+?)", line (\d+) in (\S+)', line)
                if m and len(cur) < 4:
                    cur.append(f"{os.path.basename(m.group(1))}:{m.group(2)} {m.group(3)}")
        tops = collections.Counter(" < ".join(t[:3]) for t in threads if t)
        print(f"\nstacks #{shot + 1}: {len(threads)} threads")
        for top, n in tops.most_common(12):
            print(f"  {n:>3} x {top}")
        time.sleep(0.8)
