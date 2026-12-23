# Hub transport checks

Run `python tests/run_fox_http.py` from the folder containing `fox_http.c`.
Use a C11 compiler on PATH, for example a Visual Studio Developer Command
Prompt, GCC or Clang. Set `CC` to a compiler executable to override detection.
The script builds a temporary copy with fake xinet functions and a synthetic
configuration. It makes no network requests. It exercises request formatting,
pin and input validation, fragmented reads, length limits, HTTP status handling,
connection failures and the shared response timeout. It does not exercise live
TLS, memory pressure on a 3DS, or rendering during network activity.

## Caller contract

- Build the C source beside `fox_config.h` and link the existing xinet socket
  implementation. Use the configured Hub hostname or IPv4 literal, integer
  port and the public unpadded `SHA256:` SPKI pin required by xinet.
- After sockets are ready, call from a network worker. Calls are synchronous.
  The dial passes an 8 second connect timeout to xinet. A 15 second budget
  covers response reads. DNS, TLS negotiation, writes and individual TLS
  records can block inside xinet beyond those timeouts.
- Use a path under `/3ds/v1/` and a UTF-8 JSON C string of 1 to 4,096 bytes.
  Registration uses `/3ds/v1/device/register` with `{}` and a null or empty token.
  Other routes require a 64-character lowercase hexadecimal bearer token.
- Allocate separate input and output buffers. Provide 16,385 bytes for the
  largest reply including NUL, preferably off the 3DS thread stack. A 64-byte
  optional error buffer fits all returned messages. Clear sensitive input and
  output buffers when finished. The transport stores nothing on disk.
- A return of 1 means the complete HTTP 2xx response arrived. Check the
  application's JSON fields separately, including `ok`. The transport does
  not parse successful JSON. It accepts length-delimited HTTP/1.0 or 1.1
  responses with no transfer coding or compression. HTTP 204 may omit the
  length when empty.
- A return of 0 leaves the reply empty. A complete 4xx or 5xx response with
  the exact compact shape `{"ok":false,"code":"invalid_code"}` returns
  `invalid_code` in the error buffer. Codes must contain 1 to 42 ASCII letters,
  digits or underscores. Other well-framed failures return a status such as
  `HTTP 403`. Local errors describe the failing step, for example
  `Hub pin mismatch` or `Hub read timeout`. No redirect or automatic retry
  takes place. After a lost response, verify a change before resubmitting it.
