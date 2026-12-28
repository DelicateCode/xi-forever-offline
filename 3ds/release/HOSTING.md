# Forever XI • Hosting 3DS game data

## Run the rehearsal first

The included two ZIPs are generated patterns for the test server. **Never copy them to a player card.** They do not contain game data. This rehearsal uses only 127.0.0.1, creates an ephemeral certificate and stops its Caddy processes when it finishes.

Use Python 3.10 or newer, OpenSSL and Caddy on PATH. From the extracted handoff run the following commands. The last command works without any kit changes.

```sh
python -B verify.py
python -B -m unittest discover -s hosting -p 'test_*.py'
python -B hosting/rehearse_3ds.py --fixture test-only
```

After applying the patches, append `--game-dir /path/to/kit/3ds/game` to the last command for the native C replay. Use Visual Studio Developer PowerShell on Windows or a C compiler and OpenSSL development headers on Linux. Set TEMP and TMP to a simple writable path if the system uses special characters in temporary paths.

The two fixture archives use a deliberately small split limit of 550 KiB. They expand to six distinct blobs for seven SD paths. Both startup zone paths point to identical bytes. The rehearsal regenerates and compares the supplied files, checks the explicit test marker, runs Caddy's configuration validator, connects without a DNS hostname, verifies the public key, tests full and resumed responses, and switches the active index forward and back. The optional replay passes captured response bytes to the real installer and HTTP parser with temporary storage.

## How releases fit together

Android reads `gamefiles.json` from the latest regular release of [xi-forever-gamefiles](https://github.com/Hurami89/xi-forever-gamefiles/releases). Keep that slot for Android and PC. Use a separate **3DS prerelease** in the same repository. Each 3DS tag is immutable, with an independent `release.json`, `index.txt` and numbered ZIPs. Never overwrite a tag or append these assets to the Android release.

The Hub downloads and verifies those ZIPs once. Handhelds never need GitHub access or a GitHub credential. They read the current index and request individual uncompressed files by SHA-256 over a separate pinned HTTPS listener. No request is forwarded to the world or login services. The 3DS app uses the same IPv4 address and public key as the Hub. The example port is TCP 54101. Leave TCP 54100 and the existing Caddy web service unchanged.

The following steps are for a **future authorized release**. Run the scripts from `hosting` in the handoff or `3ds/release` in the patched kit. Examples below use Bash, Python 3.10+ and an authenticated GitHub CLI where needed. Use new directories outside the source tree. Stop on an error.

## Prepare distribution files

Use a dedicated, immutable 3DS-format publisher directory with only `xinet` and `xizone`. Check every file for distribution permission. Exclude private PC conversions, SD snapshots, settings, accounts, saves, executables and music. An Android ZIP cannot substitute for the 3DS tree. Review the intended zone and pack inventory separately. The startup checks cannot determine whether every desired area is present.

```bash
set -euo pipefail
build=30261204_0
tag="3ds-$build-r1"
stage=/srv/xifo-publisher/approved
out="/srv/xifo-publisher/$tag"
sha=$(python3 -B bundles_3ds.py pack --stage "$stage" --out "$out" --tag "$tag" --confirm-distribution-rights)
printf '%s  %s\n' "$sha" "$tag"
python3 -B github_3ds.py draft --source "$out" --tag "$tag" --manifest-sha256 "$sha"
```

The last command is offline. Preserve the printed digest in a trusted release record separate from the assets. A trusted manifest digest ties the tag to every byte in the index and bundles. The publisher allows up to 32,768 paths, an 8 MiB index, up to 998 ZIPs and 1,900 MiB per ZIP including headers. A single blob must fit in one ZIP. Identical contents share storage in a release. Allow disk space for the entire staged output plus a temporary snapshot during the draft upload.

## Draft and review

Only after release approval, append `--execute --confirm-distribution-rights` to the draft command. It checks the current Android release, prevents reusing an existing tag or draft, and requests a draft prerelease with `--latest=false`. A failed upload may leave a partial draft. Inspect it before taking further action. No script publishes the draft.

Before publishing the reviewed draft, confirm **prerelease** remains selected, **latest** is off and every listed hash matches the release record. Recheck the Android latest tag and `gamefiles.json` after publication. Never put a GitHub token on a console. The download step can run on the operator's workstation so the Hub needs no GitHub credential.

```bash
incoming="/srv/xifo-incoming/$tag"
python3 -B github_3ds.py fetch --tag "$tag" --out "$incoming" --manifest-sha256 "$sha"
# Add --execute to fetch the published prerelease into a new folder.
```

Transfer only the checked files to an inactive staging directory on the Hub. The original local output can also be used for a private rehearsal without creating a GitHub draft. Copy the trusted digest through the release record. Never derive it from an untrusted download.

## Stage a loopback listener on the Linux Hub

Set `tag`, `sha`, `incoming`, `pin` and `hub_server_dir` from the trusted release and Hub configuration. The last two are the exact `FOXI_3DS_PIN` and the directory that the running Hub uses for `login.cert` and `login.key`. Run under an authorized deployment account on the host. Use existing Caddy 2 with HTTP/1 support, OpenSSL, and systemd with LoadCredential and DynamicUser. Verify the chosen port is free and different from the Hub port.

```bash
set -euo pipefail
: "${tag:?}" "${sha:?}" "${incoming:?}" "${pin:?}" "${hub_server_dir:?}"
root=/srv/xifo-3ds-data
port=54101
candidate="/etc/xifo-3ds-data/$tag"
unit=xifo-3ds-data.service
install -d -m 0755 "$root" /etc/xifo-3ds-data
mkdir -m 0755 "$candidate"
python3 -B bundles_3ds.py ingest --source "$incoming" --root "$root" --tag "$tag" --manifest-sha256 "$sha"
python3 -B site_3ds.py --root "$root" --tag "$tag" --manifest-sha256 "$sha" --port "$port" --out "$candidate/local"
python3 -B service_3ds.py --server-dir "$hub_server_dir" --pin "$pin" --caddy "$(command -v caddy)" --out "$candidate/$unit"
systemd-analyze verify "$candidate/$unit"
```

The importer checks each digest before moving the completed directory into `releases/<tag>`. It leaves active selections untouched. The site generator rechecks the served bytes. Keep these directories immutable and readable by the isolated service. Reserve space for downloaded ZIPs, the expanded data and retained revisions. For updates, add `--retain "$old_tag=$old_sha"` when rendering to keep old hashes available. Repeat for additional retained revisions of the same build.

The generated unit uses a dedicated configuration, the existing public certificate and protected key supplied by systemd, a temporary service identity and a separate Caddy state directory. The site serves the index and digest routes only. The [Caddy global options](https://caddyserver.com/docs/caddyfile/options) disable its admin listener and automatic HTTPS management. [File selection](https://caddyserver.com/docs/caddyfile/directives/try_files) checks the current immutable directory first, then retained revisions. Keep key files on the Hub. Never put a private key or live certificate in the GitHub package.

For a first installation only, check the two destinations are unused. Review the generated files before starting the loopback test.

```bash
test ! -e "/etc/systemd/system/$unit"
test ! -e /etc/xifo-3ds-data/Caddyfile
install -m 0644 "$candidate/$unit" "/etc/systemd/system/$unit"
install -m 0644 "$candidate/local" /etc/xifo-3ds-data/Caddyfile
systemctl daemon-reload
systemctl start "$unit"
python3 -B probe_3ds.py --host 127.0.0.1 --port "$port" --pin "$pin" --build "${tag:4:10}"
```

The systemd pre-start check validates Caddy with the runtime credentials. Check its journal if it fails. Compare the active public key to the client configuration after certificate rotation. Restart this service after replacing a certificate. A changed public key requires a matching handheld build.

## Go live and roll back

1. For authorized production data, render a second candidate by repeating the site command with `--public --confirm-distribution-rights`, any retained tag options and `--out "$candidate/public"`. The supplied test fixture fails this step. Review the bind address and port. The listener serves anyone who can reach it.
2. Keep a copy of the known working Caddyfile. Install the reviewed candidate as a new file next to it and atomically rename it to `/etc/xifo-3ds-data/Caddyfile`. Restart **only** `xifo-3ds-data.service`. Repeat the loopback probe. For an update, test staging on an unused local port before switching and retain the previous revision.
3. After the listener passes, allow only the chosen data TCP port through the host and provider firewalls. Repeat the probe from outside the host using the release IPv4 address. Verify a full install on a backed-up test card and benchmark large downloads and many small files.
4. Set `FOXI_3DS_DATA_PORT` for an isolated 3DS review build after the endpoint works. Check the build version, certificate pin, a dropped connection, resume, recheck and normal login on New 3DS hardware. Enable a production build only after these pass.
5. For rollback, render the previous tag as active and retain the newer tag's hashes. Switch back and repeat both probes. For a first deployment failure, stop only the new service and close its data port. Keep the existing world online. Finish interrupted installations before disabling Wi-Fi in a new client build. Enable automatic service startup only after acceptance.

The exact service unit, public network path, real distribution assets and device still need on-host validation. The local rehearsal covers Windows Caddy and synthetic transfers.
