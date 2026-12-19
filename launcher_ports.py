"""Who holds a game server's port (2026-12-18, a Steam Deck tester: "xi_profile stopped unexpectedly ... bind: Address
already in use").

When a server stops on start because its port is taken, PLAY writes into logs/launcher.log which port it was and what
holds it: the program, its process number and the connection. On Linux and macOS the game ports (54001-54003, 54230,
54231, 51220, 51240) lie inside the range the system hands out to ordinary outgoing connections, so any program's
connection can sit on one of them for a while. Nothing is changed or stopped here: it only looks.

  Linux    /proc/net/{tcp,tcp6,udp,udp6} and /proc/<pid>/fd (no administrator rights; another user's program shows
           its user, not its name)
  Windows  netstat -ano, then tasklist for the program's name
  macOS    lsof
"""
import os
import re
import subprocess
import sys

IS_WINDOWS = os.name == "nt"
IS_MAC = sys.platform == "darwin"
NO_WINDOW = 0x08000000 if IS_WINDOWS else 0

# What each server listens on with the server's default settings (settings/default/network.lua): (protocol, port, what)
DEFAULT_PORTS = {
    "xi_connect": [("TCP", 54231, "login"), ("TCP", 54230, "lobby"), ("TCP", 54001, "lobby view")],
    "xi_world": [("TCP", 54003, "world messages (ZMQ)")],
    "xi_search": [("TCP", 54002, "search")],
    "xi_profile": [("TCP", 51220, "profile"), ("TCP", 51240, "chat (IRC)")],
    "xi_map": [("UDP", 54230, "game world")],
}
# (setting in settings/network.lua, server, protocol, what): a port the player's own settings moved
SETTINGS = [("LOGIN_AUTH_PORT", "xi_connect", "TCP", "login"), ("LOGIN_DATA_PORT", "xi_connect", "TCP", "lobby"),
            ("LOGIN_VIEW_PORT", "xi_connect", "TCP", "lobby view"), ("ZMQ_PORT", "xi_world", "TCP", "world messages (ZMQ)"),
            ("SEARCH_PORT", "xi_search", "TCP", "search"), ("PROFILE_PORT", "xi_profile", "TCP", "profile"),
            ("MAP_PORT", "xi_map", "UDP", "game world")]

BUSY_WORDS = ("address already in use", "only one usage of each socket address",
              "forbidden by its access permissions")

TCP_STATES = {"01": "ESTABLISHED", "02": "SYN_SENT", "03": "SYN_RECV", "04": "FIN_WAIT1", "05": "FIN_WAIT2",
              "06": "TIME_WAIT", "07": "CLOSE", "08": "CLOSE_WAIT", "09": "LAST_ACK", "0A": "LISTEN", "0B": "CLOSING"}


def server_ports(server_dir=""):
    """{server: [(protocol, port, what)]}: the defaults, with any port the server's own settings/network.lua sets."""
    ports = {name: list(items) for name, items in DEFAULT_PORTS.items()}
    try:
        with open(os.path.join(server_dir, "settings", "network.lua"), encoding="utf-8", errors="replace") as f:
            text = re.sub(r"--[^\n]*", "", f.read())
    except OSError:
        return ports
    for key, name, proto, what in SETTINGS:
        found = re.search(r"\b" + key + r"\s*=\s*(\d+)", text)
        if found and int(found.group(1)):
            ports[name] = [p for p in ports[name] if p[2] != what] + [(proto, int(found.group(1)), what)]
    return ports


def failed_server(text):
    """'xi_profile' from the launcher's "xi_profile stopped unexpectedly." when the reason is a busy port, else None."""
    low = str(text).lower()
    if not any(word in low for word in BUSY_WORDS):
        return None
    found = re.search(r"\b(xi_[a-z]+) stopped", str(text))
    return found.group(1) if found else None


# ----- Linux: /proc -----
def _hex_address(text):
    """'0100007F:C834' or a 32-digit IPv6 address with its port -> ('127.0.0.1', 51252)."""
    addr, port = text.split(":")
    raw = bytes.fromhex(addr)
    words = b"".join(raw[i:i + 4][::-1] for i in range(0, len(raw), 4))      # each 32-bit word is little-endian
    if len(words) == 4:
        host = ".".join(str(b) for b in words)
    elif words[:12] == b"\0" * 10 + b"\xff\xff":
        host = ".".join(str(b) for b in words[12:])                         # IPv4 seen through IPv6
    else:
        host = "[" + ":".join(words[i:i + 2].hex() for i in range(0, 16, 2)) + "]"
    return host, int(port, 16)


def parse_proc_net(text, proto, port):
    """Rows of one /proc/net/{tcp,udp}[6] file whose local port is `port`: dicts with local, remote, state, uid, inode."""
    rows = []
    for line in text.splitlines()[1:]:
        cols = line.split()
        if len(cols) < 10:
            continue
        try:
            local, remote = _hex_address(cols[1]), _hex_address(cols[2])
        except ValueError:
            continue
        if local[1] != port:
            continue
        state = TCP_STATES.get(cols[3].upper(), cols[3]) if proto == "TCP" else ""
        rows.append({"local": f"{local[0]}:{local[1]}", "remote": f"{remote[0]}:{remote[1]}", "state": state,
                     "uid": int(cols[7]) if cols[7].isdigit() else None, "inode": cols[9]})
    return rows


def _socket_owners(inodes, proc="/proc"):
    """{inode: (pid, program)} for the sockets of processes this user may look into."""
    owners, wanted = {}, {f"socket:[{i}]" for i in inodes if i and i != "0"}
    if not wanted:
        return owners
    try:
        pids = [n for n in os.listdir(proc) if n.isdigit()]
    except OSError:
        return owners
    for pid in pids:
        fd_dir = os.path.join(proc, pid, "fd")
        try:
            fds = os.listdir(fd_dir)
        except OSError:
            continue                                     # another user's process: not ours to look into
        for fd in fds:
            try:
                link = os.readlink(os.path.join(fd_dir, fd))
            except OSError:
                continue
            if link in wanted:
                try:
                    with open(os.path.join(proc, pid, "comm"), encoding="utf-8", errors="replace") as f:
                        name = f.read().strip()
                except OSError:
                    name = "?"
                owners[link[8:-1]] = (int(pid), name)
    return owners


def _user_name(uid):
    try:
        import pwd
        return pwd.getpwuid(uid).pw_name
    except Exception:
        return str(uid)


def holders_linux(proto, port, proc="/proc"):
    rows = []
    for name in (("tcp", "tcp6") if proto == "TCP" else ("udp", "udp6")):
        try:
            with open(os.path.join(proc, "net", name), encoding="ascii", errors="replace") as f:
                rows += parse_proc_net(f.read(), proto, port)
        except OSError:
            pass
    owners = _socket_owners([r["inode"] for r in rows], proc)
    for row in rows:
        pid, program = owners.get(row["inode"], (None, None))
        row["pid"], row["program"] = pid, program
        if program is None:
            if row["inode"] == "0":
                row["program"] = "no program (a connection that was just closed)"
            elif row["uid"] is not None:
                row["program"] = f"a program of the user '{_user_name(row['uid'])}' (not visible to the launcher)"
    return rows


# ----- Windows: netstat + tasklist -----
def _decode(raw):
    for codec in ("oem", "mbcs", "utf-8"):
        try:
            return raw.decode(codec, "replace")
        except LookupError:
            continue
    return raw.decode("latin-1", "replace")


def parse_netstat(text, proto, port):
    """Rows of `netstat -ano` whose local port is `port`."""
    rows = []
    for line in text.splitlines():
        cols = line.split()
        if len(cols) < 4 or cols[0].upper() != proto:
            continue
        local, remote = cols[1], cols[2]
        if not local.rsplit(":", 1)[-1] == str(port):
            continue
        state = cols[3] if proto == "TCP" and len(cols) >= 5 else ""
        pid = cols[-1] if cols[-1].isdigit() else None
        rows.append({"local": local, "remote": remote, "state": state, "pid": int(pid) if pid else None,
                     "program": None})
    return rows


def parse_tasklist(text):
    """The program's name from `tasklist /FO CSV /NH`'s answer, or None."""
    found = re.match(r'\s*"([^"]+)","(\d+)"', text)
    return found.group(1) if found else None


def _run(cmd, timeout=10):
    done = subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=NO_WINDOW)
    return _decode(done.stdout)


def holders_windows(proto, port, run=_run):
    rows = parse_netstat(run(["netstat", "-ano", "-p", proto]) + "\n" + run(["netstat", "-ano", "-p", proto + "v6"]),
                         proto, port)
    names = {}
    for row in rows:
        pid = row["pid"]
        if pid is None:
            continue
        if pid == 0:
            row["program"] = "no program (a connection that was just closed)"
            continue
        if pid not in names:
            names[pid] = parse_tasklist(run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"])) or "?"
        row["program"] = names[pid]
    return rows


# ----- macOS: lsof -----
def parse_lsof(text):
    rows = []
    for line in text.splitlines()[1:]:
        cols = line.split()
        if len(cols) < 9:
            continue
        name = " ".join(cols[8:])
        state = name[name.find("(") + 1:name.find(")")] if "(" in name else ""
        local, _, remote = name.split(" ")[0].partition("->")
        rows.append({"local": local, "remote": remote, "state": state,
                     "pid": int(cols[1]) if cols[1].isdigit() else None, "program": cols[0]})
    return rows


def holders_mac(proto, port, run=_run):
    return parse_lsof(run(["lsof", "-nP", f"-i{proto}:{port}"]))


def holders(proto, port):
    """Every socket of this computer on that local port, as dicts (local, remote, state, pid, program)."""
    if IS_WINDOWS:
        return holders_windows(proto, port)
    if IS_MAC:
        return holders_mac(proto, port)
    return holders_linux(proto, port)


def describe(row):
    who = row.get("program") or "?"
    if row.get("pid"):
        who += f" (PID {row['pid']})"
    what = row["local"]
    if row.get("remote") and not (row["remote"].endswith(":0") or row["remote"].startswith("*")):   # (none: listening)
        what += " -> " + row["remote"]
    if row.get("state"):
        what += f" ({row['state']})"
    return f"{who}: {what}"


def busy_report(text, server_dir="", find=holders):
    """Lines for launcher.log when `text` (the launcher's error) says a server's port was taken: each of that server's
    ports, and what holds it now. [] for any other error. Never raises."""
    try:
        name = failed_server(text)
        if not name:
            return []
        lines = [f"Ports of {name} (it could not open one of them):"]
        for proto, port, what in server_ports(server_dir).get(name, []):
            try:
                rows = find(proto, port)
            except Exception as e:
                lines.append(f"  {proto} {port} ({what}): could not be looked at ({type(e).__name__}: {e})")
                continue
            if not rows:
                lines.append(f"  {proto} {port} ({what}): free now (what held it has let it go)")
                continue
            lines.append(f"  {proto} {port} ({what}): held by")
            lines += ["    " + describe(row) for row in rows]
        return lines
    except Exception as e:
        return [f"Could not look at the ports ({type(e).__name__}: {e})."]


# ----- (2026-12-18, Hurami: xi_connect "bind: ... forbidden by its access permissions", port 54001 held by another
# program) keeping the game's ports out of the range the system lends to other programs' outgoing connections -----
# Windows lends ports 49152-65535 by default, so a browser's, Discord's or any app's connection can sit on 54001,
# 54002, 54003, 54230 or 54231 when PLAY is pressed. Moving that range to 55000-65535 (Windows' own netsh setting,
# kept across restarts) leaves the game's ports to the servers. Linux lends 32768-60999; the kernel's
# ip_local_reserved_ports keeps ports out of it.
SAFE_START, SAFE_COUNT = 55000, 10536            # 55000-65535
RANGES = (("ipv4", "tcp"), ("ipv4", "udp"), ("ipv6", "tcp"), ("ipv6", "udp"))


def game_ports(server_dir=""):
    """{(protocol, port)} every server listens on."""
    return {(proto, port) for items in server_ports(server_dir).values() for proto, port, _ in items}


def parse_dynamicport(text):
    """(start, count) from `netsh int ipv4 show dynamicport tcp`, or None. Only the numbers are read: the words around
    them are in Windows' own language."""
    numbers = re.findall(r":\s*(\d+)", text or "")
    return (int(numbers[0]), int(numbers[1])) if len(numbers) >= 2 else None


def lent_game_ports(server_dir="", run=_run):
    """Windows: [(ip, proto, start, count, [ports])] for each lending range that covers one of the game's ports.
    [] elsewhere, when all is well, or when netsh cannot be asked."""
    if not IS_WINDOWS and run is _run:
        return []
    wanted = game_ports(server_dir)
    found = []
    for ip, proto in RANGES:
        try:
            span = parse_dynamicport(run(["netsh", "int", ip, "show", "dynamicport", proto]))
        except Exception:
            span = None
        if not span:
            continue
        start, count = span
        inside = sorted(port for p, port in wanted if p.lower() == proto and start <= port < start + count)
        if inside:
            found.append((ip, proto, start, count, inside))
    return found


def range_fix_lines():
    """The netsh lines that move the lending range above the game's ports (for an administrator PowerShell)."""
    return [f"netsh int {ip} set dynamicport {proto} start={SAFE_START} num={SAFE_COUNT}" for ip, proto in RANGES]


def linux_fix_line(server_dir=""):
    ports = sorted({port for _, port in game_ports(server_dir)})
    return "sudo sysctl -w net.ipv4.ip_local_reserved_ports=" + ",".join(str(p) for p in ports)


def apply_range_fix(server_dir="", run=_run, elevate=None):
    """Windows: runs the netsh lines as administrator (Windows asks the player first), then looks again. True when no
    range covers a game port any more."""
    if elevate is None:
        def elevate(lines):
            joined = " & ".join(lines)
            ps = ("Start-Process -FilePath cmd.exe -Verb RunAs -Wait -WindowStyle Hidden "
                  f"-ArgumentList '/c {joined}'")
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                           capture_output=True, timeout=180, creationflags=NO_WINDOW)
    try:
        elevate(range_fix_lines())
    except Exception:
        pass
    return not lent_game_ports(server_dir, run=run)


def box_hint(text, server_dir="", find=holders):
    """A few lines for the error box when a server could not open its port: which program holds it now (not one of
    the game's own servers). '' for any other error."""
    try:
        name = failed_server(text)
        if not name:
            return ""
        lines = []
        for proto, port, what in server_ports(server_dir).get(name, []):
            for row in find(proto, port):
                program = (row.get("program") or "").lower()
                if program.startswith("xi_") or not row.get("pid"):
                    continue
                lines.append(f"Port {port} ({what}) is held by {describe(row)}")
        if not lines:
            return ""
        return ("\n\n" + "\n".join(lines[:4]) + "\n\nThat is another program's connection that the system happened to "
                "give one of the game's ports. Closing that program (or waiting a minute) frees it.")
    except Exception:
        return ""
