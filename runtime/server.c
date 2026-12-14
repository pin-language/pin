// runtime/server.c — the HTTP/1.1 server: requests as tasks, headers, limits, Server-Sent Events, epoll / kqueue. Part of runtime.c (one translation unit: see runtime.c).

// ============================================================================ http server

typedef Str *(*Handler)(Str *method, Str *path, Str *body);
static Handler pn_user_handler;   // set by pn_serve(); the compiler passes the program's handler

void pn_http_status(int64_t s) { if (cur_req) cur_req->status = s; }

typedef struct Conn {
    int kind;               // 0 (an FdWait has 1 here: events tell them apart)
    int fd, close_after, want_out, dead;
    char *in; size_t in_len, in_cap;
    char *out; size_t out_len, out_off, out_cap;
    int64_t req_start;      // ms when the request being received began (0 = none pending)
    int64_t out_start;      // ms since a response has been waiting for the client to read it (0 = none)
    int64_t last_active;    // ms of the last completed request (for the keep-alive idle limit)
    struct Conn *prev, *next;   // the worker's open connections, scanned for timeouts
    struct Task *busy;      // the request being handled (its task may be waiting); one at a time per connection
    int orphan;             // closed while busy: freed when the request ends
    int parsing;            // inside handle_input (a request that ends right away is answered there)
    struct Conn *next_done; // requests that ended later, waiting to be answered by the worker loop
    int streaming;          // sse_start() was called: the handler writes the body itself, then the connection closes
    int ep;                 // the worker's poll set (sse_send needs it when the client reads slowly)
    // WebSocket (streaming == 2 after ws_start()): the handler's task waiting in ws_receive(), the message being
    // put together from fragments, and whether a close frame went out
    struct Task *ws_waiter;
    char *ws_msg; size_t ws_msg_len, ws_msg_cap;
    int ws_msg_op, ws_closed;
    size_t in_used;         // while handle_input starts a handler: bytes of c->in that belong to that request
} Conn;

static __thread Conn *done_conns;

// ---------------------------------------------------------------- limits (slow clients cannot hold the server)
// A request must arrive completely within PN_READ_TIMEOUT_MS of its first byte (a new connection counts as a
// request that has started: sending nothing is not a way to hold a connection), an idle keep-alive connection
// is closed after PN_IDLE_TIMEOUT_MS, a response the client does not read after PN_WRITE_TIMEOUT_MS, and at
// most PN_MAX_CONNS connections are open at once. A handler that is still working (waiting) is not timed out.
static int64_t read_timeout_ms = 15000, idle_timeout_ms = 60000, write_timeout_ms = 30000, max_conns = 10000;
static int64_t open_conns;          // all workers (atomic)
static __thread int64_t my_conns;   // this worker's open connections
static int64_t serve_nthreads = 1;  // workers serve() started

static int64_t env_ms(const char *name, int64_t dflt) {
    const char *v = getenv(name);
    if (!v || !*v) return dflt;
    char *end;
    long long n = strtoll(v, &end, 10);
    if (*end || n <= 0) { fprintf(stderr, "serve: %s must be a positive number\n", name); exit(1); }
    return (int64_t)n;
}

// ---------------------------------------------------------------- request and response headers
// The handler reads its request's headers and adds response headers through its Req (cur_req follows the
// running task); nothing is shared between requests or threads.

// The value of request header `name` (case-insensitive), trimmed; NULL if absent.
static Str *find_header(Str *name) {
    if (!cur_req || !cur_req->hdr) return NULL;
    const char *p = cur_req->hdr, *end = cur_req->hdr + cur_req->hdr_len;
    while (p < end) {
        const char *e = memmem(p, (size_t)(end - p), "\r\n", 2);
        if (!e) e = end;
        const char *colon = memchr(p, ':', (size_t)(e - p));
        if (colon && colon - p == name->len && strncasecmp(p, name->data, (size_t)name->len) == 0) {
            const char *v = colon + 1, *ve = e;
            while (v < ve && (*v == ' ' || *v == '\t')) v++;
            while (ve > v && (ve[-1] == ' ' || ve[-1] == '\t')) ve--;
            return str_from_lossy(v, ve - v);       // headers may carry other bytes: U+FFFD for them
        }
        p = e + 2;
    }
    return NULL;
}

Str *pn_request_header(Str *name) {
    Str *v = find_header(name);
    return v ? v : str_alloc(0);
}

// request_ip(): the address of the client's end of the connection ("203.0.113.7", "2001:db8::1"); "" outside a
// request. Behind a proxy on the same machine this is the proxy (127.0.0.1): see tack::client_ip().
Str *pn_request_ip(void) {
    if (!cur_req || !cur_req->conn) return str_alloc(0);
    struct sockaddr_storage sa;
    socklen_t n = sizeof sa;
    char buf[INET6_ADDRSTRLEN] = "";
    if (getpeername(((Conn *)cur_req->conn)->fd, (struct sockaddr *)&sa, &n) != 0) return str_alloc(0);
    if (sa.ss_family == AF_INET) inet_ntop(AF_INET, &((struct sockaddr_in *)&sa)->sin_addr, buf, sizeof buf);
    else if (sa.ss_family == AF_INET6) inet_ntop(AF_INET6, &((struct sockaddr_in6 *)&sa)->sin6_addr, buf, sizeof buf);
    const char *ip = strncmp(buf, "::ffff:", 7) == 0 && strchr(buf + 7, '.') ? buf + 7 : buf;   // IPv4 in IPv6
    return str_from(ip, (int64_t)strlen(ip));
}

int64_t pn_request_has_header(Str *name) {
    Str *v = find_header(name);
    if (!v) return 0;
    pn_str_free(v);
    return 1;
}

static int is_token_char(unsigned char c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || (c && strchr("!#$%&'*+-.^_`|~", c));   // c != 0: strchr finds the NUL
}

// Add a response header. A name or value that could break the header block (CR, LF and other control bytes:
// "header injection") panics, as do the headers the server writes itself.
void pn_response_header(Str *name, Str *value) {
    Req *r = cur_req;
    if (!r || !r->root) panic_msg("response_header() only works inside a serve() handler");
    if (name->len == 0) panic_msg("response_header(): empty header name");
    for (int64_t i = 0; i < name->len; i++)
        if (!is_token_char((unsigned char)name->data[i])) panic_msg("response_header(): invalid character in the header name");
    for (int64_t i = 0; i < value->len; i++) {
        unsigned char c = (unsigned char)value->data[i];
        if ((c < 0x20 && c != '\t') || c == 0x7f)
            panic_msg("response_header(): the value contains a control character (CR/LF would let it inject headers)");
    }
    static const char *const own[] = {"content-length", "connection", "transfer-encoding", "date", NULL};
    for (int i = 0; own[i]; i++)
        if ((size_t)name->len == strlen(own[i]) && strncasecmp(name->data, own[i], (size_t)name->len) == 0)
            panic_msg("response_header(): Content-Length, Connection, Transfer-Encoding and Date are set by the server");
    if (name->len == 12 && strncasecmp(name->data, "content-type", 12) == 0) r->resp_has_ctype = 1;
    size_t need = r->resp_hdr_len + (size_t)name->len + (size_t)value->len + 4;
    if (need > (64u << 10)) panic_msg("response_header(): more than 64 KB of response headers");
    if (need > r->resp_hdr_cap) {
        r->resp_hdr_cap = need * 2;
        char *p = realloc(r->resp_hdr, r->resp_hdr_cap);
        if (!p) oom();
        r->resp_hdr = p;
    }
    char *d = r->resp_hdr + r->resp_hdr_len;
    memcpy(d, name->data, (size_t)name->len); d += name->len;
    memcpy(d, ": ", 2); d += 2;
    memcpy(d, value->data, (size_t)value->len); d += value->len;
    memcpy(d, "\r\n", 2);
    r->resp_hdr_len = need;
}

static const char *reason(int64_t s) {
    switch (s) {
    case 200: return "OK"; case 201: return "Created"; case 202: return "Accepted"; case 204: return "No Content";
    case 301: return "Moved Permanently"; case 302: return "Found"; case 303: return "See Other";
    case 304: return "Not Modified"; case 307: return "Temporary Redirect"; case 308: return "Permanent Redirect";
    case 400: return "Bad Request"; case 401: return "Unauthorized"; case 402: return "Payment Required";
    case 403: return "Forbidden"; case 404: return "Not Found"; case 405: return "Method Not Allowed";
    case 406: return "Not Acceptable"; case 408: return "Request Timeout"; case 409: return "Conflict";
    case 410: return "Gone"; case 411: return "Length Required"; case 412: return "Precondition Failed";
    case 413: return "Content Too Large"; case 414: return "URI Too Long"; case 415: return "Unsupported Media Type";
    case 418: return "I'm a teapot"; case 422: return "Unprocessable Content"; case 423: return "Locked";
    case 425: return "Too Early"; case 426: return "Upgrade Required"; case 428: return "Precondition Required";
    case 429: return "Too Many Requests"; case 431: return "Request Header Fields Too Large";
    case 451: return "Unavailable For Legal Reasons";
    case 500: return "Internal Server Error"; case 501: return "Not Implemented"; case 502: return "Bad Gateway";
    case 503: return "Service Unavailable"; case 504: return "Gateway Timeout";
    case 505: return "HTTP Version Not Supported";
    default: return "Status";              // unusual codes: the number is what clients read
    }
}

// ---------------------------------------------------------------- errors (throws / try)

// An error that leaves the top level: print it and stop (error-handling.md E-R6).
__attribute__((noreturn)) void pn_uncaught(PinError *e) {
    fflush(stdout);
    fprintf(stderr, "error: %.*s (code %lld)\n", (int)e->message->len, e->message->data, (long long)e->code);
    exit(1);
}

// An error that leaves a handler: status from its code (400-599, else 500), the standard status text as the
// body, and the message only in the log — internal details never reach the client (E3).
Str *pn_handler_error(PinError *e) {
    int64_t s = e->code >= 400 && e->code <= 599 ? e->code : 500;
    cur_req->status = s;
    cur_req->resp_hdr_len = 0; cur_req->resp_has_ctype = 0;   // like a panic: none of the handler's headers
    fprintf(stderr, "error %lld: %.*s\n", (long long)e->code, (int)e->message->len, e->message->data);
    char buf[96];
    int n = snprintf(buf, sizeof buf, "{\"error\":\"%s\"}", reason(s));
    pn_str_free(e->message);
    xfree(e);
    return str_from(buf, n);
}

static void out_add(Conn *c, const char *p, size_t n) {
    if (c->out_len + n > c->out_cap) {
        c->out_cap = (c->out_len + n) * 2;
        char *p = realloc(c->out, c->out_cap);
        if (!p) oom();
        c->out = p;
    }
    memcpy(c->out + c->out_len, p, n);
    c->out_len += n;
}

static int ieq_prefix(const char *p, const char *end, const char *name) {
    size_t n = strlen(name);
    if ((size_t)(end - p) < n) return 0;
    return strncasecmp(p, name, n) == 0;
}

static const char internal_error_body[] = "{\"error\":\"Internal Server Error\"}";

typedef struct {
    Conn *c;
    Str *method, *path, *body, *resp;
    int keep;               // 0 close after, 1 keep (HTTP/1.1), 2 keep and say so (HTTP/1.0 keep-alive)
    char what[120];         // "GET /path" for the log
} RunArgs;

static void conn_free(Conn *c);

// Runs as the request's task. A panic in it (or in a task it started) frees everything the request
// allocated and becomes a 500; the panic message (already on stderr) is the only trace, so the client never
// sees internal details.
static void handler_task(void *arg) {
    RunArgs *volatile ra = arg;
    Req *volatile r = cur_req;
    jmp_buf jb;
    if (setjmp(jb)) {
        cur_jmp = NULL;
        req_kill_tasks(r);
        r->resp_hdr_len = 0; r->resp_has_ctype = 0;        // a 500 carries none of the handler's headers
        req_free_all(r);
        r->status = r->panic_status ? r->panic_status : 500;
        fprintf(stderr, "  in request %s -> %lld\n", ra->what, (long long)r->status);
        ra->resp = NULL;
        return;
    }
    cur_jmp = &jb;
    ra->resp = pn_user_handler(ra->method, ra->path, ra->body);
    cur_jmp = NULL;
    if (r->panicked) die();                     // a task it started panicked after it finished waiting
}

// ---- request deadlines (design: pin-language/docs design/tack.md T6)
// request_deadline(ms) puts the running request on this thread's list; the worker loop cancels it when the
// time comes, the same way as when the client leaves: every wait of its tasks ends, now with 504, and the
// answer is 504 whatever the handler returns afterwards. Computing loops are not interrupted (no waits).
static __thread Req *dl_head;

static void dl_unlink(Req *r) {
    if (!r->dl_linked) return;
    if (r->dl_prev) r->dl_prev->dl_next = r->dl_next; else dl_head = r->dl_next;
    if (r->dl_next) r->dl_next->dl_prev = r->dl_prev;
    r->dl_prev = r->dl_next = NULL;
    r->dl_linked = 0;
}

void pn_request_deadline(int64_t ms) {
    if (!cur_req || !cur_req->conn) return;      // outside a server request (a CLI program, a test): nothing
    if (ms < 1 || ms > 3600000) panic_msg("request_deadline(): give 1 to 3600000 milliseconds");
    int64_t at = now_ms() + ms;
    if (cur_req->deadline && cur_req->deadline <= at) return;   // an earlier deadline stays
    cur_req->deadline = at;
    if (!cur_req->dl_linked) {
        cur_req->dl_next = dl_head;
        if (dl_head) dl_head->dl_prev = cur_req;
        dl_head = cur_req;
        cur_req->dl_linked = 1;
    }
}

// Cancel the requests whose deadline passed; the ms until the next one, or -1.
static int64_t deadlines_fire(int64_t now) {
    int64_t next = -1;
    for (Req *r = dl_head, *nx; r; r = nx) {
        nx = r->dl_next;
        if (now >= r->deadline) {
            dl_unlink(r);
            if (!r->cancelled) {
                r->timed_out = 1;
                r->cancelled = 1;
                for (Task *t = r->tasks; t; t = t->req_next) wake_waiting(t);
            }
        } else if (next < 0 || r->deadline - now < next) {
            next = r->deadline - now;
        }
    }
    return next;
}

static const char timeout_body[] = "{\"error\":\"Gateway Timeout\"}";

// The request's task ended: write the response (unless the client is gone) and free the request.
static void request_done(Task *t) {
    RunArgs *ra = t->ctx;
    Req *r = t->req;
    Conn *c = ra->c;
    if (c->streaming) {
        if (c->streaming == 2 && !c->ws_closed && !c->orphan) out_add(c, "\x88\x02\x03\xe8", 4);   // close 1000
        c->close_after = 1;                     // the handler wrote the body; the end of the stream is a close
    } else if (!c->orphan) {
        int64_t st = r->timed_out ? 504 : r->status;
        const char *body = r->timed_out ? timeout_body : ra->resp ? ra->resp->data : internal_error_body;
        size_t blen = r->timed_out ? sizeof timeout_body - 1 : ra->resp ? (size_t)ra->resp->len : sizeof internal_error_body - 1;
        char head[160];
        int hn = snprintf(head, sizeof head, "HTTP/1.1 %lld %s\r\n%s", (long long)st, reason(st),
                          r->resp_has_ctype ? "" : "Content-Type: application/json\r\n");
        out_add(c, head, (size_t)hn);
        if (r->resp_hdr_len) out_add(c, r->resp_hdr, r->resp_hdr_len);
        hn = snprintf(head, sizeof head, "Content-Length: %lld\r\n%s\r\n", (long long)blen,
                      ra->keep == 2 ? "Connection: keep-alive\r\n" : ra->keep ? "" : "Connection: close\r\n");
        out_add(c, head, (size_t)hn);
        out_add(c, body, blen);
        if (!ra->keep) c->close_after = 1;
    }
    c->busy = NULL;
    task_unlink_req(t);
    dl_unlink(r);                               // before the free: the deadline list must not point at it
    req_free_all(r);                            // the response body, method, path, body and anything left over
    free(r->hdr); free(r->resp_hdr); free(r);
    t->req = NULL;
    if (cur_req == r) cur_req = NULL;           // we run inside t: leave_task() copies cur_req back into t->req
    free(ra);
    if (c->orphan) conn_free(c);
    else if (!c->parsing) { c->next_done = done_conns; done_conns = c; }   // answered by the worker loop
}

// Start the handler for one complete request; it may finish now or wait (then the connection waits too).
static void start_request(Conn *c, const char *line, const char *sp1, const char *sp2, const char *hdr,
                          const char *hdr_end, const char *body, int64_t blen, int keep) {
    Req *r = req_new();
    r->hdr_len = hdr_end > hdr ? (size_t)(hdr_end - hdr) : 0;     // a request may have no header lines at all
    r->hdr = malloc(r->hdr_len + 1);
    if (!r->hdr) oom();
    memcpy(r->hdr, hdr, r->hdr_len);            // the connection's buffer moves on while the handler waits
    RunArgs *ra = calloc(1, sizeof *ra);
    if (!ra) oom();
    ra->c = c; ra->keep = keep;
    snprintf(ra->what, sizeof ra->what, "%.*s", (int)(sp2 - line), line);
    cur_req = r;
    ra->method = str_from(line, sp1 - line);
    ra->path = str_from(sp1 + 1, sp2 - sp1 - 1);
    ra->body = str_from(body, blen);
    Task *t = task_spawn(handler_task, ra, TASK_STACK);
    cur_req = NULL;
    r->root = t;
    r->conn = c;
    t->ctx = ra;
    t->on_done = request_done;
    t->auto_release = 1;
    c->busy = t;
    run_ready();                                // run it now: most handlers finish without waiting
}

// Answer with an error status and close: for requests the server will not pass to the handler.
static void refuse(Conn *c, int status) {
    char msg[200];
    int n = snprintf(msg, sizeof msg,
                     "HTTP/1.1 %d %s\r\nContent-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n\r\n"
                     "{\"error\":\"%s\"}", status, reason(status), (int)strlen(reason(status)) + 12, reason(status));
    out_add(c, msg, (size_t)n);
    c->close_after = 1;
    c->in_len = 0;
}

// The request line and header lines must be exactly what RFC 9112 allows, or the request is refused before
// anything reads it: a proxy in front of Pin that parses a sloppy request differently (a space before the
// colon, a bare LF or CR, a folded line, a NUL) is how request smuggling works (Go net/http, Rust hyper and
// Node have all had such bugs). 0 = fine, else the status to answer with.
static int head_bad(const char *buf, const char *line_end, const char *sp1, const char *sp2, const char *hend) {
    if (sp1 == buf) return 400;
    for (const char *q = buf; q < sp1; q++) if (!is_token_char((unsigned char)*q)) return 400;
    if (sp2 == sp1 + 1) return 400;
    for (const char *q = sp1 + 1; q < sp2; q++) if ((unsigned char)*q <= 0x20 || *q == 0x7f) return 400;
    const char *v = sp2 + 1;
    if (line_end - v != 8 || memcmp(v, "HTTP/", 5) != 0 || v[6] != '.' || v[5] < '0' || v[5] > '9'
        || v[7] < '0' || v[7] > '9') return 400;
    if (v[5] != '1' || (v[7] != '0' && v[7] != '1')) return 505;
    int hosts = 0;
    for (const char *p = line_end + 2; p < hend;) {
        const char *e = memmem(p, (size_t)(hend + 2 - p), "\r\n", 2);
        const char *colon = p;
        while (colon < e && is_token_char((unsigned char)*colon)) colon++;
        if (colon == p || colon == e || *colon != ':') return 400;     // no name, a space before ':', a fold
        for (const char *q = colon + 1; q < e; q++) {
            unsigned char ch = (unsigned char)*q;
            if ((ch < 0x20 && ch != '\t') || ch == 0x7f) return 400;  // bare CR or LF, NUL, other controls
        }
        if (colon - p == 4 && strncasecmp(p, "host", 4) == 0 && ++hosts > 1) return 400;
        p = e + 2;
    }
    return 0;
}

// Parse and answer the complete requests in the input buffer, one at a time. -1 = close the connection.
static int handle_input(Conn *c) {
    size_t off = 0;
    c->parsing = 1;
    while (!c->close_after && !c->busy) {
        char *buf = c->in + off;
        size_t avail = c->in_len - off;
        char *hend = memmem(buf, avail, "\r\n\r\n", 4);
        if (!hend) {
            if (avail > 65536) { refuse(c, 431); c->parsing = 0; return 0; }
            break;
        }
        if (hend - buf > 65536) { refuse(c, 431); c->parsing = 0; return 0; }   // also when it arrived in one read
        char *line_end = memmem(buf, (size_t)(hend - buf) + 2, "\r\n", 2);
        char *sp1 = memchr(buf, ' ', (size_t)(line_end - buf));
        char *sp2 = sp1 ? memchr(sp1 + 1, ' ', (size_t)(line_end - sp1 - 1)) : NULL;
        if (!sp2) { refuse(c, 400); c->parsing = 0; return 0; }
        int hb = head_bad(buf, line_end, sp1, sp2, hend);
        if (hb) { refuse(c, hb); c->parsing = 0; return 0; }
        int http10 = (line_end - sp2 - 1 == 8) && memcmp(sp2 + 1, "HTTP/1.0", 8) == 0;
        int keep = !http10;
        int64_t clen = 0;
        int seen_len = 0, bad = 0;
        for (char *p = line_end + 2; p < hend && !bad;) {
            char *e = memmem(p, (size_t)(hend + 2 - p), "\r\n", 2);
            if (ieq_prefix(p, e, "content-length:")) {
                // only digits, and one value: anything else is how request smuggling starts (RFC 9112 6.3)
                char *v = p + 15, *ve = e;
                while (v < ve && (*v == ' ' || *v == '\t')) v++;
                while (ve > v && (ve[-1] == ' ' || ve[-1] == '\t')) ve--;
                int64_t n = 0;
                if (v == ve || ve - v > 12) bad = 400;
                for (char *d = v; d < ve && !bad; d++) {
                    if (*d < '0' || *d > '9') bad = 400;
                    else n = n * 10 + (*d - '0');
                }
                if (!bad && seen_len && n != clen) bad = 400;
                clen = n; seen_len = 1;
            } else if (ieq_prefix(p, e, "transfer-encoding:")) {
                bad = 501;                            // chunked bodies are not supported: refuse, never guess
            } else if (ieq_prefix(p, e, "connection:")) {
                char *v = p + 11; while (*v == ' ') v++;
                if (ieq_prefix(v, e, "close")) keep = 0;
                else if (ieq_prefix(v, e, "keep-alive")) keep = http10 ? 2 : 1;   // 2: HTTP/1.0 must be told
            }
            p = e + 2;
        }
        if (!bad && clen > (64 << 20)) bad = 413;
        if (bad) { refuse(c, bad); c->parsing = 0; return 0; }
        size_t hlen = (size_t)(hend - buf) + 4;
        if (avail < hlen + (size_t)clen) break;      // body not complete yet
        if (!utf8_valid(buf, sp2 - buf) || !utf8_valid(hend + 4, clen)) {   // strings are UTF-8 (strings.md ST1)
            refuse(c, 400); c->parsing = 0; return 0;
        }
        c->in_used = off + hlen + (size_t)clen;
        start_request(c, buf, sp1, sp2, line_end + 2, hend, hend + 4, clen, keep);
        off += hlen + (size_t)clen;
        if (!c->in_used) off = 0;                    // ws_start() already removed the request from c->in
    }
    if (off) { memmove(c->in, c->in + off, c->in_len - off); c->in_len -= off; }
    c->in_used = 0;
    c->parsing = 0;
    return 0;
}

// 1 = everything written, 0 = would block, -1 = error
static int flush_out(Conn *c) {
    while (c->out_off < c->out_len) {
        ssize_t n = write(c->fd, c->out + c->out_off, c->out_len - c->out_off);
        if (n > 0) { c->out_off += (size_t)n; continue; }
        if (n < 0 && errno == EINTR) continue;
        if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) return 0;
        return -1;
    }
    c->out_off = c->out_len = 0;
    return 1;
}

// ---------------------------------------------------------------- server-sent events (a stream from a handler)
static void poll_want_out(int p, Conn *c, int on);

// The connection of the running handler, or NULL with *err set.
static Conn *sse_conn(PinError **err) {
    Conn *c = cur_req ? cur_req->conn : NULL;
    if (!c) panic_msg("sse_*() only works inside a serve() handler");
    if (c->orphan || cur_req->cancelled) { *err = make_error(499, "the client closed the stream"); return NULL; }
    return c;
}

static PinError *sse_flush(Conn *c) {
    int f = flush_out(c);
    if (f < 0) { cur_req->cancelled = 1; return make_error(499, "the client closed the stream"); }
    if (f == 0) {
        if (!c->want_out) { c->want_out = 1; poll_want_out(c->ep, c, 1); }
        if (!c->out_start) c->out_start = now_ms();
        if (c->out_len > ((size_t)1 << 20)) return make_error(503, "the client reads the stream too slowly");
    } else c->out_start = 0;
    return NULL;
}

void *pn_sse_start(void) {
    PinError *err = NULL;
    Conn *c = sse_conn(&err);
    if (!c) return err;
    if (c->streaming) panic_msg("sse_start(): the stream has already started");
    char head[256];
    int n = snprintf(head, sizeof head, "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-store\r\n"
                     "X-Accel-Buffering: no\r\n");
    out_add(c, head, (size_t)n);
    if (cur_req->resp_hdr_len) out_add(c, cur_req->resp_hdr, cur_req->resp_hdr_len);
    out_add(c, "Connection: close\r\n\r\n", 21);
    c->streaming = 1;
    return sse_flush(c);
}

static void *sse_write(int64_t id, Str *data, int comment) {
    PinError *err = NULL;
    Conn *c = sse_conn(&err);
    if (!c) return err;
    if (!c->streaming) panic_msg("call sse_start() before sending events");
    if (c->streaming == 2) panic_msg("sse_send(): this request is a WebSocket (use ws_send)");
    char buf[32];
    if (id >= 0) { int n = snprintf(buf, sizeof buf, "id: %lld\n", (long long)id); out_add(c, buf, (size_t)n); }
    const char *p = data->data, *e = data->data + data->len;
    do {                                        // one "data:" line per line of the text (SSE framing)
        const char *nl = memchr(p, '\n', (size_t)(e - p));
        const char *end = nl ? nl : e;
        if (end > p && end[-1] == '\r') end--;
        out_add(c, comment ? ": " : "data: ", comment ? 2 : 6);
        out_add(c, p, (size_t)(end - p));
        out_add(c, "\n", 1);
        p = nl ? nl + 1 : e;
    } while (p < e);
    out_add(c, "\n", 1);
    return sse_flush(c);
}

void *pn_sse_send(Str *data) { return sse_write(-1, data, 0); }
void *pn_sse_send_id(int64_t id, Str *data) { return sse_write(id < 0 ? 0 : id, data, 0); }
void *pn_sse_comment(Str *text) { return sse_write(-1, text, 1); }

// ---------------------------------------------------------------- WebSocket (RFC 6455), text messages only
// ws_start() answers the upgrade (101); then the handler's task reads messages with ws_receive($ms) and any task of
// the request writes with ws_send($text). Strings are UTF-8 (ST1), so a binary message closes the socket (1003)
// and a text message that is not UTF-8 too (1007). A message is at most 1 MB (1009). Pings get their pong.

static uint32_t sha1_rol(uint32_t x, int n) { return (x << n) | (x >> (32 - n)); }

// SHA-1 of a short input (the handshake key + GUID only: SHA-1 is not used for anything secret here)
static void sha1(const unsigned char *msg, size_t len, unsigned char out[20]) {
    uint32_t h[5] = {0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0};
    unsigned char block[64];
    size_t total = ((len + 8) / 64 + 1) * 64;
    for (size_t off = 0; off < total; off += 64) {
        for (size_t i = 0; i < 64; i++) {
            size_t k = off + i;
            block[i] = k < len ? msg[k] : k == len ? 0x80 : 0;
        }
        if (off + 64 == total) {
            uint64_t bits = (uint64_t)len * 8;
            for (int i = 0; i < 8; i++) block[63 - i] = (unsigned char)(bits >> (8 * i));
        }
        uint32_t w[80];
        for (int i = 0; i < 16; i++) w[i] = (uint32_t)block[4 * i] << 24 | (uint32_t)block[4 * i + 1] << 16 | (uint32_t)block[4 * i + 2] << 8 | block[4 * i + 3];
        for (int i = 16; i < 80; i++) w[i] = sha1_rol(w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16], 1);
        uint32_t a = h[0], b = h[1], c = h[2], d = h[3], e = h[4];
        for (int i = 0; i < 80; i++) {
            uint32_t f, k;
            if (i < 20) { f = (b & c) | (~b & d); k = 0x5A827999; }
            else if (i < 40) { f = b ^ c ^ d; k = 0x6ED9EBA1; }
            else if (i < 60) { f = (b & c) | (b & d) | (c & d); k = 0x8F1BBCDC; }
            else { f = b ^ c ^ d; k = 0xCA62C1D6; }
            uint32_t t = sha1_rol(a, 5) + f + e + k + w[i];
            e = d; d = c; c = sha1_rol(b, 30); b = a; a = t;
        }
        h[0] += a; h[1] += b; h[2] += c; h[3] += d; h[4] += e;
    }
    for (int i = 0; i < 5; i++) for (int j = 0; j < 4; j++) out[4 * i + j] = (unsigned char)(h[i] >> (24 - 8 * j));
}

static Conn *ws_conn(PinError **err, int started) {
    Conn *c = cur_req ? cur_req->conn : NULL;
    if (!c) panic_msg("ws_*() only works inside a serve() handler");
    if (started && c->streaming != 2) panic_msg("call ws_start() first");
    if (c->orphan || cur_req->cancelled || c->ws_closed) {
        *err = make_error(cur_req->timed_out ? 504 : 499, "the client closed the WebSocket");
        return NULL;
    }
    return c;
}

// The client is gone or broke the rules: every task of the request stops waiting (as when a client leaves).
static void ws_end_request(void) {
    cur_req->cancelled = 1;
    for (Task *t = cur_req->tasks; t; t = t->req_next) if (t != cur_task) wake_waiting(t);
}

static void ws_frame_out(Conn *c, int op, const char *p, size_t n) {
    unsigned char h[10];
    size_t hn = 2;
    h[0] = (unsigned char)(0x80 | op);
    if (n < 126) h[1] = (unsigned char)n;
    else if (n < 65536) { h[1] = 126; h[2] = (unsigned char)(n >> 8); h[3] = (unsigned char)n; hn = 4; }
    else { h[1] = 127; for (int i = 0; i < 8; i++) h[2 + i] = (unsigned char)((uint64_t)n >> (56 - 8 * i)); hn = 10; }
    out_add(c, (const char *)h, hn);
    if (n) out_add(c, p, n);
}

// Close with `code`, end the request's waits, and return an error for the handler.
static PinError *ws_fail(Conn *c, int code, int64_t err_code, const char *why) {
    if (!c->ws_closed) {
        char b[2] = {(char)(code >> 8), (char)(code & 0xff)};
        ws_frame_out(c, 8, b, 2);
        c->ws_closed = 1;
        flush_out(c);
    }
    ws_end_request();
    return make_error(err_code, why);
}

// A request header's value (copied out of the request; NULL if absent)
static Str *ws_header(const char *name) {
    Str *n = str_from(name, (int64_t)strlen(name));
    Str *v = find_header(n);
    pn_str_free(n);
    return v;
}

static int ws_has_token(Str *v, const char *tok) {        // "keep-alive, Upgrade" contains "upgrade"
    if (!v) return 0;
    size_t tl = strlen(tok);
    for (const char *p = v->data, *e = v->data + v->len; p < e;) {
        while (p < e && (*p == ' ' || *p == ',' || *p == '\t')) p++;
        const char *q = p;
        while (q < e && *q != ',') q++;
        const char *qe = q;
        while (qe > p && (qe[-1] == ' ' || qe[-1] == '\t')) qe--;
        if ((size_t)(qe - p) == tl && strncasecmp(p, tok, tl) == 0) return 1;
        p = q;
    }
    return 0;
}

static void ws_take(Conn *c, size_t n);

void *pn_ws_start(void) {
    PinError *err = NULL;
    Conn *c = ws_conn(&err, 0);
    if (!c) return err;
    if (c->streaming) panic_msg("ws_start(): the response has already started");
    Str *up = ws_header("Upgrade"), *conn = ws_header("Connection"), *ver = ws_header("Sec-WebSocket-Version"),
        *key = ws_header("Sec-WebSocket-Key");
    int ok = ws_has_token(up, "websocket") && ws_has_token(conn, "upgrade") && ver && ver->len == 2
             && memcmp(ver->data, "13", 2) == 0 && key && key->len == 24 && key->data[22] == '=' && key->data[23] == '=';
    for (int i = 0; ok && i < 22; i++) {
        char ch = key->data[i];
        if (!((ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z') || (ch >= '0' && ch <= '9') || ch == '+' || ch == '/')) ok = 0;
    }
    char accept_in[60 + 1];
    if (ok) { memcpy(accept_in, key->data, 24); memcpy(accept_in + 24, "258EAFA5-E914-47DA-95CA-C5AB0DC85B11", 36); }
    pn_str_free(up); pn_str_free(conn); pn_str_free(ver); pn_str_free(key);
    if (!ok) return make_error(400, "ws_start(): not a WebSocket upgrade request (Upgrade: websocket, Connection: Upgrade, Sec-WebSocket-Version: 13 and a Sec-WebSocket-Key)");
    unsigned char dg[20];
    sha1((const unsigned char *)accept_in, 60, dg);
    static const char b64[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    char acc[29];
    for (int i = 0, o = 0; i < 21; i += 3) {
        uint32_t v = (uint32_t)dg[i] << 16 | (i + 1 < 20 ? (uint32_t)dg[i + 1] << 8 : 0) | (i + 2 < 20 ? dg[i + 2] : 0);
        acc[o++] = b64[v >> 18 & 63]; acc[o++] = b64[v >> 12 & 63];
        acc[o++] = i + 1 < 20 ? b64[v >> 6 & 63] : '=';
        acc[o++] = i + 2 < 20 ? b64[v & 63] : '=';
    }
    acc[28] = 0;
    char head[200];
    int n = snprintf(head, sizeof head, "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                     "Sec-WebSocket-Accept: %s\r\n", acc);
    out_add(c, head, (size_t)n);
    if (cur_req->resp_hdr_len) out_add(c, cur_req->resp_hdr, cur_req->resp_hdr_len);
    out_add(c, "\r\n", 2);
    c->streaming = 2;
    if (c->in_used) { ws_take(c, c->in_used); c->in_used = 0; }   // the upgrade request itself: what follows are frames
    dl_unlink(cur_req);                         // a WebSocket lives longer than a request deadline
    cur_req->deadline = 0;
    return sse_flush(c);
}

// One frame at the start of c->in: 1 = complete (unmasked in place), 0 = more bytes needed, <0 = -close code
static int ws_parse(Conn *c, int *fin, int *op, char **payload, size_t *plen, size_t *used) {
    unsigned char *b = (unsigned char *)c->in;
    size_t n = c->in_len;
    if (n < 2) return 0;
    if (b[0] & 0x70) return -1002;                                   // no extensions were agreed
    if (!(b[1] & 0x80)) return -1002;                                // a client must mask its frames
    *fin = b[0] >> 7; *op = b[0] & 15;
    uint64_t len = b[1] & 127;
    size_t h = 2;
    if (len == 126) { if (n < 4) return 0; len = (uint64_t)b[2] << 8 | b[3]; h = 4; }
    else if (len == 127) {
        if (n < 10) return 0;
        len = 0;
        for (int i = 0; i < 8; i++) len = len << 8 | b[2 + i];
        h = 10;
    }
    if (*op >= 8 && (len > 125 || !*fin)) return -1002;              // control frames are short and whole
    if (len > ((uint64_t)1 << 20)) return -1009;
    if (n < h + 4 + len) return 0;
    unsigned char *mask = b + h, *p = b + h + 4;
    for (uint64_t i = 0; i < len; i++) p[i] ^= mask[i & 3];
    *payload = (char *)p; *plen = (size_t)len; *used = h + 4 + (size_t)len;
    return 1;
}

static void ws_take(Conn *c, size_t n) { memmove(c->in, c->in + n, c->in_len - n); c->in_len -= n; }

StrOrError pn_ws_receive(int64_t ms) {
    StrOrError r = {NULL, NULL};
    Conn *c = ws_conn(&r.err, 1);
    if (!c) return r;
    if (cur_task != cur_req->root) panic_msg("ws_receive(): only the handler's own task reads the WebSocket (other tasks may ws_send)");
    int64_t deadline = now_ms() + (ms > 0 ? ms : 0);
    for (;;) {
        while (c->in_len) {
            int fin, op; char *pl; size_t plen, used;
            int k = ws_parse(c, &fin, &op, &pl, &plen, &used);
            if (k == 0) break;
            if (k < 0) {
                r.err = ws_fail(c, -k, k == -1009 ? 413 : 400, k == -1009 ? "ws_receive(): a message larger than 1 MB" : "ws_receive(): the client broke the WebSocket protocol");
                return r;
            }
            if (op == 9) { ws_frame_out(c, 10, pl, plen); ws_take(c, used); continue; }            // ping: pong
            if (op == 10) { ws_take(c, used); continue; }
            if (op == 8) {                                                                         // close
                if (!c->ws_closed) { ws_frame_out(c, 8, pl, plen >= 2 ? 2 : 0); c->ws_closed = 1; flush_out(c); }
                ws_take(c, used);
                ws_end_request();
                r.err = make_error(499, "the client closed the WebSocket");
                return r;
            }
            if (op == 2 || (op == 0 && c->ws_msg_op == 2)) { r.err = ws_fail(c, 1003, 415, "ws_receive(): a binary message (Pin takes text messages only)"); return r; }
            if ((op == 0 && !c->ws_msg_op) || (op == 1 && c->ws_msg_op) || (op != 0 && op != 1)) {
                r.err = ws_fail(c, 1002, 400, "ws_receive(): the client broke the WebSocket protocol"); return r;
            }
            if (op == 1) c->ws_msg_op = 1;
            if (c->ws_msg_len + plen > ((size_t)1 << 20)) { r.err = ws_fail(c, 1009, 413, "ws_receive(): a message larger than 1 MB"); return r; }
            if (c->ws_msg_len + plen > c->ws_msg_cap) {
                size_t cap = c->ws_msg_cap ? c->ws_msg_cap : 1024;
                while (cap < c->ws_msg_len + plen) cap *= 2;
                char *p = realloc(c->ws_msg, cap);
                if (!p) oom();
                c->ws_msg = p; c->ws_msg_cap = cap;
            }
            if (plen) memcpy(c->ws_msg + c->ws_msg_len, pl, plen);
            c->ws_msg_len += plen;
            ws_take(c, used);
            if (fin) {
                c->ws_msg_op = 0;
                size_t ml = c->ws_msg_len;
                c->ws_msg_len = 0;
                if (!utf8_valid(c->ws_msg ? c->ws_msg : "", (int64_t)ml)) { r.err = ws_fail(c, 1007, 400, "ws_receive(): a text message that is not UTF-8"); return r; }
                r.value = str_from(c->ws_msg ? c->ws_msg : "", (int64_t)ml);
                PinError *fe = c->out_len ? sse_flush(c) : NULL;    // pongs queued above
                if (fe) { pn_str_free(r.value); r.value = NULL; r.err = fe; }
                return r;
            }
        }
        if (c->out_len && (r.err = sse_flush(c))) return r;
        if (now_ms() >= deadline) { r.err = make_error(504, "ws_receive(): no message in time"); return r; }
        c->ws_waiter = cur_task;
        cur_task->wake_at = deadline;
        heap_push(cur_task);
        cur_task->state = T_WAITING;
        leave_task(0);
        heap_remove(cur_task);
        c->ws_waiter = NULL;
        if (cur_req->panicked) die();
        if (c->orphan || cur_req->cancelled) {
            r.err = make_error(cur_req->timed_out ? 504 : 499, "the client closed the WebSocket");
            return r;
        }
    }
}

void *pn_ws_send(Str *text) {
    PinError *err = NULL;
    Conn *c = ws_conn(&err, 1);
    if (!c) return err;
    ws_frame_out(c, 1, text->data, (size_t)text->len);
    return sse_flush(c);
}

// ---------------------------------------------------------------- event polling
// One small interface over epoll (Linux) and kqueue (macOS). An event with c == NULL is the listener.

typedef struct { Conn *c; int in, out, err; } PollEv;

#ifdef __APPLE__
static int poll_new(void) { return kqueue(); }

static void kq_set(int p, int fd, int16_t filter, uint16_t flags, void *data) {
    struct kevent k;
    EV_SET(&k, fd, filter, flags, 0, 0, data);
    kevent(p, &k, 1, NULL, 0, NULL);
}

static void poll_listen(int p, int fd) { kq_set(p, fd, EVFILT_READ, EV_ADD, NULL); }
static void poll_add(int p, Conn *c) { kq_set(p, c->fd, EVFILT_READ, EV_ADD, c); }
static void poll_want_out(int p, Conn *c, int on) { kq_set(p, c->fd, EVFILT_WRITE, on ? EV_ADD : EV_DELETE, c); }
static void poll_del(int p, Conn *c) { (void)p; (void)c; }   // close() drops kqueue registrations

static int poll_wait(int p, PollEv *out, int max, int timeout_ms) {
    struct kevent ks[256];
    struct timespec ts = {timeout_ms / 1000, (long)(timeout_ms % 1000) * 1000000};
    int n = kevent(p, NULL, 0, ks, max < 256 ? max : 256, &ts);
    for (int i = 0; i < n; i++) {
        out[i].c = ks[i].udata;
        out[i].in = ks[i].filter == EVFILT_READ;
        out[i].out = ks[i].filter == EVFILT_WRITE;
        out[i].err = (ks[i].flags & EV_ERROR) != 0;
    }
    return n;
}
#else
static int poll_new(void) { return epoll_create1(0); }

static void poll_listen(int p, int fd) {
    struct epoll_event ev = {.events = EPOLLIN, .data.ptr = NULL};
    epoll_ctl(p, EPOLL_CTL_ADD, fd, &ev);
}

static void poll_add(int p, Conn *c) {
    struct epoll_event ev = {.events = EPOLLIN | EPOLLRDHUP, .data.ptr = c};
    epoll_ctl(p, EPOLL_CTL_ADD, c->fd, &ev);
}

static void poll_want_out(int p, Conn *c, int on) {
    struct epoll_event ev = {.events = EPOLLIN | EPOLLRDHUP | (on ? EPOLLOUT : 0), .data.ptr = c};
    epoll_ctl(p, EPOLL_CTL_MOD, c->fd, &ev);
}

static void poll_del(int p, Conn *c) { epoll_ctl(p, EPOLL_CTL_DEL, c->fd, NULL); }

static int poll_wait(int p, PollEv *out, int max, int timeout_ms) {
    struct epoll_event evs[256];
    int n = epoll_wait(p, evs, max < 256 ? max : 256, timeout_ms);
    for (int i = 0; i < n; i++) {
        uint32_t e = evs[i].events;
        out[i].c = evs[i].data.ptr;
        out[i].in = (e & (EPOLLIN | EPOLLHUP | EPOLLRDHUP)) != 0;
        out[i].out = (e & EPOLLOUT) != 0;
        out[i].err = (e & EPOLLERR) != 0;
    }
    return n;
}
#endif

#ifdef __APPLE__
static void ep_arm(FdWait *w) { kq_set(my_ep, w->fd, w->write ? EVFILT_WRITE : EVFILT_READ, EV_ADD | EV_ONESHOT, w); }
static void ep_disarm(FdWait *w) { if (!w->fired) kq_set(my_ep, w->fd, w->write ? EVFILT_WRITE : EVFILT_READ, EV_DELETE, w); }
#else
static void ep_arm(FdWait *w) {
    struct epoll_event ev = {.events = (w->write ? EPOLLOUT : EPOLLIN | EPOLLRDHUP) | EPOLLONESHOT, .data.ptr = w};
    epoll_ctl(my_ep, EPOLL_CTL_ADD, w->fd, &ev);
}
static void ep_disarm(FdWait *w) { epoll_ctl(my_ep, EPOLL_CTL_DEL, w->fd, NULL); }
#endif

static int set_nonblock(int fd) { return fcntl(fd, F_SETFL, fcntl(fd, F_GETFL) | O_NONBLOCK); }

static int accept_conn(int lfd) {
#ifdef __APPLE__
    int fd = accept(lfd, NULL, NULL);
    if (fd >= 0) {
        int one = 1;
        set_nonblock(fd);
        setsockopt(fd, SOL_SOCKET, SO_NOSIGPIPE, &one, sizeof one);
    }
    return fd;
#else
    return accept4(lfd, NULL, NULL, SOCK_NONBLOCK);
#endif
}

static int listen_port;
static int shared_listener = -1;   // macOS: SO_REUSEPORT does not spread connections, so threads share one

static int open_listener(int port) {
    int fd = socket(AF_INET, SOCK_STREAM, 0);
    int one = 1;
    if (fd < 0) { perror("serve: socket"); exit(1); }
    set_nonblock(fd);
    setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
#ifndef __APPLE__
    setsockopt(fd, SOL_SOCKET, SO_REUSEPORT, &one, sizeof one);
#endif
    struct sockaddr_in a = {0};
    a.sin_family = AF_INET; a.sin_port = htons((uint16_t)port); a.sin_addr.s_addr = htonl(INADDR_ANY);
    if (bind(fd, (struct sockaddr *)&a, sizeof a) < 0 || listen(fd, 4096) < 0) {
        perror("serve: cannot listen");
        exit(1);
    }
    return fd;
}

// Best effort: tell a client why it is being dropped (the socket is non-blocking; a full buffer loses it).
static void say_and_close(int fd, int status) {
    char msg[200];
    int n = snprintf(msg, sizeof msg,
                     "HTTP/1.1 %d %s\r\nContent-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n\r\n"
                     "{\"error\":\"%s\"}", status, reason(status), (int)strlen(reason(status)) + 12, reason(status));
    ssize_t w = write(fd, msg, (size_t)n);
    (void)w;
    close(fd);
}

static void conn_free(Conn *c) {
    free(c->in); free(c->out); free(c->ws_msg); free(c);
    __atomic_sub_fetch(&open_conns, 1, __ATOMIC_RELAXED);
    my_conns--;
}

// Close a connection. If its request is still being handled, the Conn stays until the request ends.
static void conn_close(int ep, Conn *c, int status) {
    c->dead = 1;
    poll_del(ep, c);
    c->prev->next = c->next; c->next->prev = c->prev;
    if (status) say_and_close(c->fd, status); else close(c->fd);
    if (c->busy) {
        c->orphan = 1;
        Req *r = c->busy->req;
        if (r) { r->cancelled = 1; for (Task *t = r->tasks; t; t = t->req_next) wake_waiting(t); }
    } else conn_free(c);
}

static void conn_times(Conn *c, int64_t now);

// After input arrived or a request ended: answer what is complete, write what is queued, close if done.
static void conn_progress(int ep, Conn *c, int64_t now) {
    int dead = 0;
    if (!c->busy && c->in_len && handle_input(c) < 0) dead = 1;
    if (!dead && c->out_len) {
        int f = flush_out(c);
        if (f < 0) dead = 1;
        else if (f == 0 && !c->want_out) { c->want_out = 1; poll_want_out(ep, c, 1); }
        else if (f == 1 && c->want_out) { c->want_out = 0; poll_want_out(ep, c, 0); }
    }
    if (!dead && c->close_after && c->out_len == 0 && !c->busy) dead = 1;
    if (dead) conn_close(ep, c, 0);
    else conn_times(c, now);
}

// Keep the timers of one connection current after something happened on it.
static void conn_times(Conn *c, int64_t now) {
    if (c->busy) { c->req_start = 0; c->last_active = now; return; }   // the handler is working: no limit
    if (c->out_len) { if (!c->out_start) c->out_start = now; }
    else c->out_start = 0;
    if (c->in_len) { if (!c->req_start) c->req_start = now; }   // a request has begun; its clock does not restart
    else if (c->req_start) { c->req_start = 0; c->last_active = now; }
}

static void *worker(void *arg) {
    int lfd = shared_listener >= 0 ? shared_listener : open_listener(listen_port);
    int ep = poll_new();
    my_ep = ep;
    poll_listen(ep, lfd);
    Conn *wake = calloc(1, sizeof(Conn));       // events for this thread's Hub wake pipe carry this
    if (!wake) oom();
    wake->fd = sched_self()->rd;
    poll_add(ep, wake);
    PollEv evs[256];
    Conn conns = {0};                                     // circular list of this worker's open connections
    conns.prev = conns.next = &conns;
    int64_t last_scan = now_ms();
    (void)arg;
    for (;;) {
        run_ready();
        int64_t now = now_ms();
        while (done_conns) {                                  // requests that ended after waiting: answer now
            Conn *c = done_conns;
            done_conns = c->next_done;
            if (!c->dead) conn_progress(ep, c, now);
        }
        int64_t wait = timers_fire(now);
        int64_t dl = deadlines_fire(now);
        if (dl >= 0 && (wait < 0 || dl < wait)) wait = dl;
        if (ready_head) continue;
        int n = poll_wait(ep, evs, 256, wait < 0 || wait > 1000 ? 1000 : (int)wait);
        now = now_ms();
        timers_fire(now);
        for (int i = 0; i < n; i++) {
            Conn *c = evs[i].c;
            if (c == wake) { hub_drain(); continue; }
            if (c && c->kind == 1) { fd_fired((FdWait *)c); continue; }   // a task's socket or pipe
            if (!c) {                                         // new connections
                for (int got = 0;; got++) {
                    // macOS (one listener shared by all workers): after the first, keep accepting only while this
                    // worker holds no more than its share. A connection stays on the worker that accepted it, and
                    // the greedy loop let one worker take most of a burst (64 at once: 22, 17, 14, 4, 3, 3, 1, 0).
                    // Linux: SO_REUSEPORT listeners, the kernel spreads them; each worker takes all of its own.
                    if (got > 0 && shared_listener >= 0 && serve_nthreads > 1 &&
                        my_conns * serve_nthreads > __atomic_load_n(&open_conns, __ATOMIC_RELAXED) + serve_nthreads)
                        break;
                    int fd = accept_conn(lfd);
                    if (fd < 0) break;
                    if (__atomic_add_fetch(&open_conns, 1, __ATOMIC_RELAXED) > max_conns) {
                        __atomic_sub_fetch(&open_conns, 1, __ATOMIC_RELAXED);
                        say_and_close(fd, 503);               // too many open: refuse instead of running out
                        continue;
                    }
                    my_conns++;
                    int one = 1;
                    setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &one, sizeof one);
                    Conn *nc = calloc(1, sizeof(Conn));
                    if (!nc) oom();
                    nc->fd = fd;
                    nc->ep = ep;
                    nc->in_cap = 4096; nc->in = malloc(nc->in_cap);
                    if (!nc->in) oom();
                    nc->req_start = now;                      // the first request must arrive in time too
                    nc->prev = conns.prev; nc->next = &conns; conns.prev->next = nc; conns.prev = nc;
                    poll_add(ep, nc);
                }
                continue;
            }
            if (c->dead) continue;                            // closed earlier in this batch (kqueue: read + write events)
            int dead = evs[i].err;
            if (!dead && evs[i].in) {
                for (;;) {
                    if (c->in_len == c->in_cap) {
                        if (c->in_cap >= ((size_t)80 << 20)) { dead = 1; break; }   // way past every limit
                        c->in_cap *= 2;
                        char *p = realloc(c->in, c->in_cap);
                        if (!p) oom();
                        c->in = p;
                    }
                    ssize_t r = read(c->fd, c->in + c->in_len, c->in_cap - c->in_len);
                    if (r > 0) { c->in_len += (size_t)r; continue; }
                    if (r == 0) {
                        if (c->streaming) dead = 1;   // a stream's reader left: end the stream
                        else c->close_after = 1;      // client finished sending: still answer it
                        break;
                    }
                    if (errno == EINTR) continue;
                    if (errno != EAGAIN && errno != EWOULDBLOCK) dead = 1;
                    break;
                }
            }
            if (!dead && c->streaming == 2 && c->in_len > ((size_t)4 << 20)) dead = 1;   // a client that never stops
            if (!dead && c->ws_waiter && c->in_len) {          // a WebSocket handler waits for these bytes
                Task *t = c->ws_waiter;
                if (t->state == T_WAITING) { heap_remove(t); make_ready(t); }
            }
            if (dead) { conn_close(ep, c, 0); continue; }
            conn_progress(ep, c, now);
        }
        if (now - last_scan >= 1000) {                        // once a second: drop clients that are too slow
            last_scan = now;
            void (*scan)(int64_t) = __atomic_load_n(&pool_scan_hook, __ATOMIC_ACQUIRE);
            if (scan) scan(now);                              // and close long-idle database connections
            for (Conn *c = conns.next, *nx; c != &conns; c = nx) {
                nx = c->next;
                if (c->busy && !(c->streaming && c->out_start && now - c->out_start > write_timeout_ms)) continue;
                int late_out = c->out_start && now - c->out_start > write_timeout_ms;
                int late_in = !late_out && c->req_start && now - c->req_start > read_timeout_ms;
                int idle = !c->req_start && !c->out_len && now - c->last_active > idle_timeout_ms;
                if (!late_out && !late_in && !idle) continue;
                conn_close(ep, c, late_in && !c->out_len ? 408 : 0);   // 408: the request never arrived in full
            }
        }
    }
    return NULL;
}

// The number of worker threads serve() starts: PN_THREADS, else one per CPU (also used by the PostgreSQL pool's
// connection count check).
static int serve_threads(void) {
    int threads = 0;
    const char *env = getenv("PN_THREADS");
    if (env) threads = atoi(env);
    if (threads <= 0) {
#ifdef __APPLE__
        threads = (int)sysconf(_SC_NPROCESSORS_ONLN);
#else
        cpu_set_t set;
        threads = sched_getaffinity(0, sizeof set, &set) == 0 ? CPU_COUNT(&set) : 1;
#endif
        if (threads <= 0) threads = 1;
    }
    return threads;
}

void pn_serve(int64_t port, Handler handler) {
    if (!handler) panic_msg("serve(): no handler compiled in");
    if (cur_task) {               // called from main's task: from here on this stack runs the scheduler
        cur_task = NULL; stack_limit = NULL;
        cur_req = NULL; cur_jmp = NULL;
    }
    pn_user_handler = handler;
    signal(SIGPIPE, SIG_IGN);
    setvbuf(stdout, NULL, _IOLBF, 0);
    listen_port = (int)port;
    read_timeout_ms = env_ms("PN_READ_TIMEOUT_MS", read_timeout_ms);
    idle_timeout_ms = env_ms("PN_IDLE_TIMEOUT_MS", idle_timeout_ms);
    write_timeout_ms = env_ms("PN_WRITE_TIMEOUT_MS", write_timeout_ms);
    max_conns = env_ms("PN_MAX_CONNS", max_conns);
    int threads = serve_threads();
    serve_nthreads = threads;
#ifdef __APPLE__
    shared_listener = open_listener(listen_port);
#endif
    fprintf(stderr, "listening on :%lld with %d thread(s)\n", (long long)port, threads);
    for (int i = 1; i < threads; i++) {
        pthread_t t;
        pthread_create(&t, NULL, worker, NULL);
    }
    worker(NULL);
}
