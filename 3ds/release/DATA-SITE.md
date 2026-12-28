# Optional 3DS download site

Leave `FOXI_3DS_DATA_PORT` unset and omit the listener until an approved
site is ready. Use the existing Hub address and certificate public key.
Choose a separate TLS port for static content and set the same port in
the client build. This endpoint serves anyone who knows the URL.

Use a frozen, publisher-controlled tree of reviewed, distributable
3DS-format files. Never use a live card, player conversion, save folder
or retail installation. Exclude audio, including music, and personal
files. The filename check cannot detect disguised content or establish
rights. Review each asset before confirming permission to distribute.

## Generate metadata

Prepare only `xinet/` and `xizone/` at the staging root. Use a new,
separate output directory for each revision. The example assumes an
approved revision named r1 already exists.

```sh
python3 -B 3ds/release/pack_catalog.py \
  --stage /srv/3ds/packs/r1 --out /srv/3ds/metadata/r1 \
  --build 30261204_0 --confirm-distribution-rights
python3 -B -m unittest discover -s 3ds/release -p test_pack_catalog.py
```

The command writes only `index.txt` and `files.map`. Keep the underlying
files immutable. The index counts both zone 235 destinations. The map
serves one existing file per distinct digest.

## Nginx example

Place the maps in the `http` context. Allow buckets for 64-character
hashes and update any existing map size directives in place. Use a dedicated server on the
chosen port with the Hub's existing TLS configuration. The example
uses 54101. The server must reject unlisted paths.

```nginx
map_hash_bucket_size 128;
map_hash_max_size 65536;

map $uri $xifo_digest {
    default "";
    "~^/3ds/files/([0-9a-f]{64})$" $1;
}
map $xifo_digest $xifo_r1 {
    default "";
    include /srv/3ds/metadata/r1/files.map;
}

server {
    listen 54101 ssl;
    # Supply the site's Hub TLS certificate configuration here.
    server_name _;
    gzip off;
    max_ranges 1;
    disable_symlinks on;
    types { }
    default_type application/octet-stream;
    location = /3ds/30261204_0/index.txt {
        alias /srv/3ds/metadata/r1/index.txt;
        add_header Cache-Control "no-store";
    }
    location ^~ /3ds/files/ {
        if ($xifo_r1 = "") { return 404; }
        root /srv/3ds/packs/r1;
        try_files $xifo_r1 =404;
    }
    location / { return 404; }
}
```

For concurrent revisions give each map a separate variable and include.
Never concatenate multiple maps. Select the root and filename together,
preferring the latest matching hash. For r2 plus r1, define
`$xifo_r2` like `$xifo_r1`, then add these maps and replace the three
directives inside the files location.

```nginx
map $xifo_r2 $xifo_root { default /srv/3ds/packs/r2; "" /srv/3ds/packs/r1; }
map $xifo_r2 $xifo_file { default $xifo_r2; "" $xifo_r1; }

# Inside location ^~ /3ds/files/
if ($xifo_file = "") { return 404; }
root $xifo_root;
try_files $xifo_file =404;
```

Point each build URL at one current index. Retain earlier immutable
trees for resumed transfers. Validate with `nginx -t` before deployment.
Check that a full GET returns 200 with Content-Length, a single
`Range: bytes=1-` returns 206 with the matching Content-Range and length,
and an unknown digest returns 404. Disable compression and redirects
on this listener. Roll back by restoring the previous map and index
together. This example has not been deployed or tested on a live host.
