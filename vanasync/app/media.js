// (0.15.0, J's Windows Media Controls handoff, revision 3) Keyboard media keys, headset buttons and Windows' own Now
// Playing panel, through the browser's Media Session: the player's window is Microsoft Edge (the standard window) or
// Edge WebView2 (the themed one), and both hand a page's media session to Windows (System Media Transport Controls), so
// the keys reach the player while FFXI has the focus. No helper program, no global key hook: Windows decides which app
// the keys go to, and the player never asks for them back.
//
// The rules, all in this file so they can be tested without a window:
//   * Playlist, Podcasts and Radio take Play, Pause, Stop, Next and Previous. Every other mode (Game Sync and its zone,
//     battle, Fishing, Venture and Mount music) ignores them: the handlers are there, and do nothing, because a page
//     with no handler has its music paused by the browser itself when a key is pressed.
//   * Next and Previous are only offered when there is somewhere to go; a press that arrives too late (the mode
//     changed since) is thrown away, also after coming back to the mode it was meant for.
//   * Windows is shown the title, artist and album only in those three modes and only with the setting on.
// No imports: Node's test runner loads this file as it is.

export const MEDIA_MODES = ["playlist", "radio", "podcast"];
export const MEDIA_COMMANDS = ["play", "pause", "stop", "nexttrack", "previoustrack"];

// Settings > Media controls. New settings: hardware keys ON, Windows Now Playing ON, podcast place ON, own volume
// shortcuts OFF. unmute: the level the VanaSync mute shortcut took the volume from (null = not muted by it).
export function mediaSettings(raw = {}) {
  raw = raw && typeof raw === "object" ? raw : {};
  const level = Number(raw.unmute);
  return { keys: raw.keys !== false, session: raw.session !== false, podcastMemory: raw.podcastMemory !== false,
    ownVolume: raw.ownVolume === true,
    unmute: raw.unmute !== null && raw.unmute !== undefined && Number.isFinite(level) && level > 0 && level <= 1 ? level : null };
}

// The places kept per episode: { episode id: seconds }. At most 200; anything that is not an id and a time is dropped.
export function episodeMarks(raw) {
  const out = {};
  for (const [id, value] of Object.entries(raw && typeof raw === "object" ? raw : {}).slice(-200)) {
    const seconds = Number(value);
    if (/^[a-f0-9]{32}$/.test(id) && Number.isFinite(seconds) && seconds > 0 && seconds <= 86400)
      out[id] = Math.round(seconds * 1000) / 1000;
  }
  return out;
}

// Keeps the place of an episode that is not finished. The first seconds are not worth a bookmark and the last ones mean
// it is over: both forget the place. duration 0 / unknown: the end cannot be judged, the place is kept.
export function markEpisode(marks, id, position, duration = 0) {
  if (!id || !/^[a-f0-9]{32}$/.test(id)) return marks;
  if (!Number.isFinite(position) || position < 5 || (duration > 0 && position > duration - 10)) delete marks[id];
  else {
    delete marks[id];                                   // (written last: the oldest is the first to go)
    marks[id] = Math.round(position * 1000) / 1000;
    const ids = Object.keys(marks);
    for (const old of ids.slice(0, Math.max(0, ids.length - 200))) delete marks[old];
  }
  return marks;
}

// Where an episode starts when it is played again: its kept place, or the beginning (memory off, nothing kept, or a
// place that is not a time).
export function resumeAt(marks, id, memory = true) {
  const at = memory ? Number(marks?.[id]) : 0;
  return Number.isFinite(at) && at > 0 && at <= 86400 ? at : 0;
}

// What the keys may do and what Windows is shown, from the player's state:
//   { enabled, emergency, listen, paused, canNext, canPrevious, keys, session, track: { title, artist, album, art } }
// actions: "run" (the player acts), "ignore" (a handler that does nothing), "off" (not offered at all).
export function mediaPlan(state) {
  const inMode = state.enabled === true && state.emergency !== true && MEDIA_MODES.includes(state.listen);
  const commands = inMode && state.keys !== false;
  const session = inMode && state.session !== false;
  const basic = commands ? "run" : "ignore";
  const track = state.track && state.track.title ? state.track : null;
  return {
    mode: inMode ? state.listen : "", commands, session,
    actions: { play: basic, pause: basic, stop: basic,
      nexttrack: commands && state.canNext === true ? "run" : "off",
      previoustrack: commands && state.canPrevious === true ? "run" : "off" },
    playbackState: session ? (state.paused ? "paused" : "playing") : "none",
    metadata: session && track ? { title: track.title, artist: track.artist || "", album: track.album || "",
      artwork: track.art ? [{ src: track.art }] : [] } : null };
}

// One line that changes exactly when what was told to the browser has to be told again.
export function planKey(plan) {
  const meta = plan.metadata;
  return [plan.mode, plan.commands ? 1 : 0, plan.actions.nexttrack, plan.actions.previoustrack, plan.playbackState,
    meta ? [meta.title, meta.artist, meta.album, meta.artwork[0]?.src ?? ""].join("\u0001") : ""].join("\u0002");
}

// Presses are only good for the mode they were made in. Every change of mode (or of "keys on") starts a new round;
// a handler remembers the round it was made in, and is refused in any other, also after the same mode came back.
// The same command twice within 250 ms (a held key, a headset that sends a press twice) counts once.
export class MediaGate {
  round = 0;
  mode = "";
  last = { name: "", at: -1e9 };

  enter(plan) {
    const mode = plan.commands ? plan.mode : "";
    if (mode !== this.mode) {
      this.mode = mode;
      this.round++;
    }
    return this.round;
  }

  accept(name, round, plan, now) {
    if (!MEDIA_COMMANDS.includes(name) || round !== this.round || !plan.commands || plan.mode !== this.mode
        || plan.actions[name] !== "run") return false;
    if (name === this.last.name && now - this.last.at < 250) return false;
    this.last = { name, at: now };
    return true;
  }
}

// Radio's listening history, for Previous: the songs that were heard before the one playing now (never promos).
export class RadioHistory {
  heard = [];
  now = null;
  returning = false;

  // call with the song Radio is playing (null while a promo plays or Radio is silent)
  hear(id) {
    if (!id || id === this.now) return;
    if (this.now && !this.returning && this.heard[this.heard.length - 1] !== this.now) {
      this.heard.push(this.now);
      if (this.heard.length > 50) this.heard.shift();
    }
    this.now = id;
    this.returning = false;
  }

  // the song Previous would go to: the newest one heard that Radio may still play, or null
  peek(pool) {
    for (let i = this.heard.length - 1; i >= 0; i--) if (pool.includes(this.heard[i]) && this.heard[i] !== this.now) return this.heard[i];
    return null;
  }

  // takes that song out of the history (with everything newer) and returns it
  back(pool) {
    const id = this.peek(pool);
    if (!id) return null;
    this.heard.length = this.heard.lastIndexOf(id);
    this.returning = true;
    return id;
  }
}

// Puts a song back in front of Radio's round, at the place of the one playing: it plays now, and Next goes on with the
// song that was playing. The song is in the round once, as before. radio: core.js Radio ({ round, index }).
export function radioBack(radio, id) {
  const at = radio.round.indexOf(id);
  if (at === radio.index) return id;
  if (at >= 0) {
    radio.round.splice(at, 1);
    if (at < radio.index) radio.index--;
  }
  radio.index = Math.max(0, Math.min(radio.index, radio.round.length));
  radio.round.splice(radio.index, 0, id);
  return id;
}

// VanaSync's own volume shortcuts (off unless chosen): the level and the remembered level after "up", "down" or "mute".
// Unmuting brings back the level the mute took; up or down while muted unmutes first. step: 5 of 100.
export function volumeKey(level, unmute, action, step = 0.05) {
  const clamp = v => Math.round(Math.max(0, Math.min(1, v)) * 100) / 100;
  if (action === "mute") return unmute === null ? { level: 0, unmute: level > 0 ? clamp(level) : 0.5 } : { level: unmute, unmute: null };
  const from = unmute === null ? level : unmute;
  return { level: clamp(from + (action === "up" ? step : -step)), unmute: null };
}
