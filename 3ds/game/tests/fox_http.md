# Hub transport checks

Run `python tests/run_fox_http.py` from the folder containing `fox_http.c`.
Use a C11 compiler on PATH. In a Visual Studio Developer Command Prompt
run `python -B tests/run_fox_http.py`. On Linux or macOS run
`CC=cc python3 -B tests/run_fox_http.py` or substitute GCC or Clang.
The script builds a temporary copy with fake xinet functions and a synthetic
configuration. It makes no network requests. It exercises request formatting,
pin and input validation, fragmented reads, length limits, HTTP status handling,
connection failures, binary chunks, resumed downloads, cancellation and
timeouts. Live TLS, memory pressure on a 3DS and rendering during
network activity require separate device tests.

## JSON POST

- Build the C source beside `fox_config.h` and link the existing xinet socket
  implementation. Use the configured Hub hostname or IPv4 literal, integer
  port and the public unpadded `SHA256:` SPKI pin required by xinet.
- After sockets are ready, call from a network worker. Calls are synchronous.
  The dial passes an 8 second connect timeout to xinet. A 15 second budget
  covers response reads. DNS, TLS negotiation, writes and individual TLS
  records can block inside xinet beyond those timeouts.
- Use a path under `/3ds/v1/` and a UTF-8 JSON C string of 1 to 4,096 bytes.
  Registration and the version check use `/3ds/v1/device/register` and
  `/3ds/v1/version` with a null or empty token.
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

## Public data GET

Call `fox_get_data` synchronously from a worker after socket initialization.
The request uses the existing Hub host and pin with a separate
`FOX_DATA_PORT`. Zero disables the endpoint. There is no fallback to
`FOX_PORT`, account registration or bearer token.

- For the index, use `/3ds/<FOX_CLIENT>/index.txt` with both offset and
  total zero. The size must be 1 byte through 8 MiB.
- For a file, use `/3ds/files/<digest>` with exactly 64 lowercase hex
  characters. Set total to its full size and offset to the number of
  bytes already held. Offset zero requires HTTP 200 without Content-Range.
  A positive offset below total requests the remaining bytes and requires
  HTTP 206 with the exact start, inclusive end and total.
- Both require a single Content-Length and uncompressed data. The header
  budget is 15 seconds. Each subsequent payload read has a 15-second idle
  budget. No redirects or automatic retries occur.
- The sink receives borrowed binary chunks of at most 4 KiB. Return 1 to
  continue or 0 to stop immediately. A failed transfer may have delivered
  a prefix. Track successful writes in the caller, verify the complete
  file against the index and publish it only after verification.
