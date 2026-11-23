# Security (Go language): signs in code

Go and standard library calls that violate a measure and that close it. Catalog, measures, levels, how to read — `approaches/process/security.md`, "Security tag catalog".

<a id="signs"></a>
## Signs in code

| Tag | Violates | Closes | Measure |
|---|---|---|---|
| <a id="command-injection"></a>`command-injection` | `exec.Command`/`exec.CommandContext` built from user input (concatenation, `sh -c "..."`) without an allowlist | — | `#injection` |
| <a id="ssrf"></a>`ssrf` | an `http.Client` for a URL from input with the default `Transport` (`Proxy: http.ProxyFromEnvironment`), no address check in the dialer, the default `CheckRedirect` (follows up to 10 hops) | `net.Dialer{Control: …}` checks the connected address (`netip.Addr.Unmap()` first); `Transport.Proxy = nil`; `CheckRedirect` returns `http.ErrUseLastResponse` or checks each hop; the stack's HTTP tool gets this client | `#outbound-url` |
| <a id="credential-forwarding-on-redirect"></a>`credential-forwarding-on-redirect` | a secret in an own header (`X-Api-Key`, a token header) with the default `CheckRedirect`: the client drops only `Authorization`, `Cookie`, `WWW-Authenticate`, and keeps even them for a subdomain | `CheckRedirect` without redirects or deleting secret headers when the host differs from the first request's | `#outbound-url` |
| <a id="path-traversal"></a>`path-traversal` | `os.Open`/`os.ReadFile`/`filepath.Join` with a user-supplied file name | `filepath.Clean` + check that the path does not leave the base directory | `#files` |
| <a id="insecure-deserialization"></a>`insecure-deserialization` | `json.Unmarshal`/`gob.Decode` into `interface{}`/`any` from an untrusted source followed by a `reflect`-based dynamic call | — | `#injection` |
| <a id="jwt-validation-weak"></a>`jwt-validation-weak` | `jwt.Parse` without algorithm check (allows `alg: none`) or without signature/`exp` check | — | `#auth` |
| <a id="missing-server-timeouts"></a>`missing-server-timeouts` | `&http.Server{}` without `ReadHeaderTimeout`/`ReadTimeout`; `http.ListenAndServe`/`http.Serve` (no timeouts at all); gin `r.Run()`; `io.ReadAll(r.Body)` in a middleware before `http.MaxBytesReader`; a global body limit that buffers the body in memory (`io.ReadAll` into a `bytes.Reader`) also on upload routes | `http.Server{ReadHeaderTimeout, ReadTimeout, WriteTimeout, IdleTimeout}` from config; `http.MaxBytesReader` on a request with a body (`checklist.md` #body-limit); the deadline middleware first in the chain; upload routes — a streaming limit (`http.MaxBytesReader` read in chunks), not buffering | `#server-limits` |
| <a id="destructive-db-op"></a>`destructive-db-op` | `syscall.Kill(pid, 0)` with any error read as a dead owner; databases to drop picked by `strings.HasPrefix` or `LIKE 'prefix%'`; a built database name not checked for 63 bytes | dead only on `errors.Is(err, syscall.ESRCH)`; an exact owner mark (`COMMENT ON DATABASE`) checked before `DROP`; a longer name — an error; the code under the `integration` build tag | `#destructive-db` |
| <a id="secret-in-build-artifact"></a>`secret-in-build-artifact` | CI puts a registry token, `.netrc`, a private SSH key for private Go modules into the build context; a `Dockerfile` without `.dockerignore` copies it into a layer (`COPY . .` after the secret is generated) | `.dockerignore` | `#secrets` |
| <a id="oauth-flow-weak"></a>`oauth-flow-weak` | a wrapper's pre-check narrower than the library's token extraction (checks only the header while the library also reads the query/form) | the pre-check gates on the same extraction as the library | `#oauth` |
| <a id="sensitive-data-in-logs"></a>`sensitive-data-in-logs` | a secret wrapper type masks `String` only — `%#v`, `%d`/`%x`, `json.Marshal`, `slog` print the value; a `*url.Error` from an HTTP call or `url.Parse` logged or wrapped — its text holds the whole URL (a token in the path, a DSN password) | the type masks `String`, `GoString`, `Format`, `MarshalJSON` and `LogValue`; an own error without the URL (method and error class), the original not in the text and not in `%w`; a DSN — parsed by `pgconn.ParseConfig` (its error hides the password) | `#logs` |
| <a id="weak-crypto"></a>`weak-crypto` | `md5`/`sha1` for password hashing; `math/rand` for a token/session/password | `bcrypt`/`argon2`; `crypto/rand` | `#secrets` |

## Audit perimeter

Core `audit` mode (`approaches/process/security-audit.md`), step A. No path given — the Go module root (`go.mod`), without `vendor/`, `testdata/` and generated code. Units of distribution between agents — top-level packages under `internal/` and `cmd/` (no `internal/` — top-level packages of the module): `go list ./... | grep -v /vendor/`. An SDK module with its own layout (slot `security`, «Audit perimeter») narrows it.
