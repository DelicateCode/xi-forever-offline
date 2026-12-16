"""Build a developer-only XI on Anything kit, or run its per-addon harness.
No game data, account, guest keys, boot files or player saves are inputs to the packer.
"""
import argparse
import base64
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

import audit_addons as audit

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = "2da86cf81f9ae51a4909f313636a15cd1f41974b"
IOS = "platforms/ios/ios_main.c"
TLS = "host/signin/lsb_login.c"
CHECKED = {IOS: "ca01a1ba99ddf97da90a0db38371a80ba29b84c0c86773f41bf5e7dd5d808483",
           TLS: "5359a0430e4af5d3666dc9d61635f733b92c0dc2adcc166c36ebbcd410060e88"}


def public_hub(root):
    sys.path.insert(0, str(root))
    try:
        import launcher_coop
        worlds = launcher_coop.read_worlds((root / "worlds.json").read_text(encoding="utf-8-sig"))
    finally:
        sys.path.pop(0)
    hubs = [w["invite"] for w in worlds if w["official"] and w["name"] == "The Hub"]
    if len(hubs) != 1:
        raise ValueError("Expected one official Hub in the kit directory.")
    info = hubs[0]
    digest = base64.b64decode(info["pin"].removeprefix("SHA256:") + "=", validate=True)
    if len(digest) != 32 or not launcher_coop.valid_address(info["address"]):
        raise ValueError("Invalid public Hub profile.")
    return info["address"], digest


def replace_once(text, anchor, value):
    if text.count(anchor) != 1:
        raise ValueError("XI on Anything source changed. Review the adapter before building.")
    return text.replace(anchor, value)


def ios_patch(client, address, digest):
    """For a separate standalone iOS test build only. Keep the external checkout untouched."""
    if len(digest) != 32 or not re.fullmatch("[a-zA-Z0-9.-]+", address):
        raise ValueError("Invalid Hub address or pin.")
    patch = []
    for name, wanted in CHECKED.items():
        original = (client / name).read_text(encoding="utf-8")
        if hashlib.sha256(original.encode()).hexdigest() != wanted:
            raise ValueError(f"Expected {name} from {UPSTREAM}. Review any different client revision first.")
        if name == IOS:
            # Assign the sandbox path on device. Container IDs change on reinstall.
            start = original.index("\tif (!embedded) {\n\t\tsnprintf(path, sizeof path, \"%s/run.args\"")
            end = original.index("\tstatic char game[", start)
            edit = original[:start] + '''	if (embedded || n != 1) {
		fprintf(stderr, "XIFO requires a standalone start without extra arguments.\\n");
		return 2;
	}
	static char xifo[1100];
	snprintf(xifo, sizeof xifo, "%s/XIFO", docs);
	mkdir(xifo, 0700);
	args[n++] = "--data-dir";
	args[n++] = xifo;
	args[n++] = "--server";
	args[n++] = "''' + address + '''";
	args[n++] = "--loader-version";
	args[n++] = "3.0.0";
	args[n++] = "--trust";
	args[n++] = "off";
''' + original[end:]
            # Remove the unused reader too. Ignore run.args, including any stale saved credentials.
            a = edit.index("/* Documents/run.args:")
            b = edit.index("\n}", a) + 2
            edit = edit[:a] + "/* The standalone XIFO build uses the official Hub profile. */" + edit[b:]
        else:
            # The same login public key is expected for auth, data and lobby view.
            # A failed check goes through the TLS client's own cleanup before any application write.
            anchor = "\ttls_unlock();\n\tt->ready = 1;\n\treturn 1;\nfail:"
            guard = '''	{
		static const unsigned char xifo_pin[32] = { ''' + ", ".join(map(str, digest)) + ''' };
		const mbedtls_x509_crt *peer = mbedtls_ssl_get_peer_cert(&t->ssl);
		unsigned char hash[32];
		size_t length = 0;
		if (!peer || !peer->pk_raw.p || !peer->pk_raw.len ||
		    psa_hash_compute(PSA_ALG_SHA_256, peer->pk_raw.p, peer->pk_raw.len,
		                     hash, sizeof hash, &length) != PSA_SUCCESS ||
		    length != sizeof hash || memcmp(hash, xifo_pin, sizeof hash) != 0) {
			snprintf(err, errn, "XIFO Hub public key mismatch. Check for a newer kit.");
			goto fail;
		}
	}
'''
            edit = replace_once(original, anchor, guard + anchor)
            anchor = "\tint lobby_tls = version[0] >= 3;"
            edit = replace_once(edit, anchor, anchor + '''
	if (!lobby_tls) {
		snprintf(err, errn, "XIFO requires a TLS lobby.");
		return 0;
	}''')
        patch.extend(difflib.unified_diff(original.splitlines(True), edit.splitlines(True),
                                          "a/" + name, "b/" + name, n=3))
    return "".join(patch)


def payload(files):
    inventory = audit.inventory(files)
    if inventory["issues"]:
        raise ValueError(str(inventory["issues"]))
    entries, names, seen = {}, [], set()
    for key, row in inventory["components"].items():
        if not key.startswith(("kit/", "helper/")):
            continue
        name = row["name"]
        if not re.fullmatch("[A-Za-z0-9_-]+", name):
            raise ValueError("Unexpected add-on name.")
        prefix = row["source"] + "/"
        for path, data in files.items():
            if path.startswith(prefix) and (Path(path).suffix.lower() in (".lua", ".png", ".wav", ".mp3", ".ttf", ".bin")
                                            or path.endswith("/LuaGB-LICENSE.txt")):
                rel = path[len(prefix):]
                if set(rel.split("/")) & {"", ".", ".."} or "\\" in rel or ":" in rel:
                    raise ValueError("Unsafe release path.")
                dest = f"XIFO/ashita/addons/{name}/{rel}"
                if dest.casefold() in seen:
                    raise ValueError(f"Duplicate add-on file on an Apple filesystem: {dest}")
                seen.add(dest.casefold())
                entries[dest] = data
        if f"XIFO/ashita/addons/{name}/{name}.lua" not in entries:
            raise ValueError(f"No Lua entry point for {name}.")
        names.append(name)
    if not names:
        raise ValueError("No kit add-ons found.")
    return entries, names


def script(name):
    return f"load {name} ashita\nframes 8\nunload {name}\nframes 2\necho XIFO_DONE_{name}\n"


def smoke_ok(name, status, output):
    text = output.lower()
    return (status == 0 and f"addon: loaded {name.lower()} (ashita)" in text
            and re.search(r"addon: unloaded " + re.escape(name.lower()) + r"(?:\s|$)", text) is not None
            and f"XIFO_DONE_{name}" in output.splitlines()
            and not re.search(r"error:|native fault|crashed in native code|failed to load|kept failing|"
                              r"not found \(looked|unknown:|traceback", text))


def run_tests(entries, names, host, game, ashita, report):
    """Separate local processes against the player's own prepared client and test installation."""
    host, game, ashita = host.resolve(), game.resolve(), ashita.resolve()
    if not host.is_file() or not game.is_dir() or not (ashita / "addons" / "libs").is_dir():
        raise ValueError("Expected a host64 file, game folder, and Ashita test install with addons/libs.")
    results = {}
    env = {k: v for k, v in os.environ.items() if not k.startswith("FFXI_")}
    env.update(FFXI_ADDONS="1", FFXI_DISCORD="0")
    for name in names:
        with tempfile.TemporaryDirectory(prefix="xifo-xia-") as tmp:
            base = Path(tmp)
            for path, data in entries.items():
                dest = base / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
            data_dir = base / "XIFO"
            (data_dir / "USER").mkdir()
            for part in ("addons/libs", "resources"):
                if (ashita / part).is_dir():
                    shutil.copytree(ashita / part, data_dir / "ashita" / part)
            fixture = base / "probe.txt"
            fixture.write_text(script(name), encoding="utf-8")
            cmd = [str(host), "--game", str(game), "--data-dir", str(data_dir),
                   "--user-dir", str(data_dir / "USER"), "--addon-harness", str(fixture)]
            try:
                r = subprocess.run(cmd, cwd=host.parent, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   timeout=90, errors="replace", encoding="utf-8")
                ok = smoke_ok(name, r.returncode, r.stdout)
                results[name] = "load/frame/unload only" if ok else f"check output (exit {r.returncode})"
                if not ok:
                    print(r.stdout[-1600:], file=sys.stderr)
            except subprocess.TimeoutExpired:
                results[name] = "timeout"
            print(name, results[name])
    report.write_text(json.dumps({"hardware_gameplay_verified": False, "checks": results}, indent=2), "utf-8")
    return int(any(v != "load/frame/unload only" for v in results.values()))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--client", type=Path, help="Reviewed XI on Anything source checkout")
    parser.add_argument("--mac-manifest", action="store_true", help="Write the Mac Ashita checks without an iOS build")
    parser.add_argument("--out", type=Path, required=True, help="New developer zip, or JSON when running the harness")
    parser.add_argument("--host", type=Path)
    parser.add_argument("--game", type=Path)
    parser.add_argument("--ashita", type=Path)
    args = parser.parse_args(argv)
    if args.out.exists():
        parser.error("Pick a new output file.")
    entries, names = payload(audit.tracked(args.root))
    if args.mac_manifest:
        if args.host or args.client:
            parser.error("--mac-manifest must run separately from the native client tools.")
        manifest = dict(addons=names, runtime_tested=False,
                        files={path: hashlib.sha256(data).hexdigest() for path, data in entries.items()})
        with args.out.open("x", encoding="utf-8") as stream:
            json.dump(manifest, stream, indent=2, sort_keys=True)
        print(f"Mac manifest covers {len(names)} entries and {len(entries)} files.")
        return 0
    if args.host:
        if not args.game or not args.ashita:
            parser.error("--host also requires --game and --ashita")
        return run_tests(entries, names, args.host, args.game, args.ashita, args.out)
    if not args.client:
        parser.error("Packaging requires --client.")
    address, pin = public_hub(args.root)
    entries["standalone-ios.patch"] = ios_patch(args.client, address, pin).encode()
    entries["XI-on-Anything-LICENSE.txt"] = (args.client / "LICENSE").read_bytes()
    entries["XIFO-LICENSE.txt"] = (args.root / "LICENSE").read_bytes()
    entries["README.md"] = (args.root / "README-MACOS.md").read_bytes()
    for name in names:
        entries[f"harness/{name}.txt"] = script(name).encode()
    files = {path: hashlib.sha256(data).hexdigest() for path, data in entries.items()}
    entries["manifest.json"] = json.dumps(dict(upstream=UPSTREAM, addons=names,
            runtime_tested=False, files=files), indent=2, sort_keys=True).encode()
    with zipfile.ZipFile(args.out, "x", compression=zipfile.ZIP_DEFLATED) as z:
        for path, data in sorted(entries.items()):
            z.writestr(path, data)
    print(f"Prepared {len(names)} Lua probes. No game client or account is included.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
