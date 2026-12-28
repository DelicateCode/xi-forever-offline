/* The TLS boundary is a local stand-in. No sockets, game files or secrets. */
#include <assert.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include "fox_data.h"
#include "fox_config.h"
#include "net/xinet_sock.h"
#include "net/xinet.h"

static FILE *input;
static char headers[256];
static int files, partials, open_conn;
static unsigned long transferred, limit;

uint64_t xi_ms(void) { return 123; }

void *xi_tls_dial(const char *host, uint16_t port, const char *pin, int timeout, char *err, size_t n)
{
	(void)err;
	(void)n;
	assert(!open_conn && !strcmp(host, FOX_HOST) && port == FOX_DATA_PORT);
	assert(!strcmp(pin, FOX_PIN) && timeout > 0);
	open_conn = 1;
	return &open_conn;
}

void xi_tls_hangup(void *c)
{
	assert(c && open_conn);
	if (input)
		fclose(input);
	input = NULL;
	open_conn = 0;
}

int xi_tls_write(void *c, const void *buf, size_t n)
{
	const char *s = buf;
	char path[160], url[130];
	assert(c && !input && n < 4096 && strlen(s) == n && !strstr(s, "Authorization"));
	assert(sscanf(s, "GET %129s HTTP/1.1", url) == 1);
	unsigned long offset = 0;
	const char *range = strstr(s, "Range: bytes=");
	if (range) {
		assert(sscanf(range, "Range: bytes=%lu-", &offset) == 1);
		partials++;
	}
	if (!strcmp(url, "/3ds/" FOX_CLIENT "/index.txt")) {
		assert(!offset);
		strcpy(path, "site/index.txt");
	} else {
		assert(!strncmp(url, "/3ds/files/", 11) && strlen(url + 11) == 64);
		snprintf(path, sizeof(path), "site/%s", url + 11);
		files++;
	}
	input = fopen(path, "rb");
	if (!input)
		return 0;
	assert(!fseek(input, 0, SEEK_END));
	unsigned long size = (unsigned long)ftell(input);
	assert(offset < size && !fseek(input, (long)offset, SEEK_SET));
	if (range)
		snprintf(headers, sizeof(headers), "HTTP/1.1 206 Partial Content\r\n"
		         "Content-Length: %lu\r\nContent-Range: bytes %lu-%lu/%lu\r\n\r\n",
		         size - offset, offset, size - 1, size);
	else
		snprintf(headers, sizeof(headers), "HTTP/1.1 200 OK\r\nContent-Length: %lu\r\n\r\n", size);
	return 1;
}

long xi_tls_read(void *c, void *buf, size_t n, int ms)
{
	assert(c && input && ms > 0);
	if (*headers) {
		size_t count = strlen(headers);
		assert(count <= n);
		memcpy(buf, headers, count);
		*headers = 0;
		return (long)count;
	}
	if (files && limit && transferred >= limit)
		return -1;
	size_t count = fread(buf, 1, n > 719 ? 719 : n, input);
	if (files)
		transferred += (unsigned long)count;
	return count ? (long)count : -1;
}

static int progress(void *ctx, const char *phase, unsigned long long done, unsigned long long total)
{
	const char *stop = ctx;
	assert(done <= total);
	return !stop || strcmp(phase, stop) != 0 || !done;
}

int main(void)
{
	char err[128];
	char *cap = getenv("DISCONNECT");
	limit = cap ? (unsigned long)atoi(cap) : 0;
	int ok = fox_data_install(progress, getenv("PAUSE_AT"), err, sizeof(err));
	assert(!open_conn && !input);
	assert(ok || *err);
	printf("%d %d %d %d %lu %s\n", ok, files, partials, fox_data_pending(), transferred, err);
	return 0;
}
