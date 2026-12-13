// Files on the local disk: file_get_contents, file_put_contents, file_exists, is_file, is_dir, filesize,
// unlink, mkdir, scandir (design/files.md).
//
// Every Pin string is valid UTF-8 (ST1), so a file read into a string must be UTF-8 too: one that is not fails
// with 415 instead of being changed or let in. Errors use HTTP-like codes, like the rest of the runtime:
// 400 bad path, 403 not allowed, 404 missing, 409 wrong kind (a directory where a file was wanted, or the
// other way round), 413 too large, 415 not UTF-8, 507 disk full, 500 anything else.
// The calls block the thread they run on (local disks answer quickly; there is no event loop for files).
#include <dirent.h>
#include <sys/stat.h>

#define PIN_FILE_MAX ((int64_t)64 << 20)        // the most file_get_contents() reads, like run()'s output

// The path as a C string in buf, or an error: Pin strings may hold a zero byte, which would cut the path short.
static PinError *file_path(Str *p, char *buf, size_t cap, const char *what) {
    char m[200];
    if (p->len == 0) { snprintf(m, sizeof m, "%s: the path is empty", what); return make_error(400, m); }
    if ((size_t)p->len >= cap) { snprintf(m, sizeof m, "%s: the path is longer than %zu bytes", what, cap - 1); return make_error(400, m); }
    if (memchr(p->data, 0, (size_t)p->len)) { snprintf(m, sizeof m, "%s: the path contains a zero byte", what); return make_error(400, m); }
    memcpy(buf, p->data, (size_t)p->len);
    buf[p->len] = 0;
    return NULL;
}

// (A path through a file, a/b where a is a file, is 404 for reading and 409 where a directory was wanted.)
static PinError *file_errno(int e, const char *what, const char *path) {
    int code = e == ENOENT ? 404 : (e == EACCES || e == EPERM || e == EROFS) ? 403
             : (e == EISDIR || e == ENOTDIR || e == EEXIST || e == ENOTEMPTY) ? 409
             : e == ENAMETOOLONG ? 400 : (e == ENOSPC || e == EDQUOT) ? 507 : e == EFBIG ? 413 : 500;
    if (e == ENOTDIR) code = 404;               // a/b where a is a file: b is not there
    char m[400];
    snprintf(m, sizeof m, "%s: %.200s: %s", what, path, strerror(e));
    return make_error(code, m);
}
static PinError *file_errno_dir(int e, const char *what, const char *path) {
    PinError *r = file_errno(e, what, path);
    if (e == ENOTDIR) r->code = 409;
    return r;
}

StrOrError pn_file_get_contents(Str *path) {
    StrOrError r = {NULL, NULL};
    char p[4096];
    if ((r.err = file_path(path, p, sizeof p, "file_get_contents()"))) return r;
    int fd = open(p, O_RDONLY | O_CLOEXEC);
    if (fd < 0) { r.err = file_errno(errno, "file_get_contents()", p); return r; }
    struct stat st;
    if (fstat(fd, &st) < 0) { r.err = file_errno(errno, "file_get_contents()", p); close(fd); return r; }
    if (S_ISDIR(st.st_mode)) { close(fd); r.err = file_errno(EISDIR, "file_get_contents()", p); return r; }
    if (S_ISREG(st.st_mode) && st.st_size > PIN_FILE_MAX) {
        close(fd); r.err = make_error(413, "file_get_contents(): the file is larger than 64 MB"); return r;
    }
    Str *s = str_alloc(S_ISREG(st.st_mode) && st.st_size > 0 ? (int64_t)st.st_size : 4096);
    char buf[65536];
    for (;;) {
        ssize_t n = read(fd, buf, sizeof buf);
        if (n == 0) break;
        if (n < 0) {
            if (errno == EINTR) continue;
            int e = errno; close(fd); pn_str_free(s);
            r.err = file_errno(e, "file_get_contents()", p); return r;
        }
        if (s->len + n > PIN_FILE_MAX) {        // it grew while we read, or it is not a regular file
            close(fd); pn_str_free(s);
            r.err = make_error(413, "file_get_contents(): the file is larger than 64 MB"); return r;
        }
        s = str_add_bytes(s, buf, n);
    }
    close(fd);
    int64_t ok = utf8_check(s->data, s->len);
    if (ok != s->len) {
        char m[300];
        snprintf(m, sizeof m, "file_get_contents(): %.200s is not UTF-8 text (byte %lld); Pin strings hold text only",
                 p, (long long)ok);
        pn_str_free(s);
        r.err = make_error(415, m);
        return r;
    }
    r.value = s;
    return r;
}

static int write_all(int fd, const char *d, int64_t n) {
    while (n > 0) {
        ssize_t w = write(fd, d, (size_t)(n > (1 << 30) ? (1 << 30) : n));
        if (w < 0) { if (errno == EINTR) continue; return -1; }
        d += w; n -= w;
    }
    return 0;
}

// file_put_contents($path, $data [, FILE_APPEND]): the number of bytes written.
// Without FILE_APPEND the new text goes to a temporary file next to it that is then renamed over the old one,
// so a reader (another request) sees the whole old file or the whole new one, never half of it.
IntOrError pn_file_put_contents(Str *path, Str *data, int64_t flags) {
    IntOrError r = {0, NULL};
    char p[4096];
    if ((r.err = file_path(path, p, sizeof p - 64, "file_put_contents()"))) return r;
    if (flags & ~(int64_t)8) {
        r.err = make_error(400, "file_put_contents(): the only flag is FILE_APPEND"); return r;
    }
    if (flags & 8) {
        int fd = open(p, O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC, 0666);
        if (fd < 0) { r.err = file_errno(errno, "file_put_contents()", p); return r; }
        if (write_all(fd, data->data, data->len) < 0) { r.err = file_errno(errno, "file_put_contents()", p); close(fd); return r; }
        if (close(fd) < 0) { r.err = file_errno(errno, "file_put_contents()", p); return r; }
        r.value = data->len;
        return r;
    }
    struct stat st;
    if (stat(p, &st) == 0 && S_ISDIR(st.st_mode)) { r.err = file_errno(EISDIR, "file_put_contents()", p); return r; }
    static int64_t seq;
    char tmp[4096];
    snprintf(tmp, sizeof tmp, "%s.pin-tmp-%ld-%lld", p, (long)getpid(), (long long)__atomic_fetch_add(&seq, 1, __ATOMIC_RELAXED));
    int fd = open(tmp, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0666);
    if (fd < 0) { r.err = file_errno(errno, "file_put_contents()", p); return r; }
    int bad = write_all(fd, data->data, data->len) < 0, e = errno;
    if (close(fd) < 0 && !bad) { bad = 1; e = errno; }
    if (bad) { unlink(tmp); r.err = file_errno(e, "file_put_contents()", p); return r; }
    if (rename(tmp, p) < 0) { int e = errno; unlink(tmp); r.err = file_errno(e, "file_put_contents()", p); return r; }
    r.value = data->len;
    return r;
}

// 1 = a file, 2 = a directory, 0 = nothing there (or the path cannot be a path); symbolic links are followed.
static int file_kind(Str *path) {
    char p[4096];
    if (path->len == 0 || (size_t)path->len >= sizeof p || memchr(path->data, 0, (size_t)path->len)) return 0;
    memcpy(p, path->data, (size_t)path->len);
    p[path->len] = 0;
    struct stat st;
    if (stat(p, &st) < 0) return 0;
    return S_ISDIR(st.st_mode) ? 2 : 1;
}
int64_t pn_file_exists(Str *path) { return file_kind(path) != 0; }
int64_t pn_is_file(Str *path) { return file_kind(path) == 1; }
int64_t pn_is_dir(Str *path) { return file_kind(path) == 2; }

IntOrError pn_filesize(Str *path) {
    IntOrError r = {0, NULL};
    char p[4096];
    if ((r.err = file_path(path, p, sizeof p, "filesize()"))) return r;
    struct stat st;
    if (stat(p, &st) < 0) { r.err = file_errno(errno, "filesize()", p); return r; }
    if (S_ISDIR(st.st_mode)) { r.err = file_errno(EISDIR, "filesize()", p); return r; }
    r.value = (int64_t)st.st_size;
    return r;
}

PinError *pn_unlink(Str *path) {
    char p[4096];
    PinError *e = file_path(path, p, sizeof p, "unlink()");
    if (e) return e;
    struct stat st;
    if (lstat(p, &st) == 0 && S_ISDIR(st.st_mode)) return file_errno(EISDIR, "unlink()", p);
    if (unlink(p) < 0) return file_errno(errno, "unlink()", p);
    return NULL;
}

// mkdir($path): the directory and any missing parents (mkdir -p). A directory already there is fine.
PinError *pn_mkdir(Str *path) {
    char p[4096];
    PinError *e = file_path(path, p, sizeof p, "mkdir()");
    if (e) return e;
    size_t n = strlen(p);
    for (size_t i = 1; i <= n; i++) {
        if (i < n && p[i] != '/') continue;
        char c = p[i];
        p[i] = 0;
        if (mkdir(p, 0777) < 0 && errno != EEXIST) { int er = errno; p[i] = c; return file_errno_dir(er, "mkdir()", p); }
        p[i] = c;
    }
    struct stat st;
    if (stat(p, &st) < 0) return file_errno(errno, "mkdir()", p);
    if (!S_ISDIR(st.st_mode)) return file_errno(EEXIST, "mkdir()", p);
    return NULL;
}

typedef struct { List *value; PinError *err; } ListOrError;

// scandir($dir): the names in a directory, sorted, without "." and "..".
ListOrError pn_scandir(Str *path) {
    ListOrError r = {NULL, NULL};
    char p[4096];
    if ((r.err = file_path(path, p, sizeof p, "scandir()"))) return r;
    DIR *d = opendir(p);
    if (!d) { r.err = file_errno_dir(errno, "scandir()", p); return r; }
    List *l = pn_list_new(8);
    struct dirent *de;
    while ((de = readdir(d))) {
        const char *nm = de->d_name;
        if (!strcmp(nm, ".") || !strcmp(nm, "..")) continue;
        if (l->len == l->cap) pn_list_grow(l, 8);
        ((Str **)l->data)[l->len++] = str_from_lossy(nm, (int64_t)strlen(nm));
    }
    closedir(d);
    qsort(l->data, (size_t)l->len, sizeof(Str *), cmp_str);
    r.value = l;
    return r;
}
