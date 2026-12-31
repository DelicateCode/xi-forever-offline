package com.xiforever.game;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/*
 * Stinkshell on the phone. The add-on (addons-src/stinkshell) shows the public chat in the game and never goes
 * on the internet itself: it writes what the player says into a file, and on a PC the launcher carries the lines
 * to chat.xiforever.com and back (launcher_stinkshell.py). This class does the launcher's part on a phone, with
 * the same three files in data/ashita/config/addons/stinkshell and the same requests:
 *   out.txt     from the add-on: "keep|<character>|", "leave|<character>|" or "say|<character>|<text>"
 *   in.txt      to the add-on:   "<seq>|<kind>|<screen name>|<text>|<time>"
 *   people.txt  to the add-on:   "#me|<screen name>", then who is in the room
 * It lives in the game's own process, so it ends with the game. Nothing is sent before the add-on says that a
 * character wears the green pearl ("keep"), and a character whose add-on falls silent has left after KEEP
 * milliseconds. One game runs on a phone, so there is one character at a time; the launcher's version can hold
 * several. It uses nothing from Android, so the tests run it on a PC.
 */
public final class Stink {
    static final String URL_BASE = "https://chat.xiforever.com";
    private static final int SCREEN_MOST = 24, TEXT_MOST = 200, NAME_MOST = 20, PEOPLE_MOST = 200;
    private static final int ANSWER_MOST = 1 << 20;
    static long KEEP = 75000L;            // four missed heartbeats of the add-on, as on a PC
    static long LOOK = 500L;              // how often out.txt is looked at

    private static Stink running;

    private final File folder, keyFile;
    private final String base;
    private volatile boolean stopped;
    private Thread sender, reader;
    private String key;

    /* guarded by this */
    private String name, screen;          // the character in the room and its name there; null: nobody
    private long until;                   // when that character has been silent too long
    private int session;                  // goes up when somebody leaves: an old answer is then thrown away
    private long seq;
    private boolean troubled;

    Stink(File ashita, File keyFile, String base) {
        this.folder = new File(ashita, "config/addons/stinkshell");
        this.keyFile = keyFile;
        this.base = base;
    }

    /* The game starts (GameActivity.onCreate). Only with the add-on host on; a second call changes nothing. */
    public static synchronized void begin(File ashita, File keyFile, String[] gameArgs) {
        boolean addons = false;
        for (int i = 0; gameArgs != null && i + 1 < gameArgs.length; i++)
            addons |= gameArgs[i].equals("--android-addons") && gameArgs[i + 1].equals("1");
        if (!addons || running != null)
            return;
        running = new Stink(ashita, keyFile, URL_BASE);
        running.start();
    }

    public static synchronized void end() {
        if (running != null)
            running.stop();
        running = null;
    }

    void start() {
        folder.mkdirs();
        put("in.txt", "", false);
        put("out.txt", "", false);
        sender = thread("stinkshell-out", new Runnable() {
            @Override
            public void run() {
                sendLoop();
            }
        });
        reader = thread("stinkshell-in", new Runnable() {
            @Override
            public void run() {
                readLoop();
            }
        });
    }

    private static Thread thread(String label, Runnable work) {
        Thread t = new Thread(work, label);
        t.setDaemon(true);
        t.start();
        return t;
    }

    void stop() {
        stopped = true;
        if (sender != null)
            sender.interrupt();
        if (reader != null)
            reader.interrupt();
    }

    // ------------------------------------------------------------------ files

    static String clean(String text, int most) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; text != null && i < text.length() && out.length() < most; i++) {
            char c = text.charAt(i);
            if (c >= 32 && c < 127 && c != '|')
                out.append(c);
        }
        return out.toString();
    }

    private boolean put(String file, String text, boolean append) {
        try (OutputStream out = new FileOutputStream(new File(folder, file), append)) {
            out.write(text.getBytes(StandardCharsets.UTF_8));
            return true;
        } catch (IOException e) {
            return false;
        }
    }

    /* The add-on's waiting lines. The file is moved aside first: the add-on starts a new one if it writes meanwhile. */
    private List<String> takeOut() {
        List<String> lines = new ArrayList<>();
        File from = new File(folder, "out.txt"), work = new File(folder, "out.work");
        if (from.length() == 0 || !from.renameTo(work))
            return lines;
        try (InputStream in = new FileInputStream(work)) {
            for (String line : new String(all(in, ANSWER_MOST), StandardCharsets.UTF_8).split("\n"))
                if (!line.trim().isEmpty())
                    lines.add(line.replace("\r", ""));
        } catch (IOException e) {
            lines.clear();
        }
        work.delete();
        return lines;
    }

    private void line(long number, String kind, String who, String text, long time) {
        put("in.txt", number + "|" + clean(kind, 10) + "|" + clean(who, SCREEN_MOST) + "|" + clean(text, TEXT_MOST)
                + "|" + time + "\n", true);
    }

    private void note(String text) {
        line(0, "system", "", text, System.currentTimeMillis() / 1000);
    }

    private void people(List<?> now) {
        StringBuilder out = new StringBuilder("#me|" + clean(screen, SCREEN_MOST) + "\n");
        for (int i = 0; i < now.size() && i < PEOPLE_MOST; i++)
            out.append(clean(String.valueOf(now.get(i)), SCREEN_MOST)).append('\n');
        if (put("people.txt.part", out.toString(), false))
            new File(folder, "people.txt.part").renameTo(new File(folder, "people.txt"));
    }

    private static byte[] all(InputStream in, int most) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] block = new byte[8192];
        for (int n; (n = in.read(block)) > 0;) {
            if (out.size() + n > most)
                throw new IOException("Too long");
            out.write(block, 0, n);
        }
        return out.toByteArray();
    }

    /* This phone's own random key: it holds the player's name in the room, and nobody else is told. */
    private synchronized String key() throws IOException {
        if (key != null)
            return key;
        try (InputStream in = new FileInputStream(keyFile)) {
            String kept = new String(all(in, 64), StandardCharsets.US_ASCII).trim();
            if (kept.matches("[0-9a-f]{32}"))
                return key = kept;
        } catch (IOException e) {
            // none yet
        }
        byte[] raw = new byte[16];
        new SecureRandom().nextBytes(raw);
        StringBuilder made = new StringBuilder();
        for (byte b : raw)
            made.append(String.format("%02x", b & 0xff));
        try (OutputStream out = new FileOutputStream(keyFile)) {
            out.write(made.toString().getBytes(StandardCharsets.US_ASCII));
        }
        return key = made.toString();
    }

    // ------------------------------------------------------------------ the chat room

    private Map<?, ?> call(String method, String path, String body, int seconds) throws IOException {
        URL url = new URL(base + path);
        if (!"https".equals(url.getProtocol()) && !Fetch.local(base))
            throw new IOException("Not a secure address");
        HttpURLConnection c = (HttpURLConnection) url.openConnection();
        try {
            c.setInstanceFollowRedirects(false);
            c.setConnectTimeout(10000);
            c.setReadTimeout(seconds * 1000);
            c.setUseCaches(false);
            c.setRequestMethod(method);
            c.setRequestProperty("X-Stink-Key", key());
            c.setRequestProperty("Content-Type", "application/json");
            c.setRequestProperty("User-Agent", "XI-Forever-Offline-Stinkshell");
            if (body != null) {
                c.setDoOutput(true);
                try (OutputStream out = c.getOutputStream()) {
                    out.write(body.getBytes(StandardCharsets.UTF_8));
                }
            }
            if (c.getResponseCode() != 200)
                throw new IOException("The chat room answered " + c.getResponseCode());
            try (InputStream in = c.getInputStream()) {
                Object answer = Json.parse(new String(all(in, ANSWER_MOST), StandardCharsets.UTF_8));
                if (!(answer instanceof Map))
                    throw new IOException("Not an answer");
                return (Map<?, ?>) answer;
            } catch (RuntimeException e) {
                throw new IOException("Not an answer", e);
            }
        } finally {
            c.disconnect();
        }
    }

    private static String body(String... pairs) {
        StringBuilder out = new StringBuilder("{");
        for (int i = 0; i + 1 < pairs.length; i += 2)
            out.append(i > 0 ? "," : "").append(Json.quote(pairs[i])).append(':').append(Json.quote(pairs[i + 1]));
        return out.append('}').toString();
    }

    private static long number(Object value, long otherwise) {
        return value instanceof Number ? ((Number) value).longValue() : otherwise;
    }

    private boolean refused(Map<?, ?> answer) {
        Object why = answer.get("error");
        if (why == null || why.toString().isEmpty())
            return false;
        note(why.toString());
        return true;
    }

    private void leave() {
        if (name != null)
            session++;
        name = screen = null;
    }

    /* Called with this held. The room knows this phone by one name. */
    private boolean hello(String who, boolean restarted) throws IOException {
        Map<?, ?> answer = call("POST", "/hello", body("name", who), 10);
        if (refused(answer))
            return false;
        long cursor = number(answer.get("seq"), 0);
        seq = restarted ? cursor : Math.max(seq, cursor);
        Object as = answer.get("screen");
        if (!who.equals(name))
            session++;
        name = who;
        screen = as == null ? who : as.toString();
        return true;
    }

    private void sendWaiting() throws IOException {
        synchronized (this) {
            if (name != null && System.currentTimeMillis() > until)
                leave();
        }
        for (String row : takeOut()) {
            String[] part = row.split("\\|", 3);
            String who = part.length > 1 ? clean(part[1], NAME_MOST) : "";
            if (who.isEmpty() || stopped)
                continue;
            synchronized (this) {
                if (part[0].equals("leave")) {
                    if (who.equals(name))
                        leave();
                    continue;
                }
                if (part[0].equals("keep")) {
                    if (who.equals(name) || hello(who, false))
                        until = System.currentTimeMillis() + KEEP;
                    continue;
                }
                if (!part[0].equals("say") || part.length < 3 || part[2].trim().isEmpty() || !who.equals(name))
                    continue;
            }
            refused(call("POST", "/say", body("name", who, "text", clean(part[2], TEXT_MOST)), 10));
        }
    }

    private void readOnce() throws IOException {
        int mine;
        long since;
        synchronized (this) {
            if (name == null)
                return;
            mine = session;
            since = seq;
        }
        // The room answers when somebody speaks, or after a while. Not held meanwhile: leaving works at once.
        Map<?, ?> answer = call("GET", "/poll?since=" + since, null, 30);
        synchronized (this) {
            if (stopped || mine != session || name == null)
                return;
            boolean no = refused(answer);
            Object rows = answer.get("lines"), who = answer.get("people");
            List<?> lines = rows instanceof List ? (List<?>) rows : new ArrayList<>();
            long cursor = number(answer.get("seq"), since);
            if (lines.isEmpty() && !no && cursor < since) {
                hello(name, true);        // the room was started again and counts from the beginning
                return;
            }
            people(who instanceof List ? (List<?>) who : new ArrayList<>());
            long last = lines.isEmpty() ? cursor : 0;
            for (Object row : lines) {
                if (!(row instanceof Map))
                    continue;
                Map<?, ?> r = (Map<?, ?>) row;
                long at = number(r.get("seq"), 0);
                line(at, text(r.get("kind"), "say"), text(r.get("screen"), ""), text(r.get("text"), ""),
                        number(r.get("t"), 0));
                last = Math.max(last, at);
            }
            seq = Math.max(since, last);
        }
    }

    private static String text(Object value, String otherwise) {
        return value == null ? otherwise : value.toString();
    }

    private void rest(long millis) {
        try {
            Thread.sleep(millis);
        } catch (InterruptedException e) {
            // stopped is looked at next
        }
    }

    private void sendLoop() {
        while (!stopped) {
            try {
                sendWaiting();
            } catch (IOException | RuntimeException e) {
                if (!stopped)
                    note("Your line could not be sent (no connection).");
            }
            rest(LOOK);
        }
    }

    private void readLoop() {
        long wait = 2000;
        while (!stopped) {
            boolean idle;
            synchronized (this) {
                idle = name == null;
            }
            if (idle) {
                rest(LOOK);
                continue;
            }
            try {
                readOnce();
                if (troubled) {
                    troubled = false;
                    note("Connected to Stinkshell again.");
                }
                wait = 2000;
            } catch (IOException | RuntimeException e) {
                if (stopped)
                    return;
                if (!troubled)
                    note("Stinkshell can't reach the chat room right now. Trying again...");
                troubled = true;
                rest(wait);
                wait = Math.min(60000, wait * 2);
            }
        }
    }
}
