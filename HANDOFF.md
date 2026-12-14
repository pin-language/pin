# HANDOFF — state as of 2026-12-14 (0.10.0 released 2026-12-14)

**0.10.0 is released** (2026-12-14, the owner asked for it): pin-language/pin#6 and pin-language/docs#5 merged into
`release/v0.1.0`, with annotated tags `v0.10.0` on the merge commits (pin `1eaff75`, docs `d30c170`). CI passed on
macOS and Ubuntu, including the sanitizers and the Linux leak check. Contents: WebSocket, `smtp_send`, text files,
escapes, `hash_hmac_hex`, `flush`, class-named modules, SQL NULL, plus the security fixes since 0.9.0 (CHANGELOG).
The README still says "do not use it in production yet": changing that is the owner's call. No GitHub Release page
or announcement (owner's steps). Tack (private) has no tags; its default branch is now `main`, kept equal to `next`.


## 0. Next session (updated 2026-11-13)

**0.9.0 is released** (2026-11-12): pin PR #2 and docs PR #1 merged `next` → `release/v0.1.0`, tag `v0.9.0` on
both merge commits (pin `ecbe1b2`, docs `1803fb0`; annotated tags, the older ones are lightweight), CI green on
the branch and the tag in both repos. Suite at release: 310 passed, `--sanitize` 318 passed. Not done, the
owner's steps: a GitHub Release page (there has never been one: 10 tags, 0 releases) and the announcement.

Review after the release (2026-11-12, asked for by the owner; nothing below is fixed yet unless it says so):
- **No outside users yet**: pin has 0 stars, 0 issues, 0 forks. Every "fresh-agent test" was our own agent.
- **Memory safety record**: three use-after-frees so far (B12, B16, closures in loops), each found late or by
  chance. `tools/fuzz_ownership.py` has no closures in it, so 0.9.0 shipped closures on hand-written tests only.
  Closed 2026-11-13 with `tools/fuzz_closures.py` (6 kinds of captured value × 8 ways to make a closure × 4
  things that happen to the value meanwhile × 23 places a closure goes): 8,064 programs under ASAN + UBSAN on
  macOS: 3,556 ran clean, 4,420 refused by the compiler, 88 panicked as designed (copy() of a `use (&...)`
  closure through a parameter), **0 sanitizer reports**. Not covered: leaks (LeakSanitizer is Linux only; the
  tool takes ~20 min, so it is not in CI), and whether it would have caught the loop use-after-free found in
  review (no commit has that bug to test against). B12 was never bisected.
- **B9** (ints wrap silently) deserves a louder warning in the README for money / quantities.
- String literals have no `\x1e`, `\u{e44}` or octal escapes (PHP has them): `"\x1e"` is the four characters as
  written, with no error. Found 2026-11-24 while writing the fuzzers (they use `chr(30)`). Either support them
  or make an unknown escape a compile error.
- `mcp` and `benchmarks` have no CI: 0.9's breaking string changes went out with no automatic check of the
  package. Checked by hand 2026-11-12: `example.pn` of pin-mcp builds with 0.9.0 and answers `initialize` and
  `tools/list`. The README's comparison table (Rust / Go / PHP / Python) was not re-measured for 0.9, only Pin.
- Repository hygiene: the default branch is still named `release/v0.1.0`; a stray remote branch
  `claude/framework-brainstorm-20c9a5`; no SECURITY.md or CONTRIBUTING; Windows and Linux arm64 untested.
- Fixed 2026-11-13: this file's header, CLAUDE.md (compiler size, types, runtime files), the CHANGELOG date,
  and the organisation page (it still said "no null yet", "closures: not in Pin", Preview 0.8).

The paragraphs below are the history of how 0.9.0 was built, oldest decisions last; where they say "on `next`,
not released" they mean before 2026-11-12.

**2026-11-09 in one place** (all on `next`, CI green on Linux and macOS for pin and tack; nothing released at that time):
null complete (steps 5–6, property narrowing, `?int` through `go`); strings ST1/ST3–ST6 (UTF-8 always, `substr`
panic, `chr` > 127 panics, `mb_*`, `grapheme_*`, case, `normalizer_normalize`; tables from Python 3.15's
unicodedata, `tools/check_unicode.py` = 0 differences); `time()`, `request_ip()`, `db_all` / `db_one`; 503 for a
full pool (B15); use-after-free in list literals (B16, found while testing; `tools/fuzz_ownership.py` added);
stack overflow = panic, not a server crash (B17); x86 SHA-NI; dead stripping (hello 148 → 54 KB). Tack:
PostgreSQL, cookie sessions + CSRF, rate limits (+ `Retry-After`), `client_ip()`, `db_all`/`db_one` columns
checked at build time. K6 measured and **not built** (1.6 µs a query, pool.md). Two fresh-agent tests (Pin
guide; Tack README): both compiled with 0–1 real errors; their doc gaps are fixed. HTTP throughput unchanged
throughout (ab: ~205k–220k req/s on /user/42). CHANGELOG "Unreleased" is grouped and ready for 0.9.0. Later the same day: ~70 PHP built-ins (str_replace,
sprintf/printf with checked formats, date, round/number_format matching PHP, in_array, array_* incl. usort /
array_map / array_filter with function names, ksort/asort, range, math), bit operators and `**`, hex/binary
literals; 189 built-ins now. Fuzzers: `tools/fuzz_ownership.py`, `fuzz_json.py`, `fuzz_http.py`; docs CI fixed (it
had tested docs `next` against released Pin since 2026-10-25).
Left (not started): ST2 `bytes`, SIMD UTF-8, loop-head cancellation (costs tight loops), transitive packages /
semver, Linux arm64 SHA path untested (no runner). Owner decisions: release 0.9.0 when, make tack public,
tack.md Q1–Q4, closures: owner took Q1–Q3 as proposed; all four steps built (1–2 on 2026-11-09, 3–4 `use (&$x)` + escaping closures on 2026-11-10; fn values are now one pointer to a block, see closures.md "As built").


**2026-12-13 — new direction (owner, option A): Tack gets a Laravel-shaped surface** (Laravel for Rust beta
came out 1 Dec 2026; Pin's pitch: Laravel's conventions without learning a new language). Built on branches
`feat/laravel-style` in pin, tack and docs: `tack new --laravel [--pg]`, `routes/api.pn` with `Route::` lines
(read by tack, not compiled), controllers / requests / middleware / models under `app/`, `tack make:*`,
`tack::Validator` (Laravel rule strings, 422 `{"message","errors"}`), per-method guards. Pin change: a module
named like its exported class gives the class by its plain name (`import app/Models/Post;` → `Post`,
`Post::find()`), in `resolve_type`. Tests: tack 67/67 incl. PostgreSQL; pin run_tests green. Design and what
is not done: docs `design/tack.md` "Laravel style (L1)". Open: list<?string> for SQL values (models write NULL
with CASE today), relationships, pagination, a build-checked query builder, a benchmark vs Laravel for Rust.
Later the same day: null SQL values (list<?string> etc.), relationships and pagination built; benchmark in
pin-language/benchmarks `laravel/` (Pin+Tack ~1.5× Laravel for Rust's req/s, 1/5 memory; its worse p99 there came from CPU contention with the
client on the same cores + no work stealing in Pin — client on 2 CPUs: Pin's p99 is lower. Open: work stealing.
Fixed: macOS accept burst landing on one worker, runtime/server.c).
Then (same day, all in tack only; docs `design/tack.md` L3–L6): queues, scheduler, cache, policies, seeders,
eager loading (L3, Pin got `flush()` and a clear error for functions named like built-ins); views as
Twig/Jinja-style `.html` compiled at build (owner chose this over Blade and over JSX-style components); mail
(log / http mailers, no SMTP) and many-to-many; password reset, e-mail verification, a typed query builder per
model (SQL from literals only, so it passes Pin's G6 rule), factories. tack 81/81 incl. PostgreSQL. All local
commits; the owner reviews and pushes. Later: whereAny (OR in parentheses), files (L7: text via multipart + a
database disk, binary only via S3 presigned URLs because strings are UTF-8), and in Pin: PHP's \x / octal /
\u{} escapes (non-UTF-8 result = compile error) and hash_hmac_hex() for SigV4. pin 351/351, tack 82/82.
Then file built-ins (owner's choice, design/files.md): file_get_contents / file_put_contents (+ FILE_APPEND,
atomic replace) / file_exists / is_file / is_dir / filesize / unlink / mkdir (-p) / scandir in runtime/files.c,
text only (non-UTF-8 file = 415), failures via throws; tests/files.pn (also under the sanitizer); Tack's Storage
got FILESYSTEM_DISK=local.
Then related tables in the query builder (whereUserName / orderByUserName, built as subqueries). tack 83/83 incl. PG.
2026-12-14 (owner: "do all of it, don't ask"): whereHas / whereDoesntHave in the builder; smtp_send() (plain SMTP
to a relay, no TLS/AUTH, design/smtp.md; Tack MAIL_MAILER=smtp builds the MIME); WebSocket: ws_start / ws_receive /
ws_send in server.c (text only, 1 MB, close codes 1002/1003/1007/1009, one reader task, design/websocket.md;
tests/server/ws.pn + a Python client in run_tests.py, ASAN clean on macOS), Tack Route::ws with an Origin check.
Open: work stealing in the scheduler; WebSocket not tried with a browser or behind a proxy; SMTP not tried
against a real relay.

**Tack M1–M6 are built** (2026-10-26 / 2026-11-08): github.com/pin-language/tack, branch `next` (its default:
the first push; the repository is **private**), local clone ../pin-tack. M1 file routing, M2 OpenAPI 3.1 from
the route types, M3 guards (deny by default) + API keys + sessions, M4 stream routes (SSE) + `deadline()`,
M5 migrations + SQL prepared against them at build time, M6 the routes as MCP tools (Streamable HTTP; checked
with the official MCP Python SDK in CI). `tests/run.py` 37 checks, CI on Linux and macOS against pin's `next`.
Fresh-agent test (Sonnet, README + AI guide only, 2026-11-08): a notes API with sessions, guards, SSE, a deadline,
OpenAPI and MCP — all worked, 2 `tack check` rounds; its gaps were fixed (fresh test database via
`tack::database()`, `tack new` writes tack.json + migrations/, a Reference section).
The generator is the `tack` command (Python, pinac's parser); compiler changes it needed: `[name]` import
paths, `Error` in modules, `ord`/`chr`/`rawurlencode`, `request_deadline()`. PostgreSQL in Tack built 2026-11-09
(`"database": {"env": "DATABASE_URL"}`: check prepares the SQL on the server in a rolled-back transaction,
tests in a fresh schema, migrations under an advisory lock; sessions use Pin's new `time()`). Cookie sessions + CSRF
check + rate limits built 2026-11-09. `db_all`/`db_one` into classes built 2026-11-09 (columns checked by `tack check`). Design and decisions: docs `design/tack.md`.

| P | what | state |
|---|---|---|
| P1 | connection pool (`design/pool.md`) | **built** for SQLite: same programs, 181k–189k req/s vs 24.6k–26.0k (one-query handler, M2). `db_pool()`, K3/K4 compile errors. Not built: K6 statement cache |
| P2 | `json_decode()` into a class | **built**: strict, paths in errors (`$.lines[1].qty: ...`), constructors run, nested classes / lists / `map<string,T>` |
| P3 | parameter defaults + `null` | **built.** Defaults 2026-10-26; `null` steps 1–4 of `design/null.md` 2026-11-08: `?string`/`?list`/`?map`/`?Class`, narrowing of variables in `class Flow` (`nonnull`), `?->`, `??`, `?? throw`, JSON. Step 5 `?int`/`?float`/`?bool` and step 6 `list<?T>`/`map<K,?T>` built 2026-11-09, through `go` tasks too. Property narrowing built 2026-11-09 (paths in `Flow.nonnull`, forgotten in `mutating()`). Tests `tests/null_*.pn`, `tests/errors/null_*.pn` |
| P4 | PostgreSQL (`design/postgres.md`) | **built** (2026-11-08): G1–G7, libpq loaded with dlopen, non-blocking, pooled, K4 rules for PostgreSQL. Tests `tests/pg/` + `tests/server/pg.pn` run when `PIN_TEST_POSTGRES` is set (CI: Linux + macOS). Local: `PIN_TEST_POSTGRES=postgres://$USER@localhost/pin_test` (Homebrew postgresql@16) |
| P5 | security built-ins | **built**: `hash`/`hash_hmac`("sha256"), `hash_equals`, `random_token`, `random_int`, `password_hash`/`password_verify` (PBKDF2-SHA256 600k) |

Fresh-agent test (Sonnet, AI guide only, 2026-10-26): sign-up/login/me API with password_hash, sessions and
json_decode; product search with optional filters (G6) and a POST with an optional field — **both compiled on the
first try, zero compile errors**, every curl case right. Its guide gaps were fixed (json_decode error forms,
storing a token's hash for database lookups).

Owner questions waiting: tack.md Q1–Q4. (postgres.md Q1–Q3: the owner chose "PostgreSQL" with the proposed
answers, 2026-11-08 — TLS through libpq yes, `db_open` of a down server panics for now, G6 yes.)

Releases (decided 2026-10-25, owner: "you decide"): **no 0.8.1**. The use-after-free fix (B12) is on
`release/v0.1.0` (new installs get it, install.sh takes HEAD) and on `next`; it ships in **0.9.0** with
P1–P5. Old tags v0.1.0–v0.8.0 stay (docs refer to those numbers). Release less often: one per set.
`release/v0.1.0` is protected now: `test (ubuntu-latest)` and `test (macos-latest)` must pass (admins may
bypass); auto-merge is allowed on the repo. Releasing 0.9.0 = PR `next` → `release/v0.1.0` (pin and docs),
VERSION, CHANGELOG heading, tags — the owner's call when.

State at the end of 2026-10-25: released **0.8.0** (pin, docs tags). On `next`, not released: `<?pin` / `?>`
ignored by the lexer, a clearer message for a missing `;` after `try ... catch { }`, the README's github.com
guide link. pin-mcp **v0.1.0** published (github.com/pin-language/mcp), checked with the official MCP Python
SDK and by Google Antigravity (`agy`), which wrote a working MCP server from the org URL alone with zero
compile errors.

Lessons from testing outside agents (keep in mind for docs):
- Chat models without tools (Gemini in the web chat) cannot open raw.githubusercontent.com and then write
  plain PHP. Agents with tools (agy, Claude) read the guide and compile on the first try.
- When agents build JSON by hand in strings they break it (missing `}`, unescaped text): docs push classes +
  `json_encode`; packages that do the protocol (pin-mcp) avoid it entirely.
- A "JSON literal inside json_encode([...]) may mix types and null" relaxation was proposed and not decided.

**Main users are AI coding agents** (owner, 2026-10-24: "nobody writes code by hand any more"). Keep
`ai-guide.md` (pin-language/docs) complete and correct for every release: it is what agents read. Error messages should
say what to write instead; `pin check --json` is the agent loop.

The language is **Pin** (was "Pina"), extension `.pn`. Entry point for users: `pin` (run/build/check/get);
the compiler itself is `pinac.py`. **Public** since 2026-10-25 in the GitHub organisation `pin-language`:
`pin` (this repo), `docs`, `benchmarks`, `.github` (the organisation page). Default branch of each is
`release/v0.1.0` (the owner's rule: never push to `main` without being told; the owner may rename it).
Install: `curl -fsSL https://raw.githubusercontent.com/pin-language/pin/HEAD/install.sh | sh` — checked on a
clean Debian container. Every release: bump `VERSION` in pinac.py, CHANGELOG, tag in `pin` and `docs`.

Outside reviews (Gemini, GPT, 2026-10-25): stale "v0.1" wording made a reviewer think modules and request
reading were missing — keep version wording out of messages ("not in Pin yet") and keep README, llms.txt and
the organisation page's Status section current with every release.

Owner's rule for every design decision, in order: **memory safety > speed > clarity > looking like PHP.**
The owner has said "decide for me, just go": make design calls by that rule, write them down, and only
ask when the rule cannot decide or a decision would change project direction.

Design specs (agreed with the owner, not all implemented): `design/` in the pin-language/docs repo (local clone: ../pin-docs) — ownership-v2, error-handling,
int-overflow, null, strings, concurrency.

## 1. What works (verified)

`python3 tests/run_tests.py` → **310 passed, 0 failed** (0.9.0; 150 at 0.6.0) on macOS arm64 (owner's MacBook) **and** on
Linux (Debian, clang 19, in Docker: `php:8.3-fpm` image + `apt-get install clang python3`).

- Everything from the first prototype (functions, int/float/bool/string, `list<T>`, ordered `map<K,V>`,
  control flow, ownership checker, ~20 PHP built-ins, HTTP/1.1 server with keep-alive + pipelining).
- **macOS**: server uses kqueue (epoll on Linux) behind a small `poll_*` interface in `runtime.c`. On
  macOS all threads share one listener (SO_REUSEPORT does not spread load there).
- **Int arithmetic**: `+ - *` wrap around (64-bit, defined). Overflow panics were built, cost up to 23%,
  and were **taken out on the owner's request** ("if something made the scores drop, cut it first").
  Kept because they cost nothing: `intdiv(INT_MIN, -1)` panics (was UB / x86 crash), `x % -1` is 0,
  `(int)` of NAN/INF/huge float panics, `intval()` of a too-big number panics. `wrapping_*()` exist.
- **Allocation sizes are checked** (`checked_size()`): `fill(2^61)` used to be a real heap overflow
  (ASAN-confirmed on the old runtime); now it panics.
- **Handler panics answer 500** and the server keeps going. Every heap block has a 16-byte header;
  during a request blocks are linked per thread, and a panic longjmps back and frees them all.
  Body is generic (`{"error":"Internal Server Error"}`), the message goes to stderr only.
- **Path-aware checking** (`class Flow` in `pinac.py`): each if-branch and loop is checked on its own
  copy of the state (assigned / moved / reachable) and the copies are merged where paths meet. Fixes B3,
  and adds *definite assignment*: using a variable that is not assigned on every path is a compile error.
  That closes a crash found while testing: `if ($c) { $xs = [1]; } echo count($xs);` read a null list
  (segfault) when `$c` was false. `break`, `continue` and `return` are followed correctly (a move just
  before `break` or `return` is fine). Tests: `tests/flow.pn`, `tests/errors/maybe_*.pn`,
  `loop_zero_times.pn`, `move_then_continue.pn`.
- ASAN+UBSAN clean on macOS and Linux (LeakSanitizer on Linux too): hello, strmap, arith, listsum, all panic tests, and both servers
  (that server claim was from before 0.7.0 and had stopped being true: see B12; servers are sanitized by `run_tests.py --sanitize` now)
  under load (pipelining, half-close, garbage, chunked bodies, ~1,450 panicking requests).

### Classes (0.5.0)

- `class`, properties, `__construct` (promoted params for scalars/strings only), methods, `$this`, `new`,
  `export class` / `mod::Name`. Objects are 8-byte-slot blocks (`pn_obj_new`); per-type `free:` / `copy:` /
  `json:` functions are generated on demand (`NEEDED`, `gen_helper`) and handed to the runtime's `*_with`
  functions — always generated wrappers, never C functions directly (UBSan `-fsanitize=function`).
- Any type nests (`list<T>` / `map<K,V>` of anything but db/rows/void). Paths: `place()` / `base_value()` /
  `assign_path()`; var-rooted list/map writes keep their old fast code (benchmark IR unchanged).
- Ownership: `mutating(root, props, ...)` is the one gate for every change (writable? foreach walking that
  path? live borrow?). `&` params pass the address of the caller's slot (`slot_over`); `foreach &` uses the
  item's address as the variable's slot. `$u = $xs[0]` (list/map/object) is a borrow var
  (`borrow_vars`); liveness is approximated with postorder node numbers from `prepare()` plus loop ranges
  and loop-top kills — conservative (may reject code that is safe, never the reverse). Changing methods
  (R6) are inferred by compiling all methods repeatedly until no new one is marked (`mod.inferring`).
  Constructor rule N5 uses pseudo-variables `$this->f` in `Flow`.
- Not built: R2's string borrow (strings still copy), null, inheritance, parameter defaults, `&` on bool
  items, `??` on container-valued entries.
- Fresh-agent test (Sonnet, ai-guide only): library system, grades with `foreach &` and `&$xs[1]`, matrix
  transpose — all correct, one compile error in total (its message gave the fix).

### AI-agent usability tests (2026-10-24)

Two fresh agents that had never seen Pin got only `ai-guide.md` (pin-language/docs) and three tasks each:
- Sonnet: order stats, word frequency top-3, JSON API (VAT, fizzbuzz map, 400/404). All correct, ≤2
  check rounds per task.
- Haiku: grades + self-written sort/median, satang ledger with rejected withdrawals, shop API with a
  query string. All correct, 4–6 check rounds per task.
No crash, hang or traceback in either. Their findings were fixed (messages for ternary types, float
index, unset on lists, PHP functions; json_encode(380.0) printing 3.8e+02; guide idioms). Repeat this
after each language change: it is the best signal for the main users.

## 2. Measured (owner's Apple M2 Mac, best of 5, pin only; full comparison in README.md)

| bench | original prototype | with overflow panics | now (panics removed) |
|---|---|---|---|
| sieve 20M | 0.049s | 0.054s | 0.045–0.050s |
| collatz 1M | 0.161s | 0.198s | 0.162s |
| pi 100M | 0.091s | 0.090s | 0.089s |
| listsum | 0.135–0.145s | 0.117–0.123s | 0.100–0.104s (faster since the allocator header change; not investigated) |

The Linux-container numbers in README.md (vs Rust/Go/PHP) are from before these changes. HTTP req/s was
not re-measured (no `wrk` on the Mac: `brew install wrk`).

## 3. Known bugs / limitations

| # | problem | where | severity |
|---|---|---|---|
| B5 | ~~headers, timeouts, connection limit~~ done in 0.6.0. No TLS / HTTP/2 by design (design/tls.md: a proxy does it) | server | security |
| B6 | `maplit` key type comes from a heuristic `expr_type_probe`; since 2026-11-09 properties, items and method results use their static type (`tests/map_keys.pn`); other expressions still default to int (a clear compile error, never wrong code) | `pinac.py` | low |
| B8 | `.ll` files are written next to sources | `pinac.py main()` | cosmetic |
| B9 | `+ - *` wrap silently (overflow panics removed for speed until check elision exists, int-overflow.md O3) | codegen | correctness |
| B10 | ~~per-thread request blocks~~ done: `struct Req` per request, `cur_req` follows the running task | `runtime.c` | done |
| B11 | Panic outside a request still `exit(1)` (correct for CLI programs) | runtime | by design |
| B12 | ~~use-after-free on every HTTP request (`request_done` / `cur_req`), crashed under load~~ fixed 2026-10-25; found by the pool measurement (pin-language/docs design/pool.md step 0). CI had not sanitized any server since 0.7.0: now `run_tests.py --sanitize` | runtime | memory safety |
| B13 | ~~HTTP/1.0 keep-alive: no `Connection: keep-alive` in the answer, so `ab -k` hung~~ fixed 2026-10-26 (test in limits) | server | low |
| B14 | ~~`password_hash` ~0.5 s~~ arm64 uses the SHA-256 instructions since 2026-11-08 (~0.04 s on M2). x86 SHA-NI built 2026-11-09 (CPUID check; `PIN_SHA_SOFTWARE=1` forces the portable code; CI step prints whether the runner has `sha_ni` and checks both; the ubuntu-latest runner has it: tests/crypto.pn 0.28 s with it, 1.22 s without, outputs equal). Untested: Linux arm64's getauxval path, no CI runner | runtime | speed |
| — | `tools/fuzz_http.py`: 1,500 mutated requests (CR/LF, NUL, non-UTF-8, broken %XX, bad Content-Length, chunked, 70 KB headers, pipelining) to the API server under ASAN + UBSAN: every one answered (200/400/404/413/431/501) or closed, server still serving, 0 reports (2026-11-09) | `runtime/server.c` | checked |
| — | `tools/fuzz_json.py`: 60,000 mutated JSON inputs through json_decode (nested classes, `?T`, `list<?int>`) and every `json_*` reader under ASAN + UBSAN: 0 reports (2026-11-09) | `runtime/jdecode.c`, `request.c` | checked |
| B16 | ~~a list literal kept a borrowed heap item (`[$maybe ?? [7]]`) or freed an owned one it had pushed (`[try f(), ...]` of lists) — use-after-free~~ fixed 2026-11-09 (`tests/literal_items.pn`). `tools/fuzz_ownership.py` (407 programs: value kinds × places incl. ?T items, ASAN + UBSAN) finds nothing else | `pinac.py listlit` | done |
| B17 | ~~a recursion too deep crashed the whole server (any request could take it down)~~ fixed 2026-11-09: guard-page fault → panic via a sigaltstack handler; xmalloc / xrealloc / printing check a per-thread `stack_limit` first so the overflow never happens inside malloc or stdio with their lock held (that variant trapped). `tests/panics/stack_overflow.pn`, `/deep` in tests/server/panics.pn | `runtime/tasks.c` | done |
| B18 | ~~`date($f, $ts)` with a year that does not fit in an int: `gmtime_r` failed, its unset fields indexed `days[]` / `months[]` out of bounds (read and printed other memory, or SEGV: the whole server, not a 500)~~ fixed 2026-11-24: panics (`tests/panics/date_range.pn`). Found by `tools/fuzz_strings.py` | `runtime/text.c` | memory safety |
| B19 | ~~HTTP client: `strtoll` / `atoi` on the response (status, Content-Length, chunk size, SSE `id:`) skip newlines and read past the end of the buffer, which is not NUL-terminated: heap-buffer-overflow read on a response that ends where the buffer ends~~ fixed 2026-11-24: `h_num()` reads only up to the line's end; a status that is not 3 digits and a chunk size with no digits are now 502. Found by `tools/fuzz_client.py`. Any server Pin calls could trigger it | `runtime/client.c` | memory safety |
| B20 | ~~`str_pad` / `mb_str_pad` with a length near INT64_MIN: `len - strlen` overflowed (UB) into a huge pad length~~ fixed 2026-11-24 (`tests/pad_extremes.pn`). Found by `tools/fuzz_strings.py`. Also `sqlite3_bind_text` took an int length (a string over 2 GB would wrap): now `bind_text64` | `runtime/text.c`, `sqlite.c` | memory safety |
| — | `tools/fuzz_strings.py` (30,000 inputs: 31 groups of string / Unicode / URL / number / date / hash built-ins, invalid UTF-8 through read_line, edge ints), `fuzz_client.py` (3,000 calls of http_get / post / stream against a fake server with mutated responses; only 127.0.0.1), `fuzz_sqlite.py` (20,000 inputs, blobs cut mid-character, JSON functions, wrong-type reads), all ASAN + UBSAN: 0 reports after B18–B20 (2026-11-24). Not in CI yet (none of the fuzzers are). PostgreSQL, `crypto.c` beyond `hash` / `password_verify`, `hub.c` and `run()` have no fuzzer | runtime | checked |
| B21 | ~~the server took header lines RFC 9112 forbids (a space before `:`, a bare LF or CR, NUL, folded lines, no colon, two `Host`, control bytes in the request line, any HTTP version): behind a proxy that reads them differently that is request smuggling (the bug class Go net/http, Rust hyper and Node each had)~~ fixed 2026-11-25: `head_bad()` refuses them with 400 (505 for HTTP/2.0) before the handler; 12 cases in run_tests. Also `is_token_char()` took NUL (strchr finds the terminator) | `runtime/server.c` | security |
| B22 | ~~map hashes were fixed (FNV + mix, no key): keys that all land in one slot can be computed offline; 20,000 of them made inserts 10x slower and it grows with n² (hash flooding, PHP CVE-2011-4885)~~ fixed 2026-11-25: random key per process, SipHash-1-3 for strings (as Rust; checked against the SipHash-2-4 reference vectors with the rounds changed), a keyed mix for ints (cheaper, as Go; not proven like SipHash). Map microbench: string keys same speed, int keys ~10% slower; no official benchmark uses maps. Iteration order unchanged | `runtime/values.c` | security |
| B23 | ~~http_get & co. connected to numeric hosts the resolver reads in surprising ways (`0x7f.1`, `2130706433`, `127.1`; `0177.0.0.1` is 177.0.0.1 on macOS, 127.0.0.1 on Linux) and took service names as ports (Go CVE-2021-29923, Rust CVE-2021-29922)~~ fixed 2026-11-25: a host ending in a digit must be a plain a.b.c.d without leading zeros, port digits 1-65535, else 400 (`tests/client_urls.pn`) | `runtime/client.c` | security |
| B24 | ~~malloc failing inside a handler called exit(2): one big request (e.g. a `str_replace` that grows to 10 GB) ended the whole server~~ fixed 2026-11-25: inside a request it panics (500) and the block is re-linked so cleanup frees it (`/oom` in tests/server/panics.pn). **Open:** there is no per-request memory limit (PHP `memory_limit`); on Linux overcommit a big request can still push the machine into the OOM killer | `runtime/core.c` | open (limit) |
| — | Checked 2026-11-25 against other Go/Rust bug classes, nothing found: size overflow in repeat/range/fill/pad/sprintf/substr (Rust CVE-2018-1000810 shape, ~90 cases under ASAN), JSON nesting (depth 64, iterative check), UTF-8 overlong / surrogate / > U+10FFFF (refused), `run()` (posix_spawnp, no shell; BatBadBut is Windows only), `filter_var` IP (strict) | runtime | checked |
| B15 | ~~a full pool makes `db_open()` panic (500)~~ fixed 2026-11-09: still a panic, but it answers 503 (also for a PostgreSQL server that is down): `Req.panic_status` | runtime | done |

Fixed today: B1 (Linux-only server), B2 (panic kills server), B3 (branch-blind moves), B4 (silent int
overflow), B7 (Mac bench units), and the maybe-unassigned null-list crash.

## 4. Task queue (in order)

**Next set (owner, 2026-10-25), before the web framework Tack** (status 2026-10-26 in §0: P1, P2, P5, defaults
and G6 built; null and the PostgreSQL driver not):
P1 a database connection pool that outlives requests (design/pool.md; per worker thread; decide this first, it shapes
PostgreSQL) → P2 `json_decode` into a class → P3 `null` + parameter defaults → P4 PostgreSQL on the pool with
a safe way to build filter/sort queries → P5 crypto built-ins. Then Tack M1 only, used for one real app. The
numbered list below is the older order; items 3, 4 and 7 are folded into P1–P5, strings (3) stays after P3.

1. ~~Shared control-flow analysis~~ — **done** as `class Flow` (per-path assigned/moved/live, merged at
   joins; loops require the back-edge state to be no worse than the loop head, which avoids a fixpoint).
   Still to add on top of it when the features arrive: ~~null-narrowed vars (null.md N2)~~ (built 2026-11-08 as
   `Flow.nonnull`), live borrows
   (ownership-v2 R2 — needs "last use" liveness, a backward pass over the function body), pending tasks
   (concurrency.md C1). Each is one more field in `Flow` plus its merge rule.
2. ~~Error handling~~ done in 0.6.0: `throws`, `try`, `catch`, `error(code, msg)`, handler `throws`.
   How: `fn_llret` returns `{T, ptr}`; `failing_call` / `error_branch` / `route_error` send the error to the
   innermost `Catch` (freeing temporaries past its marks) or out of the function. Catch blocks inside an
   expression set the statement's temporaries aside (`temp_stack`). The gap where owned items of a list / map literal
   leaked when a later item failed is closed (2026-11-09, with the use-after-free below).
   Owner, 2026-10-25: release cadence was too fast — batch features; work happens on branch `next`, release
   when a set is done. Next set: async (concurrency.md C1–C11).
3. ~~**Strings**~~ (strings.md) ST1/ST3/ST4 built 2026-11-09: UTF-8 at the edges (request path/body → 400,
   the rest U+FFFD), `substr` boundary panic, `chr()` > 127 panics, `mb_*`, `grapheme_*` (table from Python
   3.15's unicodedata: `tools/gen_unicode.py`, checked by `tools/check_unicode.py`). HTTP `ab -k -c 50`
   /user/42: 215k–218k req/s vs 202k–219k before. ST5 `mb_strtolower/upper` and ST6 `normalizer_normalize`
   built the same day (every code point alone + 200,000 strings equal to Python's). Binaries are linked with
   dead stripping since then (hello: 148 KB → 54 KB), so the Unicode tables cost only programs that use them.
   Left: ST2 `bytes`, SIMD validation.
4. ~~**Null**~~ (null.md) steps 1–4 built on `next` 2026-11-08. Step 5 built 2026-11-09 (`{i64, i1}`; IR of all
   51 programs unchanged). Step 6 (`list<?T>`, `map<K,?T>`) and property narrowing built 2026-11-09. Null is complete (null.md: all of N1–N8 and steps 1–6). Fresh-agent test of null done 2026-11-09
   (Sonnet, guide only: clean on the first `pin check`, all curl cases right; the guide gap on optional JSON fields fixed).
5. ~~`list<string>`~~ done in 0.2.0 (plus explode/implode/sort, query/form/JSON request helpers).
   Nested containers done in 0.5.0.
6. ~~Request headers + timeouts~~ done in 0.6.0 (`tests/server/limits.pn`: slowloris, smuggling, injection,
   connection cap). Timer: each worker keeps its connections in a list and scans it once a second.
7. ~~SQLite~~ done in 0.3.0 (`db_*`, literal-SQL rule, resources closed on panic). **PostgreSQL next**
   (owner, 2026-10-24: "SQLite first, then PostgreSQL") with the same `db_*` functions; then a full
   `json_decode`.
8. ~~Concurrency~~ done in 0.7.0 (C1–C11; see concurrency.md status for what differs). Runtime: tasks +
   scheduler + timer heap + wait_fds in runtime.c ("tasks"), Hub ("hub"), client ("HTTP client and run()").
   Compiler: go_expr / await_expr / tasks_done / task_borrows in pinac.py. TLS: decided no (owner, 2026-10-25, design/tls.md). Next ideas: loop-head
   cancellation checks, ~~stack-overflow → panic message~~ (B17), durable await (research first).
9. ~~Modules/imports~~ done in 0.4.0: `import`/`export`/`mod::fn()`, packages via `pin get` + `pin.lock`
   (commit + sha256, checked every build). Not yet: transitive package resolution (a package's own package
   imports must be `pin get`-ed by the project), package versions by semver ranges, a package index.

After each: tests for the feature and every new compile error, ASAN/UBSAN on macOS, run the suite in the
Linux container, update this file.

## 4b. Where things live (owner, 2026-10-25)

- HTTP stays in the language (server, client, Hub, SSE are tied to the scheduler and the per-request
  allocator). `runtime.c` is split into `runtime/*.c` but still built as one translation unit (object code
  identical to the single file).
- Frameworks on top (routing, middleware, auth helpers, apps like the PACT board) go in their own repos as
  Pin packages (`pin get`), not into the language. Packages are Pin source only: no C in packages.

## 5. Reproducing

- Big test round = GitHub Actions (`.github/workflows/test.yml`: the suite + sanitizers on ubuntu-latest x86_64
  and macos-latest, on every push to any branch, ~4 min). Docker Desktop on the owner's Mac hangs when the
  disk is nearly full, so it is not the release gate any more; `tools/linux_test.sh` is still there for arm64:
  the full suite + sanitizers on arm64 and x86_64 in kept images `pin-test:*`
  (built once from tools/linux/Dockerfile). Owner, 2026-10-25: run it for big rounds (before a release), not
  after every change — installing clang in a fresh container each time filled the Mac's disk.
- Tests: `python3 tests/run_tests.py` (≈2 min). Server stderr goes to `build/server_*.log` (a pipe
  nobody read filled after ~64 KB of panic lines and blocked the server: looked like a hang). Linux: run the same inside Docker (see §1).
- Sanitizers: see CLAUDE.md. On macOS use clang for the link step; LeakSanitizer only works on Linux.
- Server memory on macOS: use `footprint -p <pid>` (phys_footprint). RSS hides leaks because macOS
  compresses idle pages.
- Benchmarks vs other languages and the HTTP load test live in github.com/pin-language/benchmarks
  (`python3 cpu/run.py`, `python3 http/loadtest.py <wrk>`). On macOS there is no CPU pinning and peak
  memory for listsum varies 2x between runs — say so next to any numbers.
