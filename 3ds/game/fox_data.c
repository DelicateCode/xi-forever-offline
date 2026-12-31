/* Optional, pinned 3DS data feed. Only the five preflight data types and
 * approved converter outputs are writable. No archive extraction, account
 * data, configuration or executable updates. Run before opening any packs. */
#include "fox_config.h"
#include "fox_data.h"
#include "fox_http.h"

#if FOX_DATA_PORT
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <sys/stat.h>
#ifdef FOX_DATA_HOST_TEST
#include "data_host.h"
#else
#include <3ds.h>
#include <psa/crypto.h>
#define CARD "sdmc:/3ds"
static int space_available(unsigned long long *bytes, unsigned long *cluster)
{
	FS_ArchiveResource r;
	if (R_FAILED(FSUSER_GetSdmcArchiveResource(&r)) || !r.clusterSize)
		return 0;
	*cluster = r.clusterSize;
	*bytes = (unsigned long long)r.freeClusters * r.clusterSize;
	return 1;
}
#endif
#define PENDING CARD "/xifo-data.pending"
#define MAX_INDEX (8u * 1024 * 1024)
#define SLACK (16u * 1024 * 1024)
#define PART ".xifo-part"
#define PREV ".xifo-prev"

struct entry {
	const char *path, *digest;
	unsigned long size;
};

struct job {
	fox_progress progress;
	void *ctx;
	unsigned long long done, total;
	char *err, *index;
	size_t errn, used;
	int stopped;
	FILE *file;
	unsigned long current, limit;
};

static int fail(struct job *j, const char *s)
{
	if (!j->stopped)
		snprintf(j->err, j->errn, "%s", s);
	return 0;
}

static int update(struct job *j, const char *phase, unsigned long n)
{
	if (j->stopped)
		return 0;
	if (!j->progress(j->ctx, phase, j->done + n, j->total)) {
		fail(j, "Paused. Press A to resume.");
		j->stopped = 1;
		return 0;
	}
	return 1;
}

static int index_sink(void *ctx, const unsigned char *p, size_t n)
{
	struct job *j = ctx;
	if (n > MAX_INDEX - j->used || memchr(p, 0, n) || !update(j, "Checking list", 0))
		return 0;
	memcpy(j->index + j->used, p, n);
	j->used += n;
	return 1;
}

static int match(const char *p, const char *pattern)
{
	while (*pattern) {
		if (*pattern == 'N') {
			const char *first = p;
			while (*p >= '0' && *p <= '9')
				p++;
			if (first == p || p - first > 6 || (p - first > 1 && *first == '0'))
				return 0;
		} else if (*p++ != *pattern) {
			return 0;
		}
		pattern++;
	}
	return *p == 0;
}

static int allowed(const char *name)
{
	/* Keep identical to pack_catalog.py. N stands for a decimal ID. */
	static const char *const exact[] = {
		"compress.dat", "ui.pak", "gear.pak", "furniture.pak", "ships.pak",
		"tables.bin", "dust.bin", "items.bin", "items_one.bin", "items_many.bin",
		"spells.bin", "abilities.bin", "keyitems.bin", "titles.bin", "zones.bin",
		"descs.bin", "messages.bin", "sysmes.bin", "words.bin", "statuses.bin",
		"spelldescs.bin", "merits.bin", "jobpoints.bin", "abilitydescs.bin",
		"spellinfo.bin", "abilityinfo.bin", "equip.bin", "item_icons.bin",
		"status_icons.bin", "jobicons.bin", "maps/maps.bin", "zones/lines.bin",
		"zones/submaps.bin", "zones/mhdoors.bin"
	};
	static const char *const patterns[] = {
		"zones/zN.xz3", "zones/mhN.xz3", "zones/mhN.col", "zones/cutN.bin",
		"zones/N.fx", "zones/N.skx", "zones/N.wx", "zones/N.npc", "zones/N.msg",
		"zones/N.col", "maps/N_N.tex", "spells/N.rfx", "spells/N.sfx", "world/N.rfx",
		"logs/N.bin", "logs/Nd.bin"
	};
	if (!strcmp(name, "xizone/zone.xz3"))
		return 1;
	if (strncmp(name, "xinet/", 6))
		return 0;
	for (size_t i = 0; i < sizeof(exact) / sizeof(*exact); i++)
		if (!strcmp(name + 6, exact[i]))
			return 1;
	for (size_t i = 0; i < sizeof(patterns) / sizeof(*patterns); i++)
		if (match(name + 6, patterns[i]))
			return 1;
	return 0;
}

static char *word(char **cursor, char delimiter)
{
	char *begin = *cursor;
	if (!begin)
		return NULL;
	char *end = strchr(begin, delimiter);
	if (!end || end == begin) {
		*cursor = NULL;
		return NULL;
	}
	*cursor = end + 1;
	*end = '\0';
	return begin;
}

static int positive(const char *s, unsigned long long limit, unsigned long long *value)
{
	if (!s || *s < '1' || *s > '9')
		return 0;
	*value = 0;
	while (*s) {
		if (*s < '0' || *s > '9' || *value > (limit - (unsigned)(*s - '0')) / 10)
			return 0;
		*value = *value * 10 + (unsigned)(*s++ - '0');
	}
	return 1;
}

/* Validate all rows before opening a destination. Strict path order makes
 * duplicate detection linear. Every path is a canonical lowercase name. */
static int parse(struct job *j, struct entry **entries, unsigned *count)
{
	static const struct { const char *name; unsigned long min; } required[] = {
		{ "xinet/compress.dat", 2048 }, { "xinet/ui.pak", 116 },
		{ "xinet/tables.bin", 3500 }, { "xinet/gear.pak", 16 },
		{ "xinet/zones/z235.xz3", 68 }, { "xizone/zone.xz3", 68 }
	};
	unsigned long long number, sum = 0;
	struct entry *start = NULL, *zone = NULL;
	unsigned found = 0;
	j->index[j->used] = '\0';
	char *p = j->index;
	const char *magic = word(&p, ' ');
	const char *build = word(&p, ' ');
	if (!magic || strcmp(magic, "XIFO1") || !build || strcmp(build, FOX_CLIENT))
		return fail(j, "Wrong data version. Check for an update.");
	if (!positive(word(&p, ' '), 32768, &number) ||
	    !positive(word(&p, '\n'), 32768ULL * 2147483647ULL, &j->total))
		return 0;
	*count = (unsigned)number;
	*entries = calloc(*count, sizeof(**entries));
	if (!*entries)
		return fail(j, "Low memory. Restart and try again.");
	for (unsigned i = 0; i < *count; i++) {
		struct entry *e = *entries + i;
		e->digest = word(&p, ' ');
		if (!e->digest || strlen(e->digest) != 64 ||
		    strspn(e->digest, "0123456789abcdef") != 64 ||
		    !positive(word(&p, ' '), 2147483647, &number))
			return 0;
		e->path = word(&p, '\n');
		if (!e->path || strlen(e->path) > 127 || !allowed(e->path) ||
		    (i && strcmp(e[-1].path, e->path) >= 0))
			return 0;
		e->size = (unsigned long)number;
		if (strstr(e->path, ".xz3") && e->size < 68)
			return 0;
		for (unsigned k = 0; k < sizeof(required) / sizeof(*required); k++) {
			if (strcmp(e->path, required[k].name))
				continue;
			if (e->size < required[k].min)
				return 0;
			found |= 1u << k;
			if (k == 4)
				start = e;
			if (k == 5)
				zone = e;
		}
		sum += number;
	}
	return !*p && sum == j->total && found == 63 && start && zone &&
	       start->size == zone->size && !strcmp(start->digest, zone->digest);
}

static int length_of(const char *path, unsigned long *n)
{
	struct stat st;
	*n = 0;
	if (stat(path, &st))
		return errno == ENOENT ? 0 : -1;
	if (!S_ISREG(st.st_mode) || st.st_size < 0 || (unsigned long long)st.st_size > 2147483647ULL)
		return -1;
	*n = (unsigned long)st.st_size;
	return 1;
}

int fox_data_pending(void)
{
	struct stat st;
	return !stat(PENDING, &st) || errno != ENOENT;
}

/* Never clear an unknown file or a marker left by a different build. */
static int marker_matches(void)
{
	static const char wanted[] = FOX_CLIENT "\n";
	char buffer[sizeof(wanted)];
	FILE *f = fopen(PENDING, "rb");
	if (!f)
		return 0;
	size_t n = fread(buffer, 1, sizeof(buffer), f);
	int ok = !ferror(f) && n == sizeof(wanted) - 1 && !memcmp(buffer, wanted, n);
	return !fclose(f) && ok;
}

static int directories(char *path)
{
	for (char *p = path + sizeof(CARD); *p; p++) {
		if (*p == '/') {
			*p = 0;
			struct stat st;
			int ok = !stat(path, &st) ? S_ISDIR(st.st_mode) :
			         (errno == ENOENT && mkdir(path, 0777) == 0);
			*p = '/';
			if (!ok)
				return 0;
		}
	}
	return 1;
}

/* Re-read the bytes from the card, including any prefix from a past
 * connection. A stopped hash leaves a complete .xifo-part for the next run. */
static int check(struct job *j, const char *path, const struct entry *e, const char *phase)
{
	psa_hash_operation_t op = PSA_HASH_OPERATION_INIT;
	unsigned char buf[16384], digest[32];
	size_t n, used = 0;
	unsigned long scanned = 0;
	FILE *f = fopen(path, "rb");
	if (!f)
		return -1;
	int ok = psa_hash_setup(&op, PSA_ALG_SHA_256) == PSA_SUCCESS;
	while (ok && (n = fread(buf, 1, sizeof(buf), f)) != 0) {
		scanned += (unsigned long)n;
		ok = scanned <= e->size && update(j, phase, scanned) &&
		     psa_hash_update(&op, buf, n) == PSA_SUCCESS;
	}
	ok = ok && !ferror(f) && scanned == e->size &&
	     psa_hash_finish(&op, digest, sizeof(digest), &used) == PSA_SUCCESS && used == sizeof(digest);
	psa_hash_abort(&op);
	if (fclose(f) || !ok)
		return -1;
	const char *hex = "0123456789abcdef";
	for (size_t i = 0; i < sizeof(digest); i++)
		if (hex[digest[i] >> 4] != e->digest[i * 2] || hex[digest[i] & 15] != e->digest[i * 2 + 1])
			return 0;
	return 1;
}

static int file_sink(void *ctx, const unsigned char *p, size_t n)
{
	struct job *j = ctx;
	if (n > j->limit - j->current || !update(j, "Downloading", j->current))
		return 0;
	if (fwrite(p, 1, n, j->file) != n)
		return 0;
	j->current += (unsigned long)n;
	return 1;
}

static int room(struct job *j, unsigned long long need)
{
	unsigned long long left;
	unsigned long cluster;
	if (!space_available(&left, &cluster))
		return fail(j, "Cannot check free space on the SD card.");
	if (left < need + SLACK) {
		snprintf(j->err, j->errn, "Free %llu more MiB on the SD card.",
		         (need + SLACK - left + 1048575) / 1048576);
		return 0;
	}
	return 1;
}

/* Bound the initial space estimate from below by the missing data. A
 * replacement additionally needs temporary space beside the current file. */
static int preflight(struct job *j, const struct entry *list, unsigned count)
{
	unsigned long long left, need = 0;
	unsigned long cluster;
	if (!space_available(&left, &cluster) || !cluster)
		return fail(j, "Cannot check free space on the SD card.");
	for (unsigned i = 0; i < count; i++) {
		char path[192];
		unsigned long old, part;
		const struct entry *e = list + i;
		if (!(i % 32) && !update(j, "Checking SD", 0))
			return 0;
		snprintf(path, sizeof(path), CARD "/%s", e->path);
		int present = length_of(path, &old);
		if (present < 0)
			return fail(j, "Check the SD card and file paths.");
		if (!present) {
			/* install_one restores a previous file before checking it.
			 * This rename needs no second copy of its data. */
			snprintf(path, sizeof(path), CARD "/%s" PREV, e->path);
			if (length_of(path, &old) < 0)
				return fail(j, "Check the backup files on the SD card.");
		}
		if (old >= e->size)
			continue;
		snprintf(path, sizeof(path), CARD "/%s" PART, e->path);
		if (length_of(path, &part) < 0)
			return fail(j, "Check the partial files on the SD card.");
		if (part > e->size)
			part = 0;
		unsigned long long final = (e->size + (unsigned long long)cluster - 1) / cluster;
		unsigned long long stored = (old + (unsigned long long)cluster - 1) / cluster +
		                            (part + (unsigned long long)cluster - 1) / cluster;
		if (final > stored)
			need += (final - stored) * cluster;
	}
	/* A fully written set may only need verification and marker removal.
	 * download() still checks space before every actual transfer. */
	return !need || room(j, need);
}

static int download(struct job *j, const struct entry *e, const char *part)
{
	unsigned long offset;
	char url[96], transport[96];
	if (length_of(part, &offset) < 0)
		return fail(j, "Cannot read the partial download.");
	snprintf(url, sizeof(url), "/3ds/files/%s", e->digest);
	if (offset > e->size) {
		if (remove(part))
			return fail(j, "Cannot reset the partial download.");
		offset = 0;
	}
	for (;;) {
		if (offset < e->size) {
			if (!room(j, e->size - offset) || !update(j, "Downloading", offset))
				return 0;
			j->current = offset;
			j->limit = e->size;
			j->file = fopen(part, offset ? "ab" : "wb");
			if (!j->file)
				return fail(j, "Cannot write to the SD card.");
			int received = fox_get_data(url, offset, e->size, file_sink, j,
			                            transport, sizeof(transport));
			int failed = ferror(j->file);
			if (fclose(j->file) || failed)
				return fail(j, "SD write failed. Check the card.");
			if (!received || j->current != e->size)
				return fail(j, "Transfer interrupted. Press A to resume.");
		}
		int ok = check(j, part, e, "Verifying");
		if (ok == 1)
			return 1;
		if (ok < 0)
			return fail(j, "SD read failed. Check the card.");
		/* A partial from a different release cannot be trusted. Retry it
		 * once from zero. Never replace a file with unverified bytes. */
		if (remove(part) || !offset)
			return fail(j, "File check failed. Please try again.");
		offset = 0;
	}
}

static int install_one(struct job *j, const struct entry *e)
{
	char path[192], part[192], backup[192];
	unsigned long size, unused;
	snprintf(path, sizeof(path), CARD "/%s", e->path);
	snprintf(part, sizeof(part), CARD "/%s" PART, e->path);
	snprintf(backup, sizeof(backup), CARD "/%s" PREV, e->path);
	if (!directories(path))
		return fail(j, "Cannot prepare the SD folders.");
	int old = length_of(path, &size);
	int prev = length_of(backup, &unused);
	if (old < 0 || prev < 0)
		return fail(j, "Check files and folders on the SD.");
	/* Recover a power loss in either half of the FAT rename pair. */
	if (prev && !old) {
		if (rename(backup, path))
			return fail(j, "Cannot restore the last file.");
		old = 1;
		size = unused;
		prev = 0;
	}
	if (size == e->size) {
		int ok = check(j, path, e, "Checking SD");
		if (ok < 0)
			return fail(j, "Could not check the installed file.");
		if (ok) {
			if (prev && remove(backup))
				return fail(j, "Cannot finish the previous update.");
			if (length_of(part, &unused) == 1 && remove(part))
				return fail(j, "Cannot clear the partial download.");
			return 1;
		}
	}
	if (prev)
		return fail(j, "Keep both copies. Check SD backup.");
	if (!download(j, e, part) || !update(j, "Installing", e->size))
		return 0;
	/* Nothing on the card is replaced until one whole file has passed.
	 * The marker prevents launching a mixed set across an interruption. */
	if (!fox_data_pending()) {
		FILE *f = fopen(PENDING, "wb");
		if (!f)
			return fail(j, "Cannot save the update status.");
		int ok = fputs(FOX_CLIENT "\n", f) >= 0;
		if (fclose(f) || !ok)
			return fail(j, "Cannot save the update status.");
	}
	if (old && rename(path, backup))
		return fail(j, "Cannot save the previous file.");
	if (rename(part, path)) {
		if (old && rename(backup, path))
			return fail(j, "Restore needed. Press A to resume.");
		return fail(j, "Cannot install. Press A to resume.");
	}
	if (old && remove(backup))
		return fail(j, "Cannot remove the previous file.");
	return 1;
}

int fox_data_install(fox_progress progress, void *ctx, char *err, size_t errn)
{
	struct job j = { 0 };
	struct entry *entries = NULL;
	unsigned count = 0;
	int ok = 0;
	if (!err || !errn || !progress)
		return 0;
	*err = 0;
	j.progress = progress;
	j.ctx = ctx;
	j.err = err;
	j.errn = errn;
	if (fox_data_pending() && !marker_matches())
		return fail(&j, "Check the SD update marker on a PC.");
	if (psa_crypto_init() != PSA_SUCCESS)
		return fail(&j, "Cannot start file checks. Restart.");
	j.index = malloc(MAX_INDEX + 1);
	if (!j.index)
		return fail(&j, "Low memory. Restart the app.");
	char transport[96];
	if (!update(&j, "Checking list", 0) ||
	    !fox_get_data("/3ds/" FOX_CLIENT "/index.txt", 0, 0, index_sink,
	                  &j, transport, sizeof(transport))) {
		fail(&j, "Cannot get list. Check Wi-Fi or update.");
		goto out;
	}
	if (!parse(&j, &entries, &count)) {
		if (!*err)
			fail(&j, "Incomplete file list. Check for updates.");
		goto out;
	}
	if (!preflight(&j, entries, count))
		goto out;
	for (unsigned i = 0; i < count; i++) {
		if (!update(&j, "Checking SD", 0) || !install_one(&j, entries + i))
			goto out;
		j.done += entries[i].size;
	}
	if (fox_data_pending() && (!marker_matches() || remove(PENDING))) {
		fail(&j, "Cannot finish. Press A to recheck.");
		goto out;
	}
	ok = 1;
out:
	free(entries);
	free(j.index);
	return ok;
}
#endif
