/* No network or credentials. See run_fox_http.py for the test-only headers. */
#include "fox_http.h"
#include "fox_config.h"
#include "net/xinet.h"
#include "net/xinet_sock.h"

#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>

#define HOST "hub.test.invalid"
#define PIN "SHA256:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
#define TOKEN "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
#define REGISTER "/3ds/v1/device/register"
#define MENU "/3ds/v1/menu"
#define OK "HTTP/1.0 200 OK\r\nContent-Length: 2\r\n\r\n{}"
#define REJECTED "{\"ok\":false,\"code\":\"invalid_code\"}"
#define MANIFEST "/3ds/" FOX_CLIENT "/index.txt"
#define FILE_PATH "/3ds/files/" TOKEN
#define DATA_PORT 54101
#define PART "HTTP/1.1 206 Partial Content\r\nContent-Length: 2\r\n"
#define RANGE "Content-Range: bytes 3-4/5\r\n"

const char *test_host, *test_pin;
int test_port, test_data_port;

static struct {
	const char *response, *dial_error;
	size_t available, received, packet_size, sent, fill_from;
	int dials, writes, hangups, fail_write, stall, transient, port;
	uint64_t clock;
	char outgoing[8192];
} net;
static struct {
	size_t count, stop_after, calls, stopped_at;
	int stall_after_first;
	unsigned char bytes[16];
} data;
static char reply[FOX_HTTP_MAX_REPLY + 2], error[64];

uint64_t xi_ms(void) { return net.clock; }

void *xi_tls_dial(const char *host, uint16_t port, const char *pin, int wait_ms,
                  char *err, size_t errn)
{
	assert(++net.dials == 1 && wait_ms > 0);
	assert(!strcmp(host, HOST) && port == net.port && !strcmp(pin, PIN));
	if (net.dial_error) {
		snprintf(err, errn, "%s", net.dial_error);
		return NULL;
	}
	return &net;
}

int xi_tls_write(void *conn, const void *p, size_t n)
{
	assert(conn == &net && !net.hangups && net.sent + n < sizeof(net.outgoing));
	if (++net.writes == net.fail_write)
		return 0;
	memcpy(net.outgoing + net.sent, p, n);
	net.sent += n;
	return 1;
}

long xi_tls_read(void *conn, void *p, size_t n, int wait_ms)
{
	size_t left = net.available - net.received;
	assert(conn == &net && !net.hangups && wait_ms > 0 && n);
	if (net.stall || net.transient) {
		net.clock += net.stall ? (uint64_t)wait_ms : 1;
		net.transient = 0;
		return 0;
	}
	if (!left)
		return -1;
	if (n > left)
		n = left;
	if (n > net.packet_size)
		n = net.packet_size;
	if (net.fill_from && net.received >= net.fill_from)
		memset(p, 'x', n);
	else {
		if (net.fill_from && n > net.fill_from - net.received)
			n = net.fill_from - net.received;
		memcpy(p, net.response + net.received, n);
	}
	net.received += n;
	return (long)n;
}

void xi_tls_hangup(void *conn)
{
	assert(conn == &net && ++net.hangups == 1);
}

static void reset(const char *response)
{
	test_host = HOST;
	test_pin = PIN;
	test_port = 54100;
	test_data_port = DATA_PORT;
	memset(&net, 0, sizeof(net));
	memset(&data, 0, sizeof(data));
	net.port = 54100;
	net.response = response;
	net.available = strlen(response);
	net.packet_size = net.available;
	memset(reply, 'X', sizeof(reply));
	memset(error, 'X', sizeof(error));
}

static int post(const char *path, const char *token, const char *body, size_t cap)
{
	int ok = fox_post(path, token, body, reply, cap, error, sizeof(error));
	assert(net.hangups == net.dials - (net.dial_error != NULL));
	assert(ok ? !*error : *error != 0);
	assert(ok || !cap || !*reply);
	assert(reply[cap] == 'X');
	return ok;
}

static void requests(void)
{
	char large_body[FOX_HTTP_MAX_BODY + 2];
	reset(OK);
	assert(post(REGISTER, NULL, "{}", 3));
	assert(!strcmp(reply, "{}"));
	assert(!strcmp(net.outgoing,
	               "POST " REGISTER " HTTP/1.0\r\nHost: " HOST ":54100\r\n"
	               "Content-Type: application/json\r\nAccept: application/json\r\n"
	               "Accept-Encoding: identity\r\nConnection: close\r\n"
	               "Content-Length: 2\r\n\r\n{}"));
	reset(OK);
	assert(post(REGISTER, "", "{}", 3));
	reset(OK);
	assert(post("/3ds/v1/version", NULL, "{}", 3));
	assert(!strstr(net.outgoing, "Authorization"));
	reset(OK);
	assert(post(MENU, TOKEN, "{\"q\":1}", 3));
	assert(strstr(net.outgoing, "POST " MENU " HTTP/1.0\r\n") == net.outgoing);
	assert(strstr(net.outgoing, "\r\nAuthorization: Bearer " TOKEN "\r\n"
	                            "Content-Length: 7\r\n\r\n{\"q\":1}"));
	memset(large_body, ' ', sizeof(large_body));
	large_body[0] = '{';
	large_body[1] = '}';
	large_body[FOX_HTTP_MAX_BODY + 1] = 0;
	reset(OK);
	assert(!post(MENU, TOKEN, large_body, 3) && !net.dials);
	large_body[FOX_HTTP_MAX_BODY] = 0;
	reset(OK);
	assert(post(MENU, TOKEN, large_body, 3));
	assert(strstr(net.outgoing, "\r\nContent-Length: 4096\r\n\r\n"));
}

static void invalid_requests(void)
{
#define INVALID(path, tok, body) do { reset(OK); \
	assert(!post(path, tok, body, 3) && !net.dials); } while (0)
	INVALID(NULL, TOKEN, "{}");
	INVALID("/3ds/v1/../admin", TOKEN, "{}");
	INVALID(MENU "\r\nInjected: 1", TOKEN, "{}");
	INVALID("https://elsewhere.invalid", TOKEN, "{}");
	INVALID(REGISTER, TOKEN, "{}");
	INVALID("/3ds/v1/version", TOKEN, "{}");
	INVALID("/3ds/v1/versions", "", "{}");
	INVALID(MENU, "", "{}");
	INVALID(MENU, NULL, "{}");
	INVALID(MENU, "abc", "{}");
	INVALID(MENU, TOKEN "\r\n", "{}");
	INVALID(MENU, "g123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef", "{}");
	INVALID(MENU, TOKEN, "");
	INVALID(MENU, TOKEN, NULL);
#undef INVALID
	reset(OK);
	assert(!post(MENU, TOKEN, "{}", 0) && !net.dials);
	assert(!fox_post(MENU, TOKEN, "{}", NULL, 3, NULL, 0) && !net.dials);
	reset(OK);
	test_pin = "";
	assert(!post(MENU, TOKEN, "{}", 3) && !net.dials);
	reset(OK);
	test_pin = NULL;
	assert(!post(MENU, TOKEN, "{}", 3) && !net.dials);
	reset(OK);
	test_pin = "SHA256:invalid";
	assert(!post(MENU, TOKEN, "{}", 3) && !net.dials);
	reset(OK);
	test_host = "";
	assert(!post(MENU, TOKEN, "{}", 3) && !net.dials);
	reset(OK);
	test_host = HOST "\r\nInjected";
	assert(!post(MENU, TOKEN, "{}", 3) && !net.dials);
	reset(OK);
	test_port = 0;
	assert(!post(MENU, TOKEN, "{}", 3) && !net.dials);
	reset(OK);
	test_port = 65536;
	assert(!post(MENU, TOKEN, "{}", 3) && !net.dials);
}

static void fragments(void)
{
	const char response[] = "HTTP/1.1 201 Created\r\nServer: Hub\r\n"
	                        "cOnTeNt-LeNgTh:\t12 \r\nContent-Encoding: Identity\r\n"
	                        "\r\n{\"ok\":false}";
	static char large[FOX_HTTP_MAX_REPLY + 128];
	size_t i;
	int head;
	for (i = 1; i <= sizeof(response); ++i) {
		reset(response);
		net.packet_size = i;
		net.transient = 1;
		assert(post(MENU, TOKEN, "{}", 13));
		assert(!strcmp(reply, "{\"ok\":false}"));
	}
	reset("HTTP/1.1 204 No Content\r\n\r\n");
	assert(post(MENU, TOKEN, "{}", 1) && !*reply);
	head = snprintf(large, sizeof(large), "HTTP/1.0 200 OK\r\nContent-Length: %u\r\n\r\n",
	                FOX_HTTP_MAX_REPLY);
	assert(head > 0);
	memset(large + head, 'x', FOX_HTTP_MAX_REPLY);
	reset(large);
	assert(post(MENU, TOKEN, "{}", FOX_HTTP_MAX_REPLY + 1));
	assert(strlen(reply) == FOX_HTTP_MAX_REPLY && !memcmp(reply, large + head, strlen(reply)));
	reset(large);
	assert(!post(MENU, TOKEN, "{}", FOX_HTTP_MAX_REPLY));
	memset(large, 'x', 4200);
	large[4200] = 0;
	reset(large);
	assert(!post(MENU, TOKEN, "{}", 3));
}

static void bad_responses(void)
{
	const char *bad[] = {
		"", "HTTP/1.0 200", "HTTP/1.0 200 OK\r\n\r\n{}",
		"HTTP/1.1 2000 OK\r\nContent-Length: 2\r\n\r\n{}",
		"HTTP/2 200 OK\r\nContent-Length: 2\r\n\r\n{}",
		"HTTP/1.0 200 OK\nJunk\r\nContent-Length: 2\r\n\r\n{}",
		"HTTP/1.0 200 OK\r\nContent-Length: 3\r\n\r\n{}",
		"HTTP/1.0 200 OK\r\nContent-Length: 1\r\n\r\n{}",
		"HTTP/1.0 200 OK\r\nContent-Length: 2\r\nContent-Length: 2\r\n\r\n{}",
		"HTTP/1.0 200 OK\r\nContent-Length: -1\r\n\r\n{}",
		"HTTP/1.0 200 OK\r\nContent-Length: 2junk\r\n\r\n{}",
		"HTTP/1.0 200 OK\r\nContent-Length: 9999999999999999999999999\r\n\r\n{}",
		"HTTP/1.0 200 OK\r\nContent-Length: 2\r\nTransfer-Encoding: chunked\r\n\r\n{}",
		"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nContent-Encoding: gzip\r\n\r\n{}",
		"HTTP/1.1 302 Found\r\nLocation: https://elsewhere.invalid\r\nContent-Length: 0\r\n\r\n"
	};
	char nul_response[] = OK;
	size_t i;
	for (i = 0; i < sizeof(bad) / sizeof(*bad); ++i) {
		reset(bad[i]);
		assert(!post(MENU, TOKEN, "{}", 16));
	}
	reset(OK);
	assert(!post(MENU, TOKEN, "{}", 2));
	reset(nul_response);
	nul_response[sizeof(nul_response) - 2] = 0;
	assert(!post(MENU, TOKEN, "{}", 3));
	reset(OK);
	net.response = nul_response;
	net.packet_size = 1;
	assert(!post(MENU, TOKEN, "{}", 3));
	assert(!reply[1] && !reply[2]);
}

static void failures(void)
{
	static const char invalid[] = "{\"ok\":false,\"code\":\"unsafe text\"}";
	char status[256];
	int i;
	snprintf(status, sizeof(status), "HTTP/1.0 403 Denied\r\nContent-Length: %u\r\n\r\n%s",
	         (unsigned)strlen(REJECTED), REJECTED);
	reset(status);
	net.packet_size = 1;
	assert(!post(MENU, TOKEN, "{}", 1) && !strcmp(error, "invalid_code"));
	reset(status);
	assert(!post(MENU, TOKEN, "{}", 1) && !strcmp(error, "invalid_code"));
	snprintf(status, sizeof(status), "HTTP/1.0 500 Error\r\nContent-Length: %u\r\n\r\n%s",
	         (unsigned)strlen(invalid), invalid);
	reset(status);
	assert(!post(MENU, TOKEN, "{}", 16) && !strcmp(error, "HTTP 500"));
	reset(OK);
	net.dial_error = "pin";
	assert(!post(MENU, TOKEN, "{}", 3) && !net.sent && !strcmp(error, "Hub pin mismatch"));
	reset(OK);
	net.dial_error = "untrusted raw text";
	assert(!post(MENU, TOKEN, "{}", 3) && !net.sent && !strstr(error, "untrusted"));
	for (i = 1; i <= 2; ++i) {
		reset(OK);
		net.fail_write = i;
		assert(!post(MENU, TOKEN, "{}", 3) && net.writes == i);
	}
	reset(OK);
	net.stall = 1;
	assert(!post(MENU, TOKEN, "{}", 3) && !strcmp(error, "Hub read timeout"));
	reset(OK);
	assert(fox_post(MENU, TOKEN, "{}", reply, 3, NULL, 0));
	reset(OK);
	assert(!fox_post(MENU, "", "{}", reply, 3, error, 1) && !*error && error[1] == 'X');
}

static int collect(void *ctx, const unsigned char *p, size_t n)
{
	assert(ctx == &data && !net.hangups && !data.stopped_at);
	assert(p && n && n <= 4096);
	if (data.count + n <= sizeof(data.bytes))
		memcpy(data.bytes + data.count, p, n);
	data.count += n;
	if (++data.calls == data.stop_after) {
		data.stopped_at = net.received;
		return 0;
	}
	if (data.stall_after_first)
		net.stall = 1;
	return 1;
}

static int get(const char *path, unsigned long offset, unsigned long total)
{
	int ok;
	net.port = DATA_PORT;
	ok = fox_get_data(path, offset, total, collect, &data, error, sizeof(error));
	assert(net.hangups == net.dials - (net.dial_error != NULL));
	assert(ok ? !*error : *error != 0);
	assert(net.writes <= 1 && !strstr(net.outgoing, "Authorization"));
	assert(!data.stopped_at || net.received == data.stopped_at);
	return ok;
}

static void data_requests(void)
{
	const char binary[] = "HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\n\0\xff\r\n";
	char response[256];
	size_t i;
	reset(OK);
	test_port = 0;
	assert(get(MANIFEST, 0, 0) && data.count == 2 && !memcmp(data.bytes, "{}", 2));
	assert(!strcmp(net.outgoing, "GET " MANIFEST " HTTP/1.1\r\nHost: " HOST ":54101\r\n"
	               "Accept-Encoding: identity\r\nConnection: close\r\n\r\n"));
	for (i = 1; i < sizeof(binary); ++i) {
		reset(binary);
		net.available = sizeof(binary) - 1;
		net.packet_size = i;
		net.transient = 1;
		assert(get(FILE_PATH, 0, 4) && data.count == 4 && !memcmp(data.bytes, "\0\xff\r\n", 4));
		assert(!strstr(net.outgoing, "Range:"));
	}
	reset(PART RANGE "\r\nab");
	net.packet_size = 1;
	assert(get(FILE_PATH, 3, 5) && data.count == 2 && !memcmp(data.bytes, "ab", 2));
	assert(!strcmp(net.outgoing, "GET " FILE_PATH " HTTP/1.1\r\nHost: " HOST ":54101\r\n"
	               "Accept-Encoding: identity\r\nConnection: close\r\nRange: bytes=3-\r\n\r\n"));
	snprintf(response, sizeof(response), PART "cOnTeNt-RaNgE:\tbytes %lu-%lu/%lu \r\n\r\nxy",
	         ULONG_MAX - 2, ULONG_MAX - 1, ULONG_MAX);
	reset(response);
	assert(get(FILE_PATH, ULONG_MAX - 2, ULONG_MAX) && data.count == 2);
}

static void invalid_data_requests(void)
{
#define INVALID_GET(path, offset, total) do { reset(OK); \
	assert(!get(path, offset, total) && !net.dials && !data.calls); } while (0)
	INVALID_GET(NULL, 0, 0);
	INVALID_GET("", 0, 1);
	INVALID_GET(MANIFEST, 1, 0);
	INVALID_GET(MANIFEST, 0, 2);
	INVALID_GET("/3ds/30261204_1/index.txt", 0, 0);
	INVALID_GET(MANIFEST "?key=1", 0, 0);
	INVALID_GET(REGISTER, 0, 0);
	INVALID_GET(MENU, 0, 2);
	INVALID_GET(FILE_PATH, 0, 0);
	INVALID_GET(FILE_PATH, 2, 2);
	INVALID_GET(FILE_PATH, ULONG_MAX, 2);
	INVALID_GET("/3ds/files/abc", 0, 2);
	INVALID_GET(FILE_PATH "b", 0, 2);
	INVALID_GET("/3ds/files/A123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef", 0, 2);
	INVALID_GET("/3ds/files/../" TOKEN, 0, 2);
	INVALID_GET(FILE_PATH "\r\nInjected: 1", 0, 2);
	INVALID_GET("https://hub.test.invalid" FILE_PATH, 0, 2);
#undef INVALID_GET
	reset(OK);
	assert(!fox_get_data(MANIFEST, 0, 0, NULL, NULL, NULL, 0) && !net.dials);
	test_data_port = 0;
	assert(!get(MANIFEST, 0, 0) && !net.dials);
	test_data_port = 65536;
	assert(!get(MANIFEST, 0, 0) && !net.dials);
	reset(OK);
	test_pin = "";
	assert(!get(MANIFEST, 0, 0) && !net.dials);
	reset(OK);
	test_host = HOST "\r\nOther: 1";
	assert(!get(MANIFEST, 0, 0) && !net.dials);
}

static void bad_data_responses(void)
{
	const char *bad[] = {
		"HTTP/1.0 200 OK\r\n\r\n{}",
		"HTTP/1.0 200 OK\r\nContent-Length: 0\r\n\r\n",
		"HTTP/1.0 200 OK\r\nContent-Length: 8388609\r\n\r\nx",
		"HTTP/1.0 200 OK\r\nContent-Length: 18446744073709551618\r\n\r\n{}",
		"HTTP/1.0 200 OK\r\nContent-Length: 2\r\nContent-Length: 2\r\n\r\n{}",
		"HTTP/1.0 200 OK\r\nContent-Length: 2\r\nTransfer-Encoding: chunked\r\n\r\n{}",
		"HTTP/1.0 200 OK\r\nContent-Length: 2\r\nContent-Encoding: gzip\r\n\r\n{}",
		"HTTP/1.0 200 OK\r\nContent-Length: 2\r\n" RANGE "\r\n{}",
		"HTTP/1.0 200 OK\r\nContent-Length: 1\r\n\r\n{}",
		"HTTP/1.0 204 No Content\r\n\r\n",
		"HTTP/1.1 302 Found\r\nLocation: https://elsewhere.invalid\r\nContent-Length: 2\r\n\r\n{}",
		PART RANGE "\r\n{}"
	};
	const char *bad_range[] = {
		OK, PART "\r\nab", PART RANGE RANGE "\r\nab",
		PART "Content-Range: bytes 2-3/5\r\n\r\nab",
		PART "Content-Range: bytes 3-3/5\r\n\r\nab",
		PART "Content-Range: bytes 3-4/6\r\n\r\nab",
		PART "Content-Range: bytes 3-4/*\r\n\r\nab",
		PART "Content-Range: bytes 3-4/5junk\r\n\r\nab",
		"HTTP/1.1 206 Partial Content\r\nContent-Length: 1\r\n" RANGE "\r\na"
	};
	size_t i;
	char nul_header[] = OK;
	for (i = 0; i < sizeof(bad) / sizeof(*bad); ++i) {
		reset(bad[i]);
		assert(!get(MANIFEST, 0, 0) && !data.calls);
	}
	for (i = 0; i < sizeof(bad_range) / sizeof(*bad_range); ++i) {
		reset(bad_range[i]);
		assert(!get(FILE_PATH, 3, 5) && !data.calls);
	}
	reset(OK);
	assert(!get(FILE_PATH, 0, 3) && !data.calls);
	reset("HTTP/1.0 200 OK\r\nContent-Length: 4294967298\r\n\r\n{}");
	assert(!get(FILE_PATH, 0, 2) && !data.calls);
	reset(nul_header);
	nul_header[16] = 0;
	assert(!get(FILE_PATH, 0, 2) && !data.calls);
	reset("HTTP/1.1 416 Range Not Satisfiable\r\nContent-Length: 0\r\n\r\n");
	assert(!get(FILE_PATH, 3, 5) && !data.calls && !strcmp(error, "HTTP 416"));
}

static void streaming(void)
{
	const char *large = "HTTP/1.1 200 OK\r\nContent-Length: 8388608\r\n\r\n";
	size_t i;
	reset(large);
	net.fill_from = net.available;
	net.available += 8388608;
	net.packet_size = 4096;
	assert(get(MANIFEST, 0, 0) && data.count == 8388608 && data.calls == 2048);
	reset("HTTP/1.1 200 OK\r\nContent-Length: 8388609\r\n\r\n");
	net.fill_from = net.available;
	net.available += 8388609;
	net.packet_size = 4096;
	assert(get(FILE_PATH, 0, 8388609) && data.count == 8388609 && data.calls == 2049);
	for (i = 1; i <= 2; ++i) {
		reset(large);
		net.fill_from = net.available;
		net.available += 8388608;
		net.packet_size = 4096;
		data.stop_after = i;
		assert(!get(FILE_PATH, 0, 8388608) && data.calls == i && net.received < net.available);
		assert(!strcmp(error, "Download stopped"));
	}
	reset(OK);
	data.stop_after = 1;
	assert(!get(MANIFEST, 0, 0) && data.calls == 1);
	reset("HTTP/1.0 200 OK\r\nContent-Length: 3\r\n\r\nab");
	assert(!get(FILE_PATH, 0, 3) && data.count == 2 && !strcmp(error, "Incomplete Hub response"));
	reset(OK);
	net.packet_size = 1;
	data.stall_after_first = 1;
	assert(!get(FILE_PATH, 0, 2) && data.count == 1 && !strcmp(error, "Hub read timeout"));
	reset(OK);
	net.dial_error = "pin";
	assert(!get(MANIFEST, 0, 0) && !net.sent && !strcmp(error, "Hub pin mismatch"));
	reset(OK);
	net.fail_write = 1;
	assert(!get(MANIFEST, 0, 0) && !data.calls);
	reset(OK);
	net.stall = 1;
	assert(!get(MANIFEST, 0, 0) && !data.calls && !strcmp(error, "Hub read timeout"));
	reset(OK);
	assert(get(FILE_PATH, 0, 2) && data.count == 2);
	reset(OK);
	net.port = DATA_PORT;
	assert(fox_get_data(MANIFEST, 0, 0, collect, &data, NULL, 0) && net.hangups == 1);
	reset(OK);
	assert(!fox_get_data(FILE_PATH, 0, 0, collect, &data, error, 1) && !*error && error[1] == 'X');
}

int main(void)
{
	requests();
	invalid_requests();
	fragments();
	bad_responses();
	failures();
	data_requests();
	invalid_data_requests();
	bad_data_responses();
	streaming();
	puts("fox_http host tests passed");
	return 0;
}
