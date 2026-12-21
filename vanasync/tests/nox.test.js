import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { activeQueue, albumLine, albumView, offerNewAlbums, queueOf, radioPool, remapReplaced,
  settings, shuffleRound } from "../app/core.js";

const catalog = JSON.parse(readFileSync(new URL("../catalog.json", import.meta.url), "utf8"));
const albums = catalog.sets.filter(s => s.id === "A006");
const album = albums[0];
const ids = album.tracks.map(t => t.id);
const theme = catalog.replacements.find(r => r.launcher === "01_hello_forever");
const legacy = "a".repeat(32);

function fixture() {
  const tracks = { [legacy]: { set: "L001", role: "listening", group: "album", origin: "launcher",
    unavailable: true, replacedBy: theme.by } };
  for (const t of [...album.tracks].reverse())
    tracks[t.id] = { ...t, origin: "bundled", group: album.group, set: album.id, role: "listening" };
  return { tracks, sets: albums };
}

test("NOX has one album and three released tracks in numeric order, with no empty rows", () => {
  const lib = fixture();
  assert.equal(albums.length, 1);
  assert.equal(theme.by, ids[0]);
  assert.equal(new Set(ids).size, 3);
  assert.deepEqual(albumView(album, lib).main, ids);
  assert.deepEqual(albumView(album, lib).upcoming, []);
  assert.equal(albumView(album, lib).progress, "3 of 8 tracks available");
  assert.deepEqual(queueOf({ active: "set:A006" }, lib), ids);
  assert.ok(albumLine(ids[2], lib).startsWith(album.name));
  assert.equal(album.tracks[2].title, "LINK//HEART");
});

test("NOX joins Radio once, respects opt-outs across a reload and uses normal shuffle", () => {
  const lib = fixture();
  const prefs = settings({ radio: ["L001"], radioKnown: ["A005"] });
  const mode = prefs.listen;
  assert.ok(offerNewAlbums(prefs, lib));
  assert.equal(prefs.listen, mode);
  assert.deepEqual(radioPool(prefs, lib), [...ids].sort());
  const round = shuffleRound(radioPool(prefs, lib), ids[0], () => 0.95);
  assert.notEqual(round[0], ids[0]);
  assert.deepEqual(round.sort(), [...ids].sort());
  lib.tracks[ids[1]].removed = true;
  assert.deepEqual(radioPool(prefs, lib), [ids[0], ids[2]].sort());
  assert.deepEqual(activeQueue(ids, lib), [ids[0], ids[2]]);
  prefs.radio = ["L001"];
  const again = settings(JSON.parse(JSON.stringify(prefs)));
  assert.equal(offerNewAlbums(again, lib), false);
  assert.deepEqual(radioPool(again, lib), []);
});

test("HELLO, FOREVER! has one playlist entry even with a legacy launcher reference", () => {
  const prefs = { playlists: [{ tracks: [legacy, ids[0], ids[2]] }] };
  assert.equal(remapReplaced(prefs, fixture()), true);
  assert.equal(remapReplaced(prefs, fixture()), false);
  assert.deepEqual(prefs.playlists[0].tracks, [ids[0], ids[2]]);
});
