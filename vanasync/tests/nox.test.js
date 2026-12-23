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

test("NØX has one album and six released tracks in numeric order, with no empty rows", () => {
  const lib = fixture();
  assert.equal(albums.length, 1);
  assert.equal(theme.by, ids[0]);
  assert.equal(new Set(ids).size, 6);
  assert.deepEqual(albumView(album, lib).main, ids);
  assert.deepEqual(albumView(album, lib).upcoming, []);
  assert.equal(albumView(album, lib).progress, "6 of 8 tracks available");
  assert.deepEqual(queueOf({ active: "set:A006" }, lib), ids);
  assert.ok(albumLine(ids[2], lib).startsWith(album.name));
  assert.equal(album.tracks[2].title, "LINK//HEART");
  // (0.16.1) 04-06; the album keeps its id A006 and one name; NOX and NØX are the same artist
  assert.deepEqual(album.tracks.map(t => t.no), [1, 2, 3, 4, 5, 6]);
  assert.deepEqual(album.tracks.slice(3).map(t => t.title),
    ["君と歩いた道 (The Road We Walked Together)", "風を追いかけて (CHASE THE WIND!)", "CRYSTAL LINE"]);
  assert.deepEqual(album.tracks.map(t => t.artist), ["NOX", "NOX", "NOX", "NOX", "NØX", "NØX"]);
  assert.equal(album.artist, "NØX");
  assert.equal(album.name, "また、ヴァナ・ディールで。｜See You Again in Vana’diel");
  assert.equal(catalog.sets.filter(s => (s.name || "").includes("See You Again")).length, 1);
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
  assert.deepEqual(radioPool(prefs, lib), ids.filter(i => i !== ids[1]).sort());
  assert.deepEqual(activeQueue(ids, lib), ids.filter(i => i !== ids[1]));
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
