#!/usr/bin/env python3
"""Source of truth for Pin's built-in functions, constants and casts.

After editing:  python3 tools/gen_docs.py --record   runs every example and stores its output in
spec/outputs.json (review the diff), then  python3 tools/gen_docs.py --docs ../pin-docs  regenerates the
reference pages, the AI guide's built-in list and the VS Code grammar. tests/run_tests.py checks that this
list matches the compiler and that every example still prints exactly its recorded output.
"""

ITEMS = []


def f(name, cat, sig, summary, example, notes=(), php=None, run=True, kind="function"):
    ITEMS.append(dict(name=name, kind=kind, category=cat, signature=sig, summary=summary, notes=list(notes),
                      php=php, example=example.strip("\n"), run=run))


S, L, N, V, J, H = "strings", "lists-and-maps", "numbers", "conversions", "json", "http"

# ----------------------------------------------------------------------------------------- strings
f("ord", S, "ord(string $s): int", "The first byte of a string as a number (0 to 255); 0 for `\"\"`.",
  r'''echo ord("A"), " ", ord("a"), " ", ord(""), " ", ord("ไ"), "\n";''',
  ["A byte, not a character: Thai and other non-ASCII characters are several bytes."])
f("chr", S, "chr(int $n): string", "A one-byte string with the byte `$n` (taken modulo 256, like PHP).",
  r'''echo chr(72), chr(105), chr(33 + 256), "\n";''',
  ["A byte above 127 panics: alone it is not UTF-8, and every Pin string is valid UTF-8. `mb_chr($n)` gives the "
   "character with that code point."],
  php="`chr(200)` gives one byte in PHP; in Pin it panics (use `mb_chr(200)` for \"È\").")
f("rawurlencode", S, "rawurlencode(string $s): string",
  "Percent-encode everything but `A-Z a-z 0-9 - _ . ~`, for a value inside a URL path or query.",
  r'''echo "/search?q=" . rawurlencode("tea & cake/ไทย"), "\n";''',
  ["Spaces become `%20` (PHP's `urlencode` writes `+`; Pin has only this one)."],
  php="Same as PHP's `rawurlencode`.")
f("strlen", S, "strlen(string $s): int", "Length of a string in bytes.",
  r'''echo strlen("hello"), " ", strlen("ไทย"), " ", strlen(""), "\n";''',
  ["Counts bytes, not characters: each Thai character is 3 bytes in UTF-8."])
f("substr", S, "substr(string $s, int $start, int $length = rest): string", "Part of a string, by byte offsets.",
  r'''echo substr("hello world", 6), "|", substr("hello", -3), "|", substr("hello", 1, 3), "|", substr("hello", 1, -1), "|", substr("hi", 10), "|\n";''',
  ["A negative `$start` counts from the end; a negative `$length` stops that many bytes before the end.",
   "Out-of-range offsets give a shorter or empty string.",
   "Offsets are bytes. One that falls inside a character (each Thai character is 3 bytes) **panics** instead of "
   "giving broken text; positions from `strpos()` never do. To count characters use `mb_substr()`, to shorten "
   "text for display `grapheme_substr()`."],
  php="The same, except that cutting a character in half panics instead of giving invalid UTF-8.")
f("ctype_digit", S, 'ctype_digit(string $s): bool', 'Whether every byte is a digit 0-9 (ASCII); false for "".',
  r'''echo ctype_digit("2024") ? "yes" : "no", " ", ctype_digit("20.5") ? "yes" : "no", "\n";''')
f("ctype_alpha", S, 'ctype_alpha(string $s): bool', 'Whether every byte is a letter a-z / A-Z (ASCII); false for "".',
  r'''echo ctype_alpha("Pin") ? "yes" : "no", " ", ctype_alpha("Pin8") ? "yes" : "no", "\n";''')
f("ctype_alnum", S, 'ctype_alnum(string $s): bool', 'Whether every byte is a letter or digit (ASCII); false for "".',
  r'''echo ctype_alnum("abc123") ? "yes" : "no", " ", ctype_alnum("abc-123") ? "yes" : "no", "\n";''')
f("ctype_space", S, 'ctype_space(string $s): bool', 'Whether every byte is whitespace (space, tab, newlines) (ASCII); false for "".',
  r'''echo ctype_space("  ") ? "yes" : "no", " ", ctype_space("a b") ? "yes" : "no", "\n";''')
f("ctype_upper", S, 'ctype_upper(string $s): bool', 'Whether every byte is an upper-case letter A-Z (ASCII); false for "".',
  r'''echo ctype_upper("ABC") ? "yes" : "no", " ", ctype_upper("AbC") ? "yes" : "no", "\n";''')
f("ctype_lower", S, 'ctype_lower(string $s): bool', 'Whether every byte is a lower-case letter a-z (ASCII); false for "".',
  r'''echo ctype_lower("abc") ? "yes" : "no", " ", ctype_lower("aBc") ? "yes" : "no", "\n";''')
f("ctype_xdigit", S, 'ctype_xdigit(string $s): bool', 'Whether every byte is a hex digit 0-9 a-f A-F (ASCII); false for "".',
  r'''echo ctype_xdigit("ff00") ? "yes" : "no", " ", ctype_xdigit("fg") ? "yes" : "no", "\n";''')
f("nl2br", S, 'nl2br(string $s): string', 'Insert `<br />` before each newline, for showing text in HTML.',
  r'''echo nl2br("line 1\nline 2"), "\n";''',
  ['Escape first: `nl2br(htmlspecialchars($text))`.'])
f("mb_str_split", S, "mb_str_split(string $s, int $length = 1): list<string>", "Split into pieces of `$length` characters (code points).",
  r'''echo json_encode(mb_str_split("ไทย")), json_encode(mb_str_split("abcde", 2)), "\n";''',
  ["PHP's `str_split()` splits bytes and breaks Thai text; this is the one to use."])
f("mb_strlen", S, "mb_strlen(string $s): int", "Length in characters (Unicode code points).",
  r'''echo mb_strlen("hello"), " ", mb_strlen("ไทย"), " ", mb_strlen("ที่"), "\n";''',
  ["A Thai tone mark or vowel above or below a letter is a code point of its own: `\"ที่\"` is 3. To count what a "
   "reader sees, use `grapheme_strlen()`."],
  php="`mb_strlen($s)` with UTF-8; there is no encoding argument.")
f("mb_substr", S, "mb_substr(string $s, int $start, int $length = rest): string", "Part of a string, counted in characters (code points).",
  r'''echo mb_substr("สวัสดีครับ", 0, 4), "|", mb_substr("สวัสดีครับ", -4), "|", mb_substr("abc", 5), "|\n";''',
  ["The same rules as `substr()` for negative and out-of-range values, in code points.",
   "It can separate a tone mark from its letter (`mb_substr(\"ที่\", 0, 2)` is `\"ที\"`); for text people read, "
   "use `grapheme_substr()`."],
  php="`mb_substr()` with UTF-8.")
f("mb_strpos", S, "mb_strpos(string $haystack, string $needle): int", "Position of the first match in characters, or -1.",
  r'''echo mb_strpos("ภาษาไทย", "ไทย"), " ", strpos("ภาษาไทย", "ไทย"), " ", mb_strpos("abc", "z"), "\n";''',
  ["Use it with `mb_substr()`; `strpos()` gives bytes, for `substr()`."],
  php="PHP returns `false` when not found; Pin returns `-1`.")
f("mb_chr", S, "mb_chr(int $codepoint): string", "The character with this Unicode code point.",
  r'''echo mb_chr(3652), mb_chr(3607), mb_chr(3618), " ", mb_chr(128077), "\n";''',
  ["A value that is not a character (negative, above 0x10FFFF, or a surrogate 0xD800–0xDFFF) panics."],
  php="PHP returns `false` for those.")
f("mb_ord", S, "mb_ord(string $s): int", "The Unicode code point of the first character.",
  r'''echo mb_ord("ไ"), " ", mb_ord("A"), " ", mb_ord("👍"), "\n";''',
  ["`mb_ord(\"\")` panics (PHP throws a ValueError)."])
f("grapheme_strlen", S, "grapheme_strlen(string $s): int", "Length in what people see as characters (grapheme clusters).",
  r'''echo grapheme_strlen("ที่นี่"), " ", mb_strlen("ที่นี่"), " ", grapheme_strlen("👨‍👩‍👧🇹🇭"), "\n";''',
  ["Unicode's extended grapheme clusters (UAX #29, Unicode 17): a Thai letter with its vowel and tone marks, an "
   "emoji with its skin tone or family members, a flag, are one each.",
   "ASCII is as fast as `mb_strlen()`; other text looks each code point up in a table (O(n))."],
  php="`grapheme_strlen()` (PHP's intl extension).")
f("grapheme_substr", S, "grapheme_substr(string $s, int $start, int $length = rest): string",
  "Part of a string, counted in what people see as characters. **Use this to shorten text for display.**",
  r'''$title = "ที่นี่มีน้ำใจ";
echo grapheme_substr($title, 0, 4), "…|", mb_substr($title, 0, 4), "…|", grapheme_substr($title, -2), "\n";''',
  ["The same rules as `substr()` for negative and out-of-range values, in grapheme clusters.",
   "Never separates a tone mark or vowel from its letter, or an emoji from its modifier."],
  php="`grapheme_substr()`; PHP returns `false` when `$start` is past the end, Pin returns `\"\"`.")
f("mb_strtolower", S, "mb_strtolower(string $s): string", "Lower-case copy for every script that has letter case.",
  r'''echo mb_strtolower("ÄÖÜ ΟΔΥΣΣΕΥΣ Hello ไทย"), "\n";''',
  ["Unicode's full mappings, and a Greek Σ at the end of a word becomes ς (as PHP 8.3 does).",
   "Thai has no letter case: it is left as it is. `strtolower()` changes A–Z only."],
  php="`mb_strtolower()` with UTF-8.")
f("mb_strtoupper", S, "mb_strtoupper(string $s): string", "Upper-case copy for every script that has letter case.",
  r'''echo mb_strtoupper("straße éa ไทย"), "\n";''',
  ["Full mappings: `ß` becomes `SS`, so the result can be longer."],
  php="`mb_strtoupper()` with UTF-8.")
f("normalizer_normalize", S, "normalizer_normalize(string $s, int $form = Normalizer::FORM_C): string",
  "The same text in one Unicode normal form, so that equal-looking strings compare equal.",
  r'''$a = "café";                                  // é as one code point
$b = "cafe" . mb_chr(769);                     // e + a combining accent
echo $a == $b ? "same" : "different", " ", normalizer_normalize($a) == normalizer_normalize($b) ? "same" : "different", "\n";
echo normalizer_normalize("ﬁle ①", Normalizer::FORM_KC), "\n";''',
  ["`Normalizer::FORM_C` (the default), `FORM_D`, `FORM_KC`, `FORM_KD` (also `Normalizer::NFC` ...).",
   "**Usernames, emails and lookup keys: `FORM_KC` before storing and before comparing**: it also folds "
   "look-alikes such as `ﬁ` → `fi`, and the two spellings of Thai `ำ`.",
   "ASCII text comes back unchanged at once."],
  php="`normalizer_normalize()` (PHP's intl extension); Pin returns the string, never `false`.")
f("strpos", S, "strpos(string $haystack, string $needle): int", "Byte position of the first match, or -1.",
  r'''echo strpos("hello", "ll"), " ", strpos("hello", "z"), " ", strpos("abc", ""), "\n";''',
  ["An empty needle matches at 0."],
  php="PHP returns `false` when not found; Pin returns `-1`, so write `strpos($s, $x) < 0`. There is no offset argument yet.")
f("strrpos", S, "strrpos(string $haystack, string $needle): int", "Byte position of the last match, or -1.",
  r'''echo strrpos("a/b/c", "/"), " ", strrpos("abc", "z"), "\n";''',
  ["An empty needle matches at the end (the haystack's length)."],
  php="PHP returns `false` when not found; Pin returns `-1`. There is no offset argument yet.")
f("stripos", S, "stripos(string $haystack, string $needle): int",
  "Like `strpos`, but ASCII letters match either case. -1 when not found.",
  r'''echo stripos("Hello World", "WORLD"), " ", stripos("abc", "z"), "\n";''',
  ["Only A-Z / a-z fold; other letters must match exactly (as PHP 8.2+). Use `mb_strtolower` on both for others."],
  php="PHP returns `false` when not found; Pin returns `-1`.")
f("strripos", S, "strripos(string $haystack, string $needle): int",
  "Like `strrpos`, but ASCII letters match either case. -1 when not found.",
  r'''echo strripos("a.TXT.txt", ".TXT"), "\n";''',
  php="PHP returns `false` when not found; Pin returns `-1`.")
f("substr_count", S, "substr_count(string $haystack, string $needle): int",
  "How many times `$needle` occurs, not counting overlaps.",
  r'''echo substr_count("a,b,,c", ","), " ", substr_count("aaa", "aa"), "\n";''',
  ["An empty needle panics, as PHP throws."],
  php="No offset / length arguments yet.")
f("str_contains", S, "str_contains(string $haystack, string $needle): bool", "Whether `$needle` occurs in `$haystack`.",
  r'''echo str_contains("pineapple", "apple") ? "yes" : "no", "\n";''')
f("str_starts_with", S, "str_starts_with(string $s, string $prefix): bool", "Whether `$s` begins with `$prefix`.",
  r'''echo str_starts_with("/user/42", "/user/") ? "yes" : "no", "\n";''')
f("str_ends_with", S, "str_ends_with(string $s, string $suffix): bool", "Whether `$s` ends with `$suffix`.",
  r'''echo str_ends_with("photo.png", ".png") ? "yes" : "no", "\n";''')
f("str_repeat", S, "str_repeat(string $s, int $times): string", "`$s` repeated `$times` times.",
  r'''echo str_repeat("ab", 3), "|", str_repeat("x", 0), "|\n";''',
  ["A negative count panics; a result too large to allocate panics."])
f("strtolower", S, "strtolower(string $s): string", "Lower-case copy; only A–Z change.",
  r'''echo strtolower("Hello ÄB ไทย"), "\n";''',
  ["Non-ASCII letters are left as they are (PHP 8.2+ behaves the same)."])
f("strtoupper", S, "strtoupper(string $s): string", "Upper-case copy; only a–z change.",
  r'''echo strtoupper("mixed Case"), "\n";''')
f("trim", S, "trim(string $s): string", "Copy without leading and trailing whitespace.",
  r'''echo "[", trim("  padded \n"), "]\n";''',
  [r"Removes spaces, tabs, `\n`, `\r` and `\v`. There is no second argument yet."])
f("sprintf", S, "sprintf(string $format, ...$values): string", "Format values into a string, like C and PHP.",
  r'''echo sprintf("%s: %5.2f baht, %03d items, %x", "tea", 45.5, 7, 255), "\n";
echo sprintf("[%-6s] [%6s] %+d %.1e %%", "ab", "ab", 3, 1234.5), "\n";''',
  ["`%s` (any value), `%d` `%u` `%x` `%X` `%o` `%b` `%c` (int; `%c` is the character with that code point), "
   "`%f` `%F` `%e` (number), `%%`; flags `-` `+` `0` space, a width and `.precision`.",
   "The format must be a string literal: the compiler checks each value's type against it and the count.",
   "Widths count bytes as in PHP, but `%.2s` never cuts a character in half."],
  php="`sprintf()` without `%1$s` positions or `*` widths.")
f("printf", S, "printf(string $format, ...$values): int", "Print what `sprintf` would give; returns its length in bytes.",
  r'''printf("%-5s|%5.1f|\n", "tea", 2.25);''')
f("date", N, "date(string $format, int $timestamp = time()): string", "A time as text, with PHP's format letters, in UTC.",
  r'''echo date("Y-m-d H:i:s", 0), " ", date("D, jS F Y", 1762646400), " ", date("c", 1762646400), "\n";''',
  ["Letters: `d D j l N S w z F m M n t L Y y a A g G h H i s v u e T P p O Z U c r`; `\\` before a letter keeps it "
   "as it is. Anything else is copied.",
   "Always UTC: Pin has no time zones yet (`T` is `UTC`, `P` is `+00:00`). For an API, `date(\"c\")` (ISO 8601) "
   "or plain `time()` numbers are the usual choice.",
   "A timestamp whose year does not fit in 32 bits (beyond about the year 2,147,483,647 either way) **panics**; "
   "a value from a request can reach it, so check the range first if it comes from outside."],
  php="Like `date()` with `date.timezone=UTC`, except for those huge timestamps: PHP prints their year "
      "(`date(\"Y\", PHP_INT_MAX)` is 292277026596), Pin panics.")
f("str_pad", S, "str_pad(string $s, int $length, string $pad = \" \", int $type = STR_PAD_RIGHT): string",
  "Pad a string to `$length` bytes.",
  r'''echo "[", str_pad("7", 3, "0", STR_PAD_LEFT), "] [", str_pad("ab", 6), "] [", str_pad("ab", 6, "-", STR_PAD_BOTH), "]\n";''',
  ["`STR_PAD_RIGHT` (default), `STR_PAD_LEFT`, `STR_PAD_BOTH`. Lengths are bytes, as in PHP; only whole characters "
   "of `$pad` are added, so the result can be a little shorter with a Thai `$pad`."])
f("mb_str_pad", S, "mb_str_pad(string $s, int $length, string $pad = \" \", int $type = STR_PAD_RIGHT): string",
  "Pad a string to `$length` characters (code points).",
  r'''echo "[", mb_str_pad("ไทย", 6, "-"), "] [", mb_str_pad("ab", 5, "ไ", STR_PAD_LEFT), "]\n";''',
  ["For Thai with vowels and tone marks, a reader sees fewer characters than there are code points: pad with "
   "`grapheme_strlen()` when the column must line up."], php="PHP 8.3's mb_str_pad().")
f("STR_PAD_LEFT", S, "STR_PAD_LEFT: int", "For `str_pad()`: pad on the left.", r'''echo STR_PAD_LEFT, "\n";''', kind="constant")
f("STR_PAD_RIGHT", S, "STR_PAD_RIGHT: int", "For `str_pad()`: pad on the right (the default).", r'''echo STR_PAD_RIGHT, "\n";''', kind="constant")
f("STR_PAD_BOTH", S, "STR_PAD_BOTH: int", "For `str_pad()`: pad both sides.", r'''echo STR_PAD_BOTH, "\n";''', kind="constant")
f("ucwords", S, "ucwords(string $s): string", "Upper-case the first letter of every word (ASCII a–z).",
  r'''echo ucwords("hello big world"), "\n";''')
f("strrev", S, "strrev(string $s): string", "The string backwards, by what a reader sees as characters.",
  r'''echo strrev("stressed"), " ", strrev("ไทย"), "\n";''',
  php="PHP reverses bytes, which breaks UTF-8 text; Pin reverses grapheme clusters (Thai marks stay on their letter).")
f("is_numeric", S, "is_numeric(string $s): bool", "Whether the text is a number PHP would accept (`12`, `-1.5`, `2e3`, spaces around).",
  r'''foreach (["12", " 1.5 ", "1e3", "12abc", ""] as $s) { echo is_numeric($s) ? "y" : "n"; }
echo "\n";''', ["Check with it, then read the value with `intval()` / `floatval()`."], php="For strings (PHP's also takes ints and floats).")
f("str_replace", S, "str_replace(string $search, string $replace, string $subject): string",
  "Replace every `$search` in `$subject`.",
  r'''echo str_replace("cat", "dog", "cat and catalog"), " ", str_replace("-", "", "08-1234-5678"), "\n";''',
  ["Left to right, matches do not overlap; an empty `$search` changes nothing."],
  php="`str_replace()` with three strings (no arrays, no count argument).")
f("ltrim", S, "ltrim(string $s): string", "Copy without leading whitespace (as `trim()`).",
  r'''echo "[", ltrim("  x  "), "]\n";''')
f("rtrim", S, "rtrim(string $s): string", "Copy without trailing whitespace (as `trim()`).",
  r'''echo "[", rtrim("  x  \n"), "]\n";''')
f("ucfirst", S, "ucfirst(string $s): string", "Copy with the first letter in upper case (ASCII a–z).",
  r'''echo ucfirst("hello world"), "\n";''', php="Like PHP 8.2+: only a-z.")
f("lcfirst", S, "lcfirst(string $s): string", "Copy with the first letter in lower case (ASCII A–Z).",
  r'''echo lcfirst("HelloWorld"), "\n";''')
f("htmlspecialchars", S, "htmlspecialchars(string $s): string",
  "Escape `& < > \" '` for HTML, so text from users cannot become markup.",
  r'''echo htmlspecialchars("<b>Tom & 'Jerry'</b>"), "\n";''',
  ["Use it on every value you put into HTML (`response_header(\"Content-Type\", \"text/html; charset=utf-8\")`)."],
  php="`htmlspecialchars($s)` with PHP 8.1's defaults (`ENT_QUOTES`).")
f("base64_encode", S, "base64_encode(string $s): string", "Standard base64 (RFC 4648) of the bytes of a string.",
  r'''echo base64_encode("user:secret"), "\n";''')
f("base64_decode", S, "base64_decode(string $s): string throws", "The text a base64 string holds.",
  r'''$auth = "Basic dXNlcjpzZWNyZXQ=";
echo try base64_decode(substr($auth, 6)), "\n";
echo try base64_decode("%%%") catch ($e) { "error " . $e->code; }, "\n";''',
  ["Reads the standard and the URL-safe alphabet (`-` `_`), with or without `=` padding; whitespace is skipped.",
   "Fails with 400 for other characters, and when the decoded bytes are not UTF-8 text (Pin has no binary "
   "strings yet)."],
  php="PHP returns `false` (or the bytes) instead of failing.")
f("rawurldecode", S, "rawurldecode(string $s): string", "Decode `%XX` (the opposite of `rawurlencode`).",
  r'''echo rawurldecode("tea%20%26%20cake%2F%E0%B9%84"), "\n";''',
  ["Bytes that are not UTF-8 after decoding become U+FFFD. `query_param()` already decodes query values."])
f("urldecode", S, "urldecode(string $s): string", "Like `rawurldecode`, and `+` becomes a space (form encoding).",
  r'''echo urldecode("tea+%26+cake"), "\n";''')
f("number_format", S, "number_format(float $x, int $decimals = 0, string $point = \".\", string $thousands = \",\"): string",
  "A number with grouped thousands, rounded to `$decimals` places.",
  r'''echo number_format(1234567.891), " ", number_format(1234567.891, 2), " ", number_format(4500 / 100, 2, ".", ""), "\n";''',
  ["For money keep integer satang/cents and format at the end: `number_format($satang / 100, 2)`."],
  php="Same as PHP's.")
f("explode", S, "explode(string $separator, string $s): list<string>", "Split a string into a list of strings.",
  r'''echo json_encode(explode(",", "a,b,,c")), " ", count(explode(",", "")), "\n";''',
  ["Empty pieces are kept. Splitting an empty string gives one empty piece.",
   "An empty separator panics (PHP throws a ValueError)."],
  php="Same argument order as PHP. There is no `$limit` argument yet.")
f("implode", S, "implode(string $glue, list<string|int|float> $xs): string", "Join a list into one string.",
  r'''echo implode(", ", ["tea", "cake"]), " | ", implode("-", [1, 2, 3]), "\n";''',
  ["Works on `list<string>`, `list<int>` and `list<float>`, not `list<bool>`."],
  php="Only the `implode($glue, $list)` order is accepted.")
f("PHP_EOL", S, "PHP_EOL: string", r'The string `"\n"`.', r'''echo "line", PHP_EOL;''', kind="constant")

# ----------------------------------------------------------------------------------------- lists and maps
f("array_map", L, "array_map(fn(T): R $f, list<T> $xs): list<R>", "A new list: the function applied to each item.",
  r'''echo json_encode(array_map(fn($satang) => number_format($satang / 100, 2), [4500, 12000])), "\n";
function label(int $satang): string { return "฿" . number_format($satang / 100, 2); }
echo json_encode(array_map(label(...), [4500])), json_encode(array_map("strtoupper", ["tea"])), "\n";''',
  ["`$f` is a closure (`fn($x) => ...`, whose parameter type comes from the list), a function value "
   "(`label(...)`), or a function's name as a string; it cannot be `throws`.",
   "One-argument built-ins work by name too: `array_map(\"strtoupper\", $names)`, `array_map(\"intval\", $parts)`, "
   "`array_filter($xs, \"ctype_digit\")`."],
  php="Like PHP with one list; the closure reads the variables around it (no `use` needed for `fn`).")
f("array_filter", L, "array_filter(list<T> $xs, fn(T): bool $keep): list<T>", "A new list of the items the function keeps.",
  r'''$limit = 100;
echo json_encode(array_filter([45, 120, 30], fn($price) => $price < $limit)), "\n";''',
  ["`$keep` is a closure, a function value or a function name `(T $x): bool`. The kept items are copied, and the "
   "new list is renumbered from 0 (PHP keeps the old keys)."],
  php="PHP keeps the original keys; Pin's result is a list numbered from 0.")
f("array_key_first", L, 'array_key_first(map<K,V> $m): ?K', 'The first key of a map, or null when it is empty.',
  r'''echo array_key_first(["b" => 2, "a" => 1]) ?? "none", "\n";''')
f("array_key_last", L, 'array_key_last(map<K,V> $m): ?K', 'The last key of a map, or null when it is empty.',
  r'''echo array_key_last([3 => "c", 7 => "g"]) ?? -1, "\n";''')
f("ksort", L, "ksort(map<K,V> $m): void", "Sort a map by its keys, in place.",
  r'''map<string,int> $m = ["b" => 2, "a" => 1];
ksort($m);
echo json_encode($m), "\n";''',
  ["Stable, as PHP 8. `krsort()` sorts the other way."])
f("krsort", L, "krsort(map<K,V> $m): void", "Sort a map by its keys, largest first, in place.",
  r'''map<int,string> $m = [1 => "a", 3 => "c"];
krsort($m);
echo json_encode($m), "\n";''')
f("asort", L, "asort(map<K,V> $m): void", "Sort a map by its values (int, float, bool or string), keeping each key with its value.",
  r'''map<string,int> $votes = ["tea" => 5, "coffee" => 9, "milk" => 2];
asort($votes);
echo json_encode($votes), "\n";''',
  ["`arsort()` sorts the other way (largest first)."])
f("arsort", L, "arsort(map<K,V> $m): void", "Sort a map by its values, largest first, keeping the keys.",
  r'''map<string,int> $votes = ["tea" => 5, "coffee" => 9, "milk" => 2];
arsort($votes);
echo json_encode(array_keys($votes)), "\n";''')
f("range", L, "range(int $from, int $to, int $step = 1): list<int>", "The ints from `$from` to `$to` (counting down when `$from` is larger).",
  r'''echo json_encode(range(1, 5)), json_encode(range(10, 0, 5)), "\n";
foreach (range(1, 3) as $i) { echo $i; }
echo "\n";''',
  ["A step of 0 panics. Ints only (a for loop for floats)."])
f("array_count_values", L, "array_count_values(list<int|string> $xs): map<T,int>", "How many times each value occurs, in first-seen order.",
  r'''echo json_encode(array_count_values(["tea", "milk", "tea"])), "\n";''')
f("array_flip", L, "array_flip(map<K,V> $m): map<V,K>", "Values become keys and keys values (values must be int or string).",
  r'''echo json_encode(array_flip(["a" => "x", "b" => "y"])), "\n";''',
  ["When two keys have the same value, the later one wins (as PHP)."])
f("array_combine", L, "array_combine(list<K> $keys, list<V> $values): map<K,V>", "A map from a list of keys and a list of values.",
  r'''echo json_encode(array_combine(["id", "qty"], [7, 2])), "\n";''',
  ["Lists of different lengths panic (PHP throws)."])
f("array_reduce", L, "array_reduce(list<T> $xs, fn(C, T): C $f, C $initial): C", "Fold a list into one value.",
  r'''echo array_reduce([45, 120, 30], fn($sum, $p) => $sum + $p, 0), " ", array_reduce(["a", "b"], fn($s, $x) => $s . $x . ";", ""), "\n";''',
  ["The carry's type is the type of `$initial`; the function gets the carry and an item and gives the next carry."])
f("usort", L, "usort(list<T> $xs, fn(T, T): int $compare): void", "Sort a list in place with your own comparison function.",
  r'''class Item { public function __construct(public string $name, public int $price) {} }
function by_price(Item $a, Item $b): int { return $a->price - $b->price; }
list<Item> $items = [new Item("cake", 120), new Item("tea", 45), new Item("rice", 30)];
usort($items, "by_price");
foreach ($items as $i) { echo $i->name, " "; }
usort($items, fn($a, $b) => $b->price <=> $a->price);
echo "| most expensive: ", $items[0]->name;
echo "\n";''',
  ["`$compare` is a closure `fn($a, $b) => $a->x <=> $b->x`, a function value, or a function's name, `(T $a, T $b): "
   "int`: negative puts `$a` first, positive `$b`, 0 keeps their order (the sort is stable). It cannot be `throws`.",
   "Lists of int, float, string, objects, lists or maps. A list of bools: `sort()`."],
  php="Same as PHP 8 (stable).")
f("array_pop", L, "array_pop(list<T> $xs): ?T", "Take the last item out of the list, or null when it is empty.",
  r'''list<int> $stack = [1, 2, 3];
$top = array_pop($stack);
echo $top ?? -1, " ", count($stack), "\n";''',
  ["The item moves out to the result (no copy); `array_pop($xs) ?? $default` when the list may be empty."],
  php="Same, null when empty (Pin's result type is `?T`).")
f("array_shift", L, "array_shift(list<T> $xs): ?T", "Take the first item out of the list, or null when it is empty.",
  r'''list<string> $queue = ["a", "b"];
echo array_shift($queue) ?? "none", " ", json_encode($queue), "\n";''', ["Moves every other item down: O(n)."])
f("array_slice", L, "array_slice(list<T> $xs, int $offset, int $length = rest): list<T>", "A copy of part of a list.",
  r'''echo json_encode(array_slice([1, 2, 3, 4, 5], 1, 2)), json_encode(array_slice([1, 2, 3, 4, 5], -2)), "\n";''',
  ["`substr()`'s rules for negative values, counted in items. The items are copied."])
f("array_merge", L, "array_merge(list<T> $a, list<T> $b): list<T>", "A new list: the items of `$a`, then those of `$b` (copied).",
  r'''echo json_encode(array_merge([1, 2], [3])), "\n";''', php="Two lists of one type (no maps, no more than two).")
f("array_reverse", L, "array_reverse(list<T> $xs): list<T>", "A copy of the list in reverse order.",
  r'''echo json_encode(array_reverse(["a", "b", "c"])), "\n";''')
f("array_search", L, "array_search(T $value, list<T> $xs): int", "The index of the first item equal to `$value`, or -1.",
  r'''echo array_search("b", ["a", "b"]), " ", array_search(9, [1, 2]), "\n";''',
  php="PHP returns `false` when not found; Pin returns `-1` (as `strpos`). Strict comparison.")
f("array_unique", L, "array_unique(list<T> $xs): list<T>", "The list without repeated items (first ones kept, in order).",
  r'''echo json_encode(array_unique(["b", "a", "b", "c", "a"])), "\n";''', ["Lists of int, float, bool or string."])
f("in_array", L, "in_array(T $value, list<T> $xs): bool", "Whether the list holds the value (lists of int, float, bool, string).",
  r'''echo in_array("tea", ["coffee", "tea"]) ? "yes" : "no", " ", in_array(4, [1, 2, 3]) ? "yes" : "no", "\n";''',
  ["Compares strictly, like `in_array($v, $xs, true)`. For many lookups use a `map<string,bool>` and `isset()`."])
f("array_keys", L, "array_keys(map<K,V> $m): list<K>", "The keys of a map, in insertion order.",
  r'''echo json_encode(array_keys(["a" => 1, "b" => 2])), "\n";''')
f("array_values", L, "array_values(map<K,V> $m): list<V>", "The values of a map, in insertion order (copied).",
  r'''echo json_encode(array_values(["a" => 1, "b" => 2])), "\n";''', ["Not for maps of `?int` / `?float` / `?bool` yet."])
f("array_sum", L, "array_sum(list<int> $xs): int  /  array_sum(list<float> $xs): float", "The sum of a list of numbers.",
  r'''echo array_sum([1, 2, 3]), " ", array_sum([0.5, 0.25]), "\n";''', ["Ints wrap around like `+`."])
f("count", L, "count(list|map $xs): int", "Number of items in a list or entries in a map.",
  r'''echo count([1, 2, 3]), " ", count(["a" => 1]), "\n";''')
f("fill", L, "fill(int $n, int|float|bool|string $value): list", "A new list with `$n` copies of `$value`.",
  r'''$flags = fill(3, false);
$flags[1] = true;
echo json_encode($flags), " ", json_encode(fill(2, "x")), "\n";''',
  ["A negative or impossibly large `$n` panics."], php="Pin's version of `array_fill(0, $n, $value)`.")
f("copy", L, "copy(list|map|object|string|?T $x): same type", "An independent copy you own, with everything inside it.",
  r'''$a = [1, 2];
$b = copy($a);
$b[] = 3;
$grid = [[1], [2]];
$g2 = copy($grid);
$g2[0][] = 9;
echo count($a), " ", count($b), " ", json_encode($grid), " ", json_encode($g2), "\n";''',
  ["Lists, maps and objects move on `$b = $a`; use `copy()` when you need two of them.",
   "A function parameter is read-only; `copy()` it before changing it (or declare it `&`).",
   "Copies deeply: nested lists, maps and objects are copied too. A value holding a `db` or `rows` cannot be copied."])
f("sort", L, "sort(list $xs): void", "Sort a list variable in place, smallest first.",
  r'''$xs = [3, 1, 2];
sort($xs);
$names = ["bob", "Alice", "carol"];
sort($names);
echo json_encode($xs), " ", json_encode($names), "\n";''',
  ["Works on lists of int, float, bool and string; strings sort by bytes, so upper case comes before lower case.",
   "The argument must be a list variable you own (not a parameter, not an expression), and not one a `foreach` is walking."],
  php="There are no sort flags or custom comparisons (`usort`) yet.")
f("rsort", L, "rsort(list $xs): void", "Sort a list variable in place, largest first.",
  r'''$xs = [3, 1, 2];
rsort($xs);
echo json_encode($xs), "\n";''',
  ["Same rules as `sort()`."])
f("isset", L, "isset($list[$i] | $map[$key] | ?T $x): bool", "Whether a list index is in range, a map key exists, or a ?T variable is not null.",
  r'''$m = ["tea" => 40];
$xs = [10, 20];
echo isset($m["tea"]) ? "y" : "n", isset($m["cake"]) ? "y" : "n", isset($xs[1]) ? "y" : "n", isset($xs[5]) ? "y" : "n", "\n";
?string $note = null;
echo isset($note) ? "set" : "null", "\n";''',
  ["Use it (or `??`) before reading a key that may be missing: reading a missing map key panics.",
   "`isset($x)` on a `?T` variable is the same as `$x !== null`, and like it, counts `$x` as checked in the "
   "branch where it is true."],
  php="Works on one list item, one map entry, or one `?T` variable; not on a property path or an expression.")
f("array_key_exists", L, "array_key_exists(key, map|list $m): bool", "Same as `isset($m[$key])`.",
  r'''$m = ["a" => 1];
echo array_key_exists("a", $m) ? "yes" : "no", "\n";''',
  ["The container must be a variable or a function result, not a literal."])
f("unset", L, "unset($map[$key]): void", "Remove a map entry (nothing happens if it is missing).",
  r'''$m = ["a" => 1, "b" => 2];
unset($m["a"]);
unset($m["zzz"]);
echo json_encode($m), "\n";''',
  ["Maps only. To drop items from a list, build a new list without them.",
   "Not allowed while a `foreach` walks the map."])

# ----------------------------------------------------------------------------------------- numbers
f("intdiv", N, "intdiv(int $a, int $b): int", "Integer division, rounding toward zero.",
  r'''echo intdiv(7, 2), " ", intdiv(-7, 2), "\n";''',
  ["`/` always gives a float, like PHP; use `intdiv()` for list indexes and counts.",
   "Division by zero panics; `intdiv(PHP_INT_MIN, -1)` panics (there is no int answer)."])
f("round", N, "round(float $x, int $digits = 0): float", "Round half away from zero, like PHP.",
  r'''echo round(2.5), " ", round(-2.5), " ", round(1.955, 2), " ", round(1234.5, -2), "\n";''',
  ["`round(1.955, 2)` is 1.96 as in PHP, though the stored double is a little below 1.955.",
   "The result is a float; `(int)round($x)` for an int."])
f("floor", N, "floor(float $x): float", "The largest whole number not above `$x`.",
  r'''echo floor(2.7), " ", floor(-2.1), "\n";''')
f("ceil", N, "ceil(float $x): float", "The smallest whole number not below `$x`.",
  r'''echo ceil(2.1), " ", ceil(-2.7), "\n";''')
f("abs", N, "abs(int|float $x): int|float", "The value without its sign (the same type).",
  r'''echo abs(-7), " ", abs(-2.5), "\n";''', ["`abs(PHP_INT_MIN)` wraps to itself, like `-`."])
f("max", N, "max(int|float $a, int|float $b): int|float  /  max(list<int|float> $xs)", "The larger of two numbers, or the largest item of a list.",
  r'''echo max(3, 9), " ", max(2, 2.5), " ", max([4, 11, 7]), "\n";''',
  ["An int and a float give a float. `max([])` panics (PHP throws)."], php="Numbers only (no strings, no more than two values).")
f("min", N, "min(int|float $a, int|float $b): int|float  /  min(list<int|float> $xs)", "The smaller of two numbers, or the smallest item of a list.",
  r'''echo min(3, 9), " ", min([4.5, -1.0]), "\n";''', ["`min([])` panics (PHP throws)."])
f("pow", N, "pow(int|float $base, int|float $exp): int|float", "`$base` to the power `$exp`, the same as `$base ** $exp`.",
  r'''echo pow(2, 10), " ", 2 ** 0.5, " ", 2.0 ** -1, " ", -2 ** 2, "\n";''',
  ["Two ints give an int (wrapping past 64 bits, like `*`); an int base with a negative int exponent panics: write `2.0 ** -1`.", "`**` binds tighter than unary minus and from the right, as in PHP: `2 ** 3 ** 2` is 512."])
f("fmod", N, "fmod(float $x, float $y): float", "The remainder of `$x / $y` for floats.",
  r'''echo fmod(10, 3), " ", fmod(-7.5, 2), "\n";''')
f("log", N, "log(float $x, float $base = M_E): float", "Natural logarithm, or in another base.",
  r'''echo log(M_E), " ", log(8, 2), "\n";''')
f("log10", N, "log10(float $x): float", "Base-10 logarithm.",
  r'''echo log10(1000), "\n";''')
f("exp", N, "exp(float $x): float", "e to the power `$x`.",
  r'''echo exp(0), " ", round(exp(1), 5), "\n";''')
f("sin", N, "sin(float $x): float", "Sine (radians).",
  r'''echo round(sin(M_PI / 2), 6), "\n";''')
f("cos", N, "cos(float $x): float", "Cosine (radians).",
  r'''echo cos(0), "\n";''')
f("tan", N, "tan(float $x): float", "Tangent (radians).",
  r'''echo round(tan(M_PI / 4), 6), "\n";''')
f("asin", N, "asin(float $x): float", "Arc sine, in radians.",
  r'''echo round(asin(1), 4), "\n";''')
f("acos", N, "acos(float $x): float", "Arc cosine, in radians.",
  r'''echo acos(1), "\n";''')
f("atan", N, "atan(float $x): float", "Arc tangent, in radians.",
  r'''echo round(atan(1), 4), "\n";''')
f("atan2", N, "atan2(float $y, float $x): float", "The angle of the point (`$x`, `$y`), in radians.",
  r'''echo round(atan2(1, 1), 4), "\n";''')
f("pi", N, "pi(): float", "π, the same as `M_PI`.",
  r'''echo round(pi(), 5), "\n";''')
f("is_nan", N, "is_nan(float $x): bool", "Whether `$x` is NaN (not a number).",
  r'''echo is_nan(NAN) ? "nan" : "number", " ", is_nan(0.5) ? "nan" : "number", "\n";''')
f("is_finite", N, "is_finite(float $x): bool", "Whether `$x` is neither infinite nor NaN.",
  r'''echo is_finite(1.5) ? "yes" : "no", " ", is_finite(INF) ? "yes" : "no", "\n";''')
f("is_infinite", N, "is_infinite(float $x): bool", "Whether `$x` is INF or -INF.",
  r'''echo is_infinite(-INF) ? "yes" : "no", "\n";''')
f("M_PI", N, "M_PI: float", "π.",
  r'''echo round(M_PI, 5), "\n";''', kind="constant")
f("M_E", N, "M_E: float", "e, the base of natural logarithms.",
  r'''echo round(M_E, 5), "\n";''', kind="constant")
f("NAN", N, "NAN: float", "Not a number.",
  r'''echo is_nan(NAN) ? "nan" : "number", "\n";''', kind="constant")
f("INF", N, "INF: float", "Infinity (`-INF` for minus infinity).",
  r'''echo INF > 1e308 ? "bigger" : "not", "\n";''', kind="constant")
f("PHP_FLOAT_EPSILON", N, "PHP_FLOAT_EPSILON: float", "The smallest float x with 1.0 + x != 1.0.",
  r'''echo PHP_FLOAT_EPSILON < 0.000001 ? "tiny" : "big", "\n";''', kind="constant")
f("PHP_FLOAT_MAX", N, "PHP_FLOAT_MAX: float", "The largest float.",
  r'''echo PHP_FLOAT_MAX > 1e307 ? "huge" : "small", "\n";''', kind="constant")
f("PHP_FLOAT_MIN", N, "PHP_FLOAT_MIN: float", "The smallest positive normal float.",
  r'''echo PHP_FLOAT_MIN > 0 ? "positive" : "zero", "\n";''', kind="constant")
f("sqrt", N, "sqrt(int|float $x): float", "Square root.",
  r'''echo sqrt(16), " ", sqrt(2.0), "\n";''',
  ["`sqrt` of a negative number gives NAN."])
f("wrapping_add", N, "wrapping_add(int $a, int $b): int", "`$a + $b`, wrapping around on 64-bit overflow on purpose.",
  r'''echo wrapping_add(PHP_INT_MAX, 1) == PHP_INT_MIN ? "wrapped" : "no", "\n";''',
  ["Plain `+ - *` also wrap today, but only these functions promise it: use them in hashes and checksums so the "
   "code stays correct when overflow checks are added."])
f("wrapping_sub", N, "wrapping_sub(int $a, int $b): int", "`$a - $b` with 64-bit wrap-around.",
  r'''echo wrapping_sub(PHP_INT_MIN, 1) == PHP_INT_MAX ? "wrapped" : "no", "\n";''')
f("wrapping_mul", N, "wrapping_mul(int $a, int $b): int", "`$a * $b` with 64-bit wrap-around.",
  r'''$h = 0;
foreach ([104, 105] as $c) { $h = wrapping_mul(wrapping_add($h, $c), 1099511628211); }
echo $h, "\n";''')
f("time", N, "time(): int", "The current time as seconds since 1970-01-01 00:00 UTC (Unix time).",
  r'''$expires = time() + 3600;               // one hour from now
echo $expires > time() ? "valid\n" : "expired\n";''',
  ["The system's wall clock: it moves when the clock is set, so use it for expiry times and timestamps, not to "
   "measure how long something took.",
   "Keep times as Unix seconds in the database (`INTEGER` / `BIGINT`): the same on SQLite and PostgreSQL."],
  php="`time()`. No `date()` / `microtime()` yet.")
f("PHP_INT_MAX", N, "PHP_INT_MAX: int", "The largest int, 9223372036854775807.",
  r'''echo PHP_INT_MAX, "\n";''', kind="constant")
f("PHP_INT_MIN", N, "PHP_INT_MIN: int", "The smallest int, -9223372036854775808.",
  r'''echo PHP_INT_MIN, "\n";''', kind="constant")

# ----------------------------------------------------------------------------------------- conversions
f("intval", V, "intval(string|float|bool|int $x): int", "Convert to int.",
  r'''echo intval("42"), " ", intval("  -7kg"), " ", intval("abc"), " ", intval(3.9), " ", intval("99999999999999999999"), "\n";''',
  ['From a string: optional spaces and sign, then digits; anything else stops the number, so `"abc"` is 0.',
   "Too big for an int: `PHP_INT_MAX` / `PHP_INT_MIN`, like PHP — range-check numbers that come from requests.",
   "From a float: drops the fraction; NAN, INF or out-of-range floats panic."])
f("floatval", V, "floatval(string|int|float $x): float", "Convert to float.",
  r'''echo floatval("2.5kg"), " ", floatval("-1.25e2"), " ", floatval("abc"), " ", floatval(3), "\n";''',
  ['From a string: the leading number; `"abc"` is 0.'])
f("strval", V, "strval(int|float|bool|string $x): string", "Convert to string, the way `echo` prints it.",
  r'''echo strval(42) . "|" . strval(2.50) . "|" . strval(true) . "|" . strval(false) . "|\n";''',
  ['Floats print like PHP: whole floats lose `.0` (`2.0` prints `2`). `true` is `"1"`, `false` is `""`.'])
f("(int)", V, "(int) $x", "Cast to int: the same as `intval()`.",
  r'''echo (int)"12" + (int)2.9, "\n";''', kind="cast")
f("(float)", V, "(float) $x", "Cast to float from int or string: the same as `floatval()`.",
  r'''echo (float)7 / 2, " ", (float)"0.5", "\n";''', kind="cast")
f("(string)", V, "(string) $x", "Cast to string: the same as `strval()`.",
  r'''echo (string)5 . "!", "\n";''', kind="cast",
  notes=["There is no `(bool)` cast: compare instead, e.g. `$n != 0`."])

# ----------------------------------------------------------------------------------------- json
f("json_validate", J, 'json_validate(string $json): bool', 'Whether the text is valid JSON.',
  r'''echo json_validate("{\"a\":[1,2]}") ? "valid" : "invalid", " ", json_validate("{a:1}") ? "valid" : "invalid", "\n";''', php="PHP 8.3's json_validate().")
f("JSON_PRETTY_PRINT", J, "JSON_PRETTY_PRINT: int", "For `json_encode($v, JSON_PRETTY_PRINT)`: indented output, as PHP.",
  r'''echo json_encode(["a" => [1, 2]], JSON_PRETTY_PRINT), "\n";''', kind="constant")
f("JSON_UNESCAPED_SLASHES", J, "JSON_UNESCAPED_SLASHES: int", "Accepted for PHP code; Pin never escapes `/`.", r'''echo JSON_UNESCAPED_SLASHES, "\n";''', kind="constant")
f("JSON_UNESCAPED_UNICODE", J, "JSON_UNESCAPED_UNICODE: int", "Accepted for PHP code; Pin writes UTF-8 as it is.", r'''echo JSON_UNESCAPED_UNICODE, "\n";''', kind="constant")
f("JSON_THROW_ON_ERROR", J, "JSON_THROW_ON_ERROR: int", "Accepted for PHP code; `json_encode` cannot fail in Pin.", r'''echo JSON_THROW_ON_ERROR, "\n";''', kind="constant")
f("json_encode", J, "json_encode(int|float|bool|string|list|map|object|?T $x, int $flags = 0): string", "JSON text for a value (`JSON_PRETTY_PRINT` to indent).",
  r'''class Line {
    public function __construct(public string $item, public int $qty, private int $cost) {}
}
echo json_encode(["name" => "ไทย", "note" => "a\"b"]), " ", json_encode([1.5, 2.0]), " ", json_encode("x"), "\n";
echo json_encode([new Line("tea", 2, 80)]), " ", json_encode([[1, 2], [3]]), "\n";''',
  ["UTF-8 text is kept as is (like `JSON_UNESCAPED_UNICODE`); whole floats keep `.0`.",
   "Objects become JSON objects of their public properties, in declaration order; private properties are left out.",
   "A map has one value type; for a JSON object with mixed values, use a class.",
   "A null `?T` value (or property) is written `null`; null properties are kept in the output, like PHP."],
  php=r"PHP escapes non-ASCII as `\uXXXX` and drops `.0` unless `JSON_PRESERVE_ZERO_FRACTION` is set.")
f("json_raw", J, "json_raw(string $json, string $key): string",
  "The JSON text of one value of an object (an object, an array or anything), to read further with the json_* functions.",
  r'''$body = "{\"params\": {\"name\": \"add\", \"arguments\": {\"a\": 5, \"b\": 10}}}";
$params = json_raw($body, "params");
$args = json_raw($params, "arguments");
echo json_string($params, "name"), " ", json_int($args, "a") + json_int($args, "b"), "\n";''',
  ['`""` when the key is missing or the text is not a JSON object.',
   'The key `""` means "the text itself": `json_string(json_at($list, 0), "")` reads an array item.',
   "The text is copied as it was sent, so `json_raw($body, \"id\")` can be written back into an answer as is."],
  php="Instead of `json_decode($body, true)['params']['arguments']`: one level at a time.")
f("json_len", J, "json_len(string $json): int",
  "The number of items of a JSON array (or keys of an object); -1 when the text is neither.",
  r'''echo json_len("[1, 2, 3]"), " ", json_len("{\"a\": 1}"), " ", json_len("7"), "\n";''')
f("json_at", J, "json_at(string $json, int $i): string",
  "The JSON text of item `$i` (from 0) of a JSON array, or `\"\"` when there is no such item.",
  r'''$tags = "[\"tea\", \"cake\"]";
for ($i = 0; $i < json_len($tags); $i++) {
    echo json_string(json_at($tags, $i), ""), "\n";
}''',
  ['Read an item with key `""`: `json_int(json_at($nums, 0), "")`; an item that is an object with its keys.'])
f("json_has", J, "json_has(string $json, string $key): bool", "Whether a JSON object has a top-level key.",
  r'''$b = "{\"title\": \"tea\", \"qty\": null}";
echo json_has($b, "title") ? "y" : "n", json_has($b, "qty") ? "y" : "n", json_has($b, "x") ? "y" : "n", json_has("not json", "title") ? "y" : "n", "\n";''',
  ["True even when the value is `null`. False when the text is not a JSON object."])
f("json_decode", J, "json_decode(string $json): T throws", "Build an object of a class from JSON text, checking every field.",
  r'''class Order {
    public function __construct(public string $item, public int $qty) throws {
        if ($qty < 1 || $qty > 100) { throw error(400, "qty must be 1-100"); }
    }
}
Order $o = try json_decode("{\"item\":\"tea\",\"qty\":2}");
echo $o->item, " x", $o->qty, "\n";
Order $bad = try json_decode("{\"item\":\"tea\",\"qty\":\"2\"}") catch ($e) { echo $e->code, " ", $e->message, "\n"; return; };''',
  ["The class comes from where the value goes: `Order $o = try json_decode($body);`, or `return try "
   "json_decode($body);` in a function declared `: Order throws`. The top level must be a JSON object.",
   "Strict: a missing field, an unknown field, a field given twice, a wrong type (`\"2\"` for an int, `1.5` for "
   "an int, `null`), invalid JSON or nesting deeper than 64 levels fail with `error(400, \"<path>: <what>\")`, "
   "e.g. `$.lines[1].qty: want an integer, got a string`.",
   "Optional fields: give the constructor parameter a default (`public int $limit = 20`); a field may then be "
   "left out. A `?T` field (`?string $email`) accepts JSON `null` and may also be left out; both give null. "
   "Every other field must be there (a class without `__construct` needs all its public properties).",
   "A class with `__construct` is built by calling it with the JSON fields named like its parameters, so its "
   "checks run (throw `error(400, ...)` there). A class without one gets its public properties filled.",
   "Fields may be int, float (an integer is accepted), bool, string, other classes, `list<T>` and "
   "`map<string,T>` of those, nested to any depth. `map<int,...>` does not compile (JSON keys are strings).",
   "Inside a `throws` handler an escaping 400 answers `{\"error\":\"Bad Request\"}` without the message; catch "
   "it to send the message: `try json_decode($body) catch ($e) { http_status(400); return json_encode([\"error\" "
   "=> $e->message]); }`."],
  php="PHP's `json_decode()` gives an untyped array/stdClass and checks nothing; Pin's builds your class and "
      "checks it (like a typed DTO / Pydantic model).")
f("json_string", J, "json_string(string $json, string $key): string", 'A top-level string value, or `""`.',
  r'''echo json_string("{\"name\": \"Som\\u0e01\", \"n\": 5}", "name"), "|", json_string("{\"n\": 5}", "n"), "|\n";''',
  ['`""` when the key is missing, the value is not a string, or the text is not a JSON object.',
   r'Escapes are decoded (`\n`, `\"`, `\uXXXX` including surrogate pairs).'],
  php="Instead of `json_decode($body, true)['name']`. Pin reads top-level keys of a JSON object with these "
      "functions; nested objects and arrays are skipped safely (a full `json_decode` for nested data comes later).")
f("json_int", J, "json_int(string $json, string $key): int", "A top-level integer value, or 0.",
  r'''echo json_int("{\"qty\": 3}", "qty"), " ", json_int("{\"qty\": 1.5}", "qty"), " ", json_int("{\"qty\": \"3\"}", "qty"), " ", json_int("{\"qty\": 99999999999999999999}", "qty"), "\n";''',
  ['0 when missing, not an integer (`1.5`, `"3"`), or not a JSON object — use `json_has` to tell missing from 0.',
   "Too big for an int: `PHP_INT_MAX` / `PHP_INT_MIN`."])
f("json_float", J, "json_float(string $json, string $key): float", "A top-level number as a float, or 0.0.",
  r'''echo json_float("{\"price\": 12.5}", "price"), " ", json_float("{\"price\": 3}", "price"), " ", json_float("{\"price\": 1e999}", "price"), "\n";''',
  ["Integers are accepted. Out-of-range numbers like `1e999` give 0."])
f("json_bool", J, "json_bool(string $json, string $key): bool", "Whether a top-level value is `true`.",
  r'''echo json_bool("{\"ok\": true}", "ok") ? "y" : "n", json_bool("{\"ok\": 1}", "ok") ? "y" : "n", "\n";''',
  ["Only the JSON literal `true` counts."])

# ----------------------------------------------------------------------------------------- http
f("serve", H, 'serve(int $port, "handler"): void', "Run an HTTP/1.1 server; never returns.",
  r'''function handle(string $method, string $path, string $body): string {
    return json_encode(["you_asked_for" => $path]);
}
serve(8080, "handle");''',
  ["The handler must be `function NAME(string $method, string $path, string $body): string`; its return value "
   "is the response body, sent as `application/json`.",
   "One thread per CPU core (`PN_THREADS=n` to change), keep-alive and pipelining. A panic in the handler "
   "answers 500 and the server keeps running.",
   "Speaks HTTP/1.1 without TLS, by design: put a reverse proxy (Caddy, nginx, a load balancer) in front for "
   "https. It has request/response headers, timeouts and connection limits (see the language guide).",
   "A request whose request line or headers are not exactly what RFC 9112 allows (a space before `:`, a bare CR "
   "or LF, a folded line, a control byte, two `Host` headers) is refused with 400 before the handler runs, so a "
   "proxy in front cannot read it differently (request smuggling). `Transfer-Encoding` gets 501, HTTP/2.0 505."], run=False)
f("http_status", H, "http_status(int $code): void", "Set the status code of the current response (default 200).",
  r'''function handle(string $method, string $path, string $body): string {
    http_status(404);
    return "{\"error\":\"not found\"}";
}
serve(8080, "handle");''', run=False)
f("request_header", H, "request_header(string $name): string",
  'The value of a request header (name matched without case), or `""` when absent.',
  r'''function handle(string $method, string $path, string $body): string {
    $token = request_header("Authorization");          // "Bearer abc..." or ""
    if (!str_starts_with($token, "Bearer ")) { http_status(401); return "{\"error\":\"login first\"}"; }
    return json_encode(["agent" => request_header("User-Agent")]);
}
serve(8080, "handle");''',
  ["Spaces around the value are removed. With the same header twice, the first one is returned.",
   'Outside a `serve()` handler it returns `""`.'], run=False,
  php="Instead of `$_SERVER['HTTP_AUTHORIZATION']` or `getallheaders()['Authorization']`.")
f("request_has_header", H, "request_has_header(string $name): bool",
  "Whether the request has the header, also when its value is empty.",
  r'''function handle(string $method, string $path, string $body): string {
    if (!request_has_header("X-Api-Key")) { http_status(401); return "{\"error\":\"no key\"}"; }
    return "{\"ok\":true}";
}
serve(8080, "handle");''', run=False)
f("request_ip", H, "request_ip(): string", "The client's IP address (the other end of the connection).",
  r'''function handle(string $method, string $path, string $body): string {
    return json_encode(["you" => request_ip()]);        // {"you":"203.0.113.7"}
}
serve(8080, "handle");''',
  ["IPv4 as `\"203.0.113.7\"`, IPv6 as `\"2001:db8::1\"`; `\"\"` outside a request.",
   "Behind a proxy (Caddy for https, design/tls.md) this is the proxy's address, usually `127.0.0.1`; the client's is "
   "then in `X-Forwarded-For`, which only a proxy you run may be trusted to set (Tack's `client_ip()` does that)."],
  run=False, php="`$_SERVER['REMOTE_ADDR']`.")
f("response_header", H, "response_header(string $name, string $value): void",
  "Add a header to the response (for example `Content-Type`, `Location`, `Cache-Control`, `Set-Cookie`).",
  r'''function handle(string $method, string $path, string $body): string {
    if (url_path($path) == "/old") {
        http_status(301);
        response_header("Location", "/new");
        return "";
    }
    response_header("Content-Type", "text/html; charset=utf-8");   // replaces the default application/json
    response_header("Cache-Control", "no-store");
    return "<h1>hello</h1>";
}
serve(8080, "handle");''',
  ["A value with CR, LF or another control character panics (it could inject headers), so it is safe to put "
   "request data in a header.",
   "`Content-Length`, `Connection`, `Transfer-Encoding` and `Date` are set by the server: setting them panics.",
   "Call it more than once to send a header several times (`Set-Cookie`). A panic answers 500 without these "
   "headers. Outside a handler it panics."], run=False,
  php="Instead of `header('Name: value')` and `setcookie()`.")
f("url_path", H, "url_path(string $path): string", "The request path without its query string.",
  r'''echo url_path("/orders?item=tea&qty=2"), " ", url_path("/health"), "\n";''')
f("query_param", H, "query_param(string $path, string $key): string", 'One value from the query string, decoded, or `""`.',
  r'''$p = "/search?q=green+tea&city=%E0%B8%81%E0%B8%97%E0%B8%A1";
echo query_param($p, "q"), "|", query_param($p, "city"), "|", query_param($p, "page"), "|\n";''',
  ["`%XX` and `+` are decoded. With a repeated key, the first one wins.",
   "Use `query_has` to tell a missing key from an empty value."],
  php="Pin's version of `$_GET[$key]`.")
f("query_has", H, "query_has(string $path, string $key): bool", "Whether the query string has `$key`, even with an empty value.",
  r'''echo query_has("/p?limit=", "limit") ? "y" : "n", query_has("/p?debug", "debug") ? "y" : "n", query_has("/p", "limit") ? "y" : "n", "\n";''')
f("form_param", H, "form_param(string $body, string $key): string", 'One value from a form body (`a=1&b=2`), decoded, or `""`.',
  r'''echo form_param("name=Somchai+K&qty=2", "name"), "\n";''',
  php="Pin's version of `$_POST[$key]` for form posts.")
f("form_has", H, "form_has(string $body, string $key): bool", "Whether a form body has `$key`.",
  r'''echo form_has("a=1&b=", "b") ? "y" : "n", form_has("a=1", "c") ? "y" : "n", "\n";''')

# ----------------------------------------------------------------------------------------- database
D = "database"
SETUP = ('$db = db_open(":memory:");\n'
         'db_exec($db, "CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT UNIQUE, qty INTEGER, price REAL)", []);\n')
f("db_open", D, "db_open(string $path): db", "Open (or create) an SQLite database file, or a PostgreSQL database by URL.",
  r'''$db = db_open(":memory:");          // a file name like "shop.db", or ":memory:" for a temporary one
echo db_exec($db, "CREATE TABLE t (x INTEGER)", []), "\n";''',
  ["When `$db` goes out of scope (end of the function) the connection goes back to a pool the runtime keeps "
   "per server thread, so the next `db_open()` of the same file is almost free (~3 µs instead of ~80–200 µs). "
   "A connection comes back only clean: an open transaction is rolled back; after a handler panics it is closed.",
   "Open one per request in a server — that is the intended use. WAL mode lets requests read and write in "
   "parallel; writers wait up to 5 seconds for each other.",
   "`:memory:` and `\"\"` are never pooled: each open is a new, empty database.",
   "A file that cannot be opened panics. Foreign keys are enforced.",
   "`db` values move like lists; pass `$db` to functions (they borrow it). A task (`go`) cannot use the "
   "caller's `$db`: open one inside the task.",
   "SQL that would change the connection for its next user (`PRAGMA foreign_keys = ...`, `ATTACH`, "
   "`CREATE TEMP ...`; for PostgreSQL `SET` without `LOCAL`, `RESET`, `LISTEN`, `PREPARE`, `DISCARD`, "
   "`set_config(..., false)`, `pg_advisory_lock()`) does not compile.",
   "PostgreSQL: `db_open(env(\"DATABASE_URL\"))` with `postgres://user:password@host:5432/name` (or "
   "`postgresql://`). The same `db_*` functions and `?` placeholders work; the URL as a literal in the code "
   "does not compile, so the password stays out of git. It needs PostgreSQL's client library at run time "
   "(Ubuntu/Debian `libpq5`, macOS `brew install libpq`); TLS options go in the URL (`?sslmode=require`).",
   "PostgreSQL waits never block the thread: while one request waits for the database, the others run. A "
   "server that is down panics after up to 10 s; inside a handler that answers 503 (try again later), not 500."],
  php="Pin's version of `new PDO('sqlite:shop.db')` / `new PDO('pgsql:...')`.")
f("db_pool", D, "db_pool(string $path, int $per_thread, int $idle_ms): void",
  "Set the connection pool for one database file or PostgreSQL URL (optional).",
  r'''db_pool("shop.db", 8, 30000);    // up to 8 connections per server thread; close after 30 s unused
echo "pool set\n";''',
  ["Without it each file gets 4 connections per thread, closed after 60 s unused.",
   "Only at the top level of the program, before `serve()` (compile error inside a function).",
   "When a thread's connections are all in use, `db_open()` waits (other requests keep running) for up to "
   "5 seconds, then panics — a 503 inside a handler (clients may retry). A handler holds a connection while it waits "
   "(`sleep_ms`, `await`, `http_get`), so raise the limit for handlers like that.",
   "PostgreSQL: threads × `$per_thread` must stay under the server's `max_connections` (100 by default); "
   "the program prints a warning at the first connection when it does not."],
  php="Like `PDO::ATTR_PERSISTENT` / `pg_pconnect`, but the connection is always returned clean.")
f("db_exec", D, "db_exec(db $db, string $sql, list $params): int",
  "Run INSERT, UPDATE, DELETE or CREATE; returns the rows changed.",
  SETUP + r'''echo db_exec($db, "INSERT INTO items (name, qty) VALUES (?, ?)", ["tea", "2"]), " ";
echo db_exec($db, "INSERT INTO items (name, qty) VALUES (?, ?)", ["tea", "5"]), " ", db_error($db), "\n";''',
  ["The SQL must be a string literal in your code; every value goes in a `?` placeholder and in the list "
   "(`list<string>`, `list<int>` or `list<float>`). SQL built from other values does not compile, so a client "
   "cannot inject SQL. Literal pieces may also come from a variable built only from literals, an item of a list "
   "or map built only from literals (`$cols[$i]` with `$cols = [\"id\", \"name\"]`: a whitelist of columns), or a "
   "function that returns only literals (its string parameters count when the call passes literals): SQL that "
   "several queries share can be written once.",
   "A value may be null — `[$name, null]`, a `?string` / `?int` / `?float` variable, or a `list<?string>` — and is "
   "then SQL NULL (on SQLite and PostgreSQL alike).",
   "Returns -1 when a constraint (UNIQUE, NOT NULL, CHECK, FOREIGN KEY) refuses the change — `db_error($db)` "
   "says which. Any other error (bad SQL, wrong number of values) is a bug and panics.",
   'One statement per call. Numbers can be passed as strings: SQLite stores `"2"` in an INTEGER column as 2, '
   "and PostgreSQL reads each value as the type its column or `?::type` asks for."])
f("db_query", D, "db_query(db $db, string $sql, list $params): rows", "Run a SELECT and get the rows one at a time.",
  SETUP + r'''db_exec($db, "INSERT INTO items (name, qty, price) VALUES (?, ?, ?)", ["tea", "2", "40"]);
db_exec($db, "INSERT INTO items (name, qty, price) VALUES (?, ?, ?)", ["cake", "1", "89.5"]);
$rows = db_query($db, "SELECT name, qty, price FROM items WHERE qty >= ? ORDER BY name", ["1"]);
while (db_next($rows)) {
    echo db_string($rows, "name"), " x", db_int($rows, "qty"), " at ", db_float($rows, "price"), "\n";
}''',
  ["Same SQL rules as `db_exec`. Read columns by name with `db_int`, `db_float`, `db_string`, `db_is_null` "
   "after `db_next` returns true.",
   "`rows` close by themselves when they go out of scope; they may outlive the `$db` they came from."],
  php="Like `$pdo->prepare($sql)->execute($params)` followed by a `fetch()` loop.")
f("db_next", D, "db_next(rows $rows): bool", "Move to the next row; false when there are no more.",
  SETUP + r'''$rows = db_query($db, "SELECT name FROM items", []);
echo db_next($rows) ? "a row" : "no rows", "\n";''')
f("db_int", D, "db_int(rows $rows, string $column): int", "An integer column of the current row (NULL gives 0).",
  SETUP + r'''db_exec($db, "INSERT INTO items (name, qty) VALUES (?, ?)", ["tea", "3"]);
$rows = db_query($db, "SELECT qty, qty * 10 AS big FROM items", []);
while (db_next($rows)) { echo db_int($rows, "qty"), " ", db_int($rows, "big"), "\n"; }''',
  ["A column name the query does not have, or reading before `db_next`, panics. Use `AS name` for computed "
   "columns.",
   "PostgreSQL: strict — a value that is not a whole integer (`\"12abc\"`, `1.5`) panics; a `bool` column gives 1 or 0."])
f("db_float", D, "db_float(rows $rows, string $column): float", "A numeric column of the current row (NULL gives 0.0).",
  SETUP + r'''db_exec($db, "INSERT INTO items (name, price) VALUES (?, ?)", ["cake", "89.5"]);
$rows = db_query($db, "SELECT price FROM items", []);
while (db_next($rows)) { echo db_float($rows, "price"), "\n"; }''')
f("db_string", D, "db_string(rows $rows, string $column): string",
  'A column of the current row as text (NULL gives `""`).',
  SETUP + r'''db_exec($db, "INSERT INTO items (name, qty) VALUES (?, ?)", ["ชาเย็น", "1"]);
$rows = db_query($db, "SELECT name, qty FROM items", []);
while (db_next($rows)) { echo db_string($rows, "name"), " ", db_string($rows, "qty"), "\n"; }''',
  ["PostgreSQL gives its own text for each type: a `bool` is `\"t\"` or `\"f\"`, a `numeric(10,2)` keeps its zeros "
   "(`\"1.50\"`)."])
f("db_is_null", D, "db_is_null(rows $rows, string $column): bool", "Whether a column of the current row is NULL.",
  SETUP + r'''db_exec($db, "INSERT INTO items (name) VALUES (?)", ["tea"]);
$rows = db_query($db, "SELECT name, qty FROM items", []);
while (db_next($rows)) {
    echo db_is_null($rows, "qty") ? "qty is NULL" : "qty set", "\n";
    $qty = db_is_null($rows, "qty") ? null : db_int($rows, "qty");      // ?int
    echo json_encode($qty), "\n";
}''',
  ['`db_int` / `db_float` / `db_string` read NULL as 0 / `""`, so check this before trusting them on a '
   'nullable column; `db_is_null(...) ? null : db_int(...)` gives a `?int`.'])
f("db_json", D, "db_json(db $db, string $sql, list $params): string",
  "Run a SELECT and get all rows as a JSON array of objects.",
  SETUP + r'''db_exec($db, "INSERT INTO items (name, qty, price) VALUES (?, ?, ?)", ["tea", "2", "40"]);
db_exec($db, "INSERT INTO items (name) VALUES (?)", ["cake \"special\""]);
echo db_json($db, "SELECT id, name, qty, price FROM items ORDER BY id", []), "\n";''',
  ["Column names become keys; INTEGER, REAL, TEXT and NULL become JSON numbers, strings and `null`.",
   "PostgreSQL: integer, float and numeric columns become numbers (`NaN` and `Infinity` strings), `bool` "
   "`true`/`false`, `json`/`jsonb` are included as they are, everything else (dates, uuid, text) a string.",
   "The easiest way to answer an API request with query results — no loop, no string building."])
f("db_all", D, "db_all(db $db, string $sql, list $params): list<T>",
  "Run a SELECT and get every row as an object of the class where the list goes.",
  r'''class Item {
    public function __construct(public int $id, public string $name, public ?int $qty = null) {}
}
''' + SETUP + r'''db_exec($db, "INSERT INTO items (name, qty) VALUES ('tea', 2), ('cake', NULL)", []);
list<Item> $items = db_all($db, "SELECT id, name, qty FROM items ORDER BY id", []);
foreach ($items as $i) { echo $i->name, " ", $i->qty ?? 0, "\n"; }''',
  ["The class comes from where the value goes: `list<Item> $xs = db_all(...)` or `return db_all(...)` from a "
   "function declared `: list<Item>`. Column names are the constructor's parameters (or the public properties); "
   "`?T` and parameters with a default may be missing, NULL gives null.",
   "A property that is not a constructor parameter keeps its default: `public list<int> $followed_by = [];` "
   "next to the constructor, filled afterwards (a second query, then `foreach ($docs as &$d) { ... }`). One "
   "class can carry both the row and what belongs to it; no separate flat row class is needed.",
   "A row that does not fit (a missing or extra column, a wrong type, the constructor refuses it) is a bug in the "
   "program and **panics** (500 in a handler). Tack checks the columns against the class when you build.",
   "SQLite has no booleans: read 0 / 1 into an `int`. Same SQL rules as `db_query()` (literal SQL, `?` values)."],
  php="Like PDO's `fetchAll(PDO::FETCH_CLASS, Item::class)`, but typed and checked.")
f("db_one", D, "db_one(db $db, string $sql, list $params): ?T",
  "Run a SELECT and get the first row as an object of the class where it goes, or null when there is none.",
  r'''class Item {
    public function __construct(public int $id, public string $name) {}
}
''' + SETUP + r'''db_exec($db, "INSERT INTO items (name) VALUES ('tea')", []);
?Item $t = db_one($db, "SELECT id, name FROM items WHERE name = ?", ["tea"]);
?Item $x = db_one($db, "SELECT id, name FROM items WHERE name = ?", ["nope"]);
echo $t?->name ?? "none", " ", $x?->name ?? "none", "\n";''',
  ["Write it as `?Item $i = db_one(...)`, then check: `if ($i === null) { throw error(404, \"...\"); }`.",
   "Only the first row is read; add `LIMIT 1` when more could match. The same rules as `db_all()`."],
  php="Like PDO's `fetchObject()`, but typed: null instead of `false`.")
f("db_last_id", D, "db_last_id(db $db): int", "The id of the last row inserted on this connection.",
  SETUP + r'''db_exec($db, "INSERT INTO items (name) VALUES (?)", ["tea"]);
db_exec($db, "INSERT INTO items (name) VALUES (?)", ["cake"]);
echo db_last_id($db), "\n";''',
  ["PostgreSQL has no last insert id: write `INSERT ... RETURNING id` and read it with `db_query` (it panics "
   "on a PostgreSQL connection, saying so). `RETURNING` works in SQLite too.",
   "To insert unless it exists: `INSERT ... ON CONFLICT (name) DO NOTHING RETURNING id` — no row back means it "
   "was there already."])
f("db_error", D, "db_error(db $db): string", 'Why the last `db_exec` returned -1, or `""`.',
  SETUP + r'''db_exec($db, "INSERT INTO items (name) VALUES (?)", ["tea"]);
if (db_exec($db, "INSERT INTO items (name) VALUES (?)", ["tea"]) < 0) { echo "refused: ", db_error($db), "\n"; }''')

E = "errors"
f("error", E, "error(int $code, string $message): Error", "A new error, to throw from a function declared `throws`.",
  r'''function findUser(int $id): string throws {
    if ($id <= 0) { throw error(400, "bad id $id"); }
    return "user$id";
}
echo try findUser(7) catch ($e) { "?"; }, "\n";
echo try findUser(-1) catch ($e) { "failed with " . $e->code . ": " . $e->message; }, "\n";''',
  ["An `Error` has two public properties, `$e->code` and `$e->message`; `json_encode($e)` gives both.",
   "A function that can fail is declared `: T throws`; every call to it needs `try` (pass the error on) or "
   "`try ... catch ($e) { ... }` (handle it). An error escaping the top level prints `error: ... (code N)` and "
   "exits 1.",
   "An error leaving a `serve()` handler answers its code if it is 400–599 (else 500), with the standard status "
   "text as the body; the message goes to the log only."],
  php="Instead of `throw new InvalidArgumentException(...)`. Pin has one error type, and errors are values "
      "returned next to the result, not exceptions that unwind the stack.")

T = "tasks"
f("sleep_ms", T, "sleep_ms(int $ms): void", "Wait this many milliseconds. Other tasks (and other requests) keep running.",
  r'''function late(string $s, int $ms): string {
    sleep_ms($ms);
    return $s;
}
$a = go late("second", 40);
$b = go late("first", 10);
echo await $b, " ", await $a, "\n";''',
  ["Counts milliseconds, not seconds like PHP's `sleep()`: `sleep_ms(1000)` is one second.",
   "In a `serve()` handler it waits without holding the thread: the same thread answers other requests meanwhile."],
  php="Instead of `sleep()` / `usleep()`, which block the whole process.")
f("await_all", T, "await_all(list<Task<T>> $tasks): list<T>",
  "Wait for every task in the list and return their results, in the list's order.",
  r'''function square(int $n): int {
    sleep_ms(10);
    return $n * $n;
}
list<Task<int>> $ts = [];
foreach ([1, 2, 3, 4] as $n) { $ts[] = go square($n); }
echo json_encode(await_all($ts)), "\n";''',
  ["The tasks run at the same time: four 10 ms tasks take about 10 ms.",
   "The list is used up (moved). When the tasks' function is `throws`, write `try await_all($ts)`: the first "
   "error is the one you get, and the results of the others are freed."])

f("await_timeout", T, "await_timeout(Task<T> $t, int $ms): T throws",
  "Like `await $t`, but give up after `$ms` milliseconds: the task is cancelled and the call fails with 504.",
  r'''function slow(int $ms): int {
    sleep_ms($ms);
    return $ms;
}
$quick = go slow(5);
$late = go slow(1000);
echo try await_timeout($quick, 500) catch ($e) { -1; }, " ", try await_timeout($late, 20) catch ($e) { $e->code; }, "\n";''',
  ["Cancelling is cooperative: the task's next wait (`sleep_ms`, `hub_next`) ends at once, so it stops soon; a "
   "long computing loop runs to its end.",
   "What a cancelled task returned is freed. Always needs `try` (running out of time is an error)."])
HB = "hub"
f("hub_publish", HB, "hub_publish(string $topic, string $message): void",
  "Send a message to everyone subscribed to the topic — also requests on other threads.",
  r'''$inbox = hub_subscribe("orders");
hub_publish("orders", "{\"id\":7}");
echo try hub_next($inbox, 100) catch ($e) { "none"; }, "\n";''',
  ["Requests share no variables; the Hub is how one request tells another (a long-poll or a stream waiting for "
   "news). The text is copied: usually `json_encode` of an object.",
   "Each topic keeps its last 100 messages for `hub_resume`. Messages live in memory: a restart loses them, so "
   "store what must not be lost (SQLite) and use the Hub to wake readers."])
f("hub_subscribe", HB, "hub_subscribe(string $topic): sub",
  "Start receiving the topic's messages (those published from now on).",
  r'''$a = hub_subscribe("t");
$b = hub_subscribe("t");
hub_publish("t", "hi");
echo try hub_next($a, 10) catch ($e) { "?"; }, " ", try hub_next($b, 10) catch ($e) { "?"; }, "\n";''',
  ["The `sub` is an owned value: when it goes out of scope (or the request ends or panics) it unsubscribes.",
   "A reader more than 100 messages behind is dropped: its next `hub_next` fails with 507."])
f("hub_resume", HB, "hub_resume(string $topic, int $last_id): sub",
  "Subscribe and also receive the kept messages with an id above `$last_id` (a reader catching up).",
  r'''hub_publish("log", "one");
hub_publish("log", "two");
$r = hub_resume("log", 1);
echo try hub_next($r, 10) catch ($e) { "?"; }, "\n";''',
  ["For Server-Sent Events: `hub_resume($topic, intval(request_header(\"Last-Event-ID\")))` gives a reconnecting "
   "client what it missed."])
f("hub_next", HB, "hub_next(sub $s, int $ms): string throws",
  "The next message, waiting at most `$ms` milliseconds (other requests keep running meanwhile).",
  r'''$s = hub_subscribe("quiet");
echo try hub_next($s, 20) catch ($e) { "error " . $e->code; }, "\n";''',
  ["Fails with 504 when nothing arrives in time, 507 when this reader fell behind, 499 when the request was "
   "cancelled (its client left). The time limit is required: nothing waits forever."])
f("hub_last_id", HB, "hub_last_id(sub $s): int", "The id of the message `hub_next` last returned.",
  r'''$s = hub_subscribe("ids");
hub_publish("ids", "a");
hub_publish("ids", "b");
$x = try hub_next($s, 10) catch ($e) { ""; };
$y = try hub_next($s, 10) catch ($e) { ""; };
echo $y, " has id ", hub_last_id($s), "\n";''',
  ["Send it as the SSE event id (`sse_send_id`) so a client can resume from it."])
f("request_deadline", H, "request_deadline(int $ms): void", "Give the running request at most `$ms` milliseconds.",
  r'''function handle(string $method, string $path, string $body): string throws {
    request_deadline(300);                     // the whole request, tasks included
    $s = hub_subscribe("orders");
    return try hub_next($s, 5000);             // ends at 300 ms with error 504
}
echo "inside serve() only\n";''',
  ["When the time is up, every wait of the request ends — `await`, `sleep_ms`, `hub_next`, `http_get` / "
   "`http_post`, `run`, also inside its tasks — and fails with error 504; whatever the handler returns after "
   "that, the client gets `504 {\"error\":\"Gateway Timeout\"}`.",
   "Code that computes without waiting is not interrupted: the deadline takes effect at its next wait.",
   "Calling it again can only make the deadline earlier. Outside a `serve()` request it does nothing.",
   "1 to 3600000 ms (else panic)."],
  php="Like `set_time_limit()` for one request, but it also stops the request's tasks and network waits.")
f("sse_start", H, "sse_start(): void throws",
  "Turn the response into a Server-Sent Events stream (`text/event-stream`), sent as it is written.",
  r'''function handle(string $method, string $path, string $body): string throws {
    $inbox = hub_subscribe("news");
    try sse_start();
    while (true) {
        $m = try hub_next($inbox, 25000) catch ($e) {
            if ($e->code != 504) { return ""; }   // the client left
            try sse_comment("ping");             // keeps proxies from closing a quiet stream
            continue;
        };
        try sse_send($m);
    }
}
serve(8080, "handle");''',
  ["Headers set with `response_header()` before it are sent. The stream ends when the handler returns; the "
   "connection then closes.",
   "When the client leaves, the next `sse_*` call (or `hub_next`) fails with 499, so the handler ends and its "
   "subscription is closed."], run=False)
f("sse_send", H, "sse_send(string $data): void throws", "Send one event (`data:` lines; a newline in the text starts a new line).",
  r'''function handle(string $method, string $path, string $body): string throws {
    try sse_start();
    try sse_send(json_encode(["n" => 1]));
    return "";
}
serve(8080, "handle");''',
  ["Fails with 499 when the client is gone, 503 when it reads too slowly (over 1 MB waiting)."], run=False)
f("sse_send_id", H, "sse_send_id(int $id, string $data): void throws",
  "Send one event with an id; a reconnecting browser sends it back as the `Last-Event-ID` header.",
  r'''function handle(string $method, string $path, string $body): string throws {
    try sse_start();
    $inbox = hub_resume("news", intval(request_header("Last-Event-ID")));
    $msg = try hub_next($inbox, 25000);
    try sse_send_id(hub_last_id($inbox), $msg);
    return "";
}
serve(8080, "handle");''', run=False)
f("sse_comment", H, "sse_comment(string $text): void throws",
  "Send a comment line (`: text`): clients ignore it; it keeps an idle stream from being closed.",
  r'''function handle(string $method, string $path, string $body): string throws {
    try sse_start();
    try sse_comment("ping");
    return "";
}
serve(8080, "handle");''', run=False)

f("ws_start", H, "ws_start(): void throws",
  "Answer a WebSocket upgrade (101); from here on the request is a WebSocket until the handler returns.",
  r'''function handle(string $method, string $path, string $body): string throws {
    try ws_start();
    while (true) {
        $m = try ws_receive(60000) catch ($e) { return ""; };   // 499: the client left; 504: nothing in 60 s
        try ws_send("you said: " . $m);
    }
    return "";
}
serve(8080, "handle");''',
  ["Fails with 400 when the request is not an upgrade (`Upgrade: websocket`, `Connection: Upgrade`, version 13, "
   "a key). Response headers added before it go out with the 101.",
   "A request deadline (`request_deadline()`) no longer applies once the socket is open. When the handler "
   "returns, the server sends a normal close (1000) and closes the connection.",
   "Pin does not check `Origin`: a browser sends cookies with a WebSocket from any site, so a handler that "
   "trusts a session cookie must compare `request_header(\"Origin\")` with its own site (Tack's `Route::ws` does)."],
  run=False, php="PHP needs an extension or a separate server (Ratchet, Swoole, Laravel Reverb) for this.")
f("ws_receive", H, "ws_receive(int $ms): string throws",
  "The next text message from the client, waiting at most `$ms` (other tasks keep running).",
  r'''function handle(string $method, string $path, string $body): string throws {
    try ws_start();
    $m = try ws_receive(5000) catch ($e) { "nothing (" . $e->code . ")"; };
    try ws_send($m);
    return "";
}
serve(8080, "handle");''',
  ["Fails with 504 when no message came in time (the socket stays usable), 499 when the client closed or left "
   "(every wait of the request ends then, so other tasks stop too).",
   "Text messages only, at most 1 MB: Pin strings are UTF-8 (strings.md ST1). A binary message closes the "
   "socket with 1003 (fails 415), text that is not UTF-8 with 1007 (400), a larger message with 1009 (413), a "
   "broken frame with 1002 (400). Fragments are joined; pings are answered.",
   "Only the handler's own task may call it (it panics in a `go` task); any task of the request may `ws_send()`."],
  run=False)
f("ws_send", H, "ws_send(string $text): void throws", "Send a text message to the client.",
  r'''function forward(string $room): int {
    $sub = hub_subscribe($room);
    while (true) {
        $m = try hub_next($sub, 30000) catch ($e) {
            if ($e->code == 504) { continue; }
            return 0;                                  // the client left
        };
        try { ws_send($m); } catch ($e) { return 0; }
    }
    return 0;
}
function handle(string $method, string $path, string $body): string throws {
    try ws_start();
    $t = go forward("chat");                            // Hub messages to this client
    while (true) {
        $m = try ws_receive(60000) catch ($e) { break; };
        hub_publish("chat", $m);                       // this client's messages to everyone
    }
    $n = await $t;
    return "";
}
serve(8080, "handle");''',
  ["Fails with 499 when the client is gone, 503 when it reads so slowly that 1 MB waits to be sent."],
  run=False)

CL = "client"
f("http_get", CL, "http_get(string $url, map<string,string> $headers, int $ms): string throws",
  "GET an http:// URL and return the body (waits without holding the thread).",
  r'''$health = try http_get("http://127.0.0.1:8080/health", ["Authorization" => "Bearer abc"], 2000) catch ($e) {
    "down: " . $e->code;
};
echo $health, "\n";''',
  ["A status of 400 or more fails with that status as the code (the start of the body is in the message); "
   "502 when the connection fails, 504 when there is no answer within `$ms`.",
   "Only `http://`, by design: for an https API, call a local egress proxy (Caddy) on 127.0.0.1 that opens the "
   "https connection — see design/tls.md. An https:// URL fails with 400.",
   "Header values with CR/LF panic. The name lookup itself still blocks the thread briefly.",
   "A host that ends in a number must be a plain IPv4 address `a.b.c.d` without leading zeros, and the port "
   "must be digits 1-65535: `0x7f.1`, `2130706433`, `127.1` or `0177.0.0.1` fail with 400, because the system "
   "resolver reads them as addresses a check on the text would not expect."], run=False,
  php="Instead of `file_get_contents($url)` or curl.")
f("http_post", CL, "http_post(string $url, map<string,string> $headers, string $body, int $ms): string throws",
  "POST a body (sent as application/json) and return the response body.",
  r'''$r = try http_post("http://127.0.0.1:8080/orders", [], json_encode(["item" => "tea"]), 2000);
echo $r, "\n";''', ["Errors as for `http_get`."], run=False)
f("http_stream", CL, "http_stream(string $url, map<string,string> $headers, int $last_id, int $ms): stream throws",
  "Open a Server-Sent Events stream (for example a board an agent listens to) and keep it open.",
  r'''$s = try http_stream("http://127.0.0.1:8080/events", ["X-Api-Key" => "k1"], 0, 5000);
while (true) {
    $event = try stream_next($s, 60000);
    echo "got ", $event, " (id ", stream_last_id($s), ")\n";
}''',
  ["With `$last_id` above 0 it sends `Last-Event-ID`, so the server can send what was missed.",
   "The `stream` closes when it goes out of scope. `$ms` limits connecting and the response head."], run=False)
f("stream_next", CL, "stream_next(stream $s, int $ms): string throws",
  "The data of the next event of the stream (several `data:` lines joined with newlines; comments skipped).",
  r'''$s = try http_stream("http://127.0.0.1:8080/events", [], 0, 5000);
$e1 = try stream_next($s, 30000) catch ($e) { "none (" . $e->code . ")"; };
echo $e1, "\n";''',
  ["504 when no event comes within `$ms` (the stream stays usable); 502 when the server ended the stream: "
   "reconnect with `http_stream($url, $headers, stream_last_id($s), $ms)`."], run=False)
f("stream_last_id", CL, "stream_last_id(stream $s): int", "The id of the last event read (0 before any had one).",
  r'''$s = try http_stream("http://127.0.0.1:8080/events", [], 0, 5000);
$e1 = try stream_next($s, 30000);
echo stream_last_id($s), "\n";''', run=False)
f("read_line", CL, "read_line(): string throws",
  "One line of standard input, without its line ending. Fails with code 1 at the end of the input.",
  r'''while (true) {
    $line = try read_line() catch ($e) { break; };    // the input ended
    echo strtoupper($line), "\n";
}''',
  ["What was echoed so far is flushed before it waits, so a program answering line by line (MCP over stdio) "
   "is never stuck with its answer in a buffer.",
   "Waiting does not hold the thread: other tasks keep running."], run=False,
  php="Instead of `fgets(STDIN)`.")
f("flush", CL, "flush(): void", "Send what was echoed so far to standard output now.",
  r'''echo "working...";
flush();
echo " done\n";''',
  ["Output is buffered when it does not go to a terminal (a log file, a pipe), so a long-running program — a queue "
   "worker, a scheduler — should flush after each line it logs, or the lines appear late and are lost if it is killed.",
   "`serve()` and `read_line()` flush by themselves."],
  php="Like `flush()` (Pin has no output buffering functions such as `ob_start()`).")
f("run", CL, "run(string $program, list<string> $args, int $ms): string throws",
  "Run a program and return what it printed. There is no shell: each argument reaches the program as it is.",
  r'''echo try run("echo", ["hello", "world; rm -rf /"], 2000);
echo try run("sh", ["-c", "exit 3"], 2000) catch ($e) { "exit code " . $e->code; }, "\n";''',
  ["Arguments are never interpreted by a shell, so text from a request cannot inject commands. Write "
   "`run(\"sh\", [\"-c\", ...])` only with text you wrote yourself.",
   "A non-zero exit fails with the exit code as the error code and the start of stderr as the message; 127 when "
   "the program cannot be started; 504 when it runs longer than `$ms` (it is killed).",
   "The program reads nothing on stdin; output above 64 MB is cut."],
  php="Instead of `exec()` / `shell_exec()` / `proc_open()`, which go through a shell.")

f("smtp_send", CL, "smtp_send(string $server, string $from, list<string> $to, string $message, int $ms): void throws",
  "Hand one e-mail to an SMTP server (a relay next to the program): the envelope addresses and the whole message.",
  r"""$msg = "From: app@example.com\r\nTo: ann@example.com\r\nSubject: Hello\r\n\r\nHi Ann\r\n";
try smtp_send("127.0.0.1:1025", "app@example.com", ["ann@example.com"], $msg, 10000);""",
  ["Plain SMTP without STARTTLS or AUTH, like the http client: send to a relay on the same machine or network "
   "(Postfix as a smarthost, a provider's agent, Mailpit while developing) and let it do TLS and log in to the "
   "provider (design/smtp.md).",
   "`$message` is the whole message, headers first; line endings become CRLF and a line starting with `.` is "
   "escaped. Addresses must be plain (`name@host`, no spaces, `<>` or quotes) or the call fails with 400 before "
   "anything is sent.",
   "Fails with 502 when the server refuses (its reply is in the message), 502 when it cannot connect, 504 when "
   "it does not answer within `$ms`. At most 100 recipients and 32 MB. Waiting does not hold the thread."],
  run=False, php="Instead of `mail()` (which hands the message to a local sendmail).")

# ----------------------------------------------------------------------------------------- files
FI = "files"
FAILS = ("Fails with an HTTP-like code: 400 bad path (empty, a zero byte, over 4 KB), 403 not allowed, 404 not there, "
         "409 a directory where a file was wanted or the other way round, 507 disk full.")
f("file_get_contents", FI, "file_get_contents(string $path): string throws", "The whole text of a file.",
  r"""try file_put_contents("hello.txt", "สวัสดี\n");
echo try file_get_contents("hello.txt");
echo try file_get_contents("missing.txt") catch ($e) { "error " . $e->code . "\n"; };""",
  [FAILS, "A file that is not UTF-8 text (an image, a Latin-1 file) fails with 415: every Pin string is valid UTF-8, "
   "and changing the bytes silently would damage the file when it is written back. A file over 64 MB fails with 413.",
   "Relative paths start where the program was started. A path built from a request needs checking first "
   "(no `..`, not absolute): Pin does not limit which files a program may read.",
   "The call holds its thread while the disk answers (local disks are quick; there is no event loop for files)."],
  php="Local paths only (use `http_get()` for URLs); fails instead of returning `false`; text files only.")
f("file_put_contents", FI, "file_put_contents(string $path, string $data, int $flags = 0): int throws",
  "Write a whole file (or add to its end with `FILE_APPEND`); returns the number of bytes written.",
  r"""echo try file_put_contents("log.txt", "one\n"), "\n";
try file_put_contents("log.txt", "two\n", FILE_APPEND);
echo try file_get_contents("log.txt");""",
  [FAILS, "Without `FILE_APPEND` the text is written to a temporary file next to it, which then replaces the old "
   "file in one step: another request reading the file sees the old text or the new text, never half of it "
   "(the new file gets default permissions, not the old file's).",
   "The directory must exist (`mkdir()` makes it). `FILE_APPEND` is the only flag (others fail with 400)."],
  php="No `LOCK_EX` or stream contexts; fails instead of returning `false`.")
f("FILE_APPEND", FI, "FILE_APPEND: int", "For `file_put_contents()`: add to the end of the file instead of replacing it.",
  r'''echo FILE_APPEND, "\n";''', kind="constant")
f("file_exists", FI, "file_exists(string $path): bool", "Whether a file or directory is there.",
  r"""echo file_exists("nothing-here.txt") ? "yes" : "no", "\n";""",
  ["Symbolic links are followed (a link to nothing is `false`). A path that cannot be one (empty, a zero byte) is `false`."])
f("is_file", FI, "is_file(string $path): bool", "Whether `$path` is a file (not a directory).",
  r"""try file_put_contents("a.txt", "x");
echo is_file("a.txt") ? "file" : "not a file", "\n";""")
f("is_dir", FI, "is_dir(string $path): bool", "Whether `$path` is a directory.",
  r"""try mkdir("uploads");
echo is_dir("uploads") ? "dir" : "no", "\n";""")
f("filesize", FI, "filesize(string $path): int throws", "The size of a file in bytes.",
  r"""try file_put_contents("a.txt", "ไทย");
echo try filesize("a.txt"), "\n";""", [FAILS], php="Fails instead of returning `false`.")
f("unlink", FI, "unlink(string $path): void throws", "Delete a file.",
  r"""try file_put_contents("tmp.txt", "x");
try unlink("tmp.txt");
echo file_exists("tmp.txt") ? "still there" : "gone", "\n";""",
  [FAILS, "A directory fails with 409 (there is no `rmdir()` yet)."], php="Fails instead of returning `false`.")
f("mkdir", FI, "mkdir(string $path): void throws", "Make a directory and any missing parents; one already there is fine.",
  r"""try mkdir("storage/app/avatars");
echo is_dir("storage/app/avatars") ? "made" : "no", "\n";""",
  [FAILS, "A file where a directory should be fails with 409."],
  php="Always recursive (like `mkdir($p, 0777, true)`), and not an error when the directory exists.")
f("scandir", FI, "scandir(string $dir): list<string> throws", "The names in a directory, sorted, without `.` and `..`.",
  r"""try mkdir("d");
try file_put_contents("d/b.txt", "");
try file_put_contents("d/a.txt", "");
echo json_encode(try scandir("d")), "\n";""",
  [FAILS, "Names are sorted by bytes. A name that is not UTF-8 is shown with U+FFFD in place of the bad bytes."],
  php="Leaves out `.` and `..`; no sorting flag.")

# ----------------------------------------------------------------------------------------- security
SEC = "security"
f("env", SEC, "env(string $name): string", "An environment variable, or `\"\"` when it is not set.",
  r'''echo env("PIN_SURELY_NOT_SET") == "" ? "not set\n" : "set\n";''',
  ["Read secrets from here (database URLs, API keys, signing keys), never from string literals: literals end "
   "up in git and in the binary.",
   "Read once per request is fine (it is cheap); a name containing a zero byte gives `\"\"`."],
  php="`getenv('NAME')`, but `\"\"` instead of `false` when unset.")
f("filter_var", SEC, 'filter_var(string $value, int $filter): ?T', 'Check a value from a client: the value when it is valid, null when not.',
  r'''echo filter_var("ann@example.com", FILTER_VALIDATE_EMAIL) ?? "bad", " ", filter_var("ann@", FILTER_VALIDATE_EMAIL) ?? "bad", "\n";
$age = filter_var(" 42 ", FILTER_VALIDATE_INT);
echo $age === null ? "not a number" : strval($age + 1), "\n";''',
  ['`FILTER_VALIDATE_EMAIL`, `_URL`, `_IP` give `?string`; `_INT` `?int` (no leading zeros, within 64 bits, spaces around allowed); `_FLOAT` `?float`; `_BOOL` `?bool` (`yes on true 1` / `no off false 0 ""`).', 'The filter must be one of these constants written in the call (the result type depends on it).', "Email: ASCII addresses with a dotted domain, as PHP's default (no Unicode addresses)."], php='PHP returns `false` where Pin gives null; no options or flags argument.')
f("FILTER_VALIDATE_EMAIL", SEC, 'FILTER_VALIDATE_EMAIL: int', 'For `filter_var()`: an email address (?string).',
  r'''echo FILTER_VALIDATE_EMAIL > 0 ? "a filter" : "", "\n";''', kind="constant")
f("FILTER_VALIDATE_URL", SEC, 'FILTER_VALIDATE_URL: int', 'For `filter_var()`: a URL with a scheme and host (?string).',
  r'''echo FILTER_VALIDATE_URL > 0 ? "a filter" : "", "\n";''', kind="constant")
f("FILTER_VALIDATE_IP", SEC, 'FILTER_VALIDATE_IP: int', 'For `filter_var()`: an IPv4 or IPv6 address (?string).',
  r'''echo FILTER_VALIDATE_IP > 0 ? "a filter" : "", "\n";''', kind="constant")
f("FILTER_VALIDATE_INT", SEC, 'FILTER_VALIDATE_INT: int', 'For `filter_var()`: an int (?int).',
  r'''echo FILTER_VALIDATE_INT > 0 ? "a filter" : "", "\n";''', kind="constant")
f("FILTER_VALIDATE_FLOAT", SEC, 'FILTER_VALIDATE_FLOAT: int', 'For `filter_var()`: a number (?float).',
  r'''echo FILTER_VALIDATE_FLOAT > 0 ? "a filter" : "", "\n";''', kind="constant")
f("FILTER_VALIDATE_BOOL", SEC, 'FILTER_VALIDATE_BOOL: int', 'For `filter_var()`: yes/no, on/off, true/false, 1/0 (?bool).',
  r'''echo FILTER_VALIDATE_BOOL > 0 ? "a filter" : "", "\n";''', kind="constant")
f("FILTER_VALIDATE_BOOLEAN", SEC, 'FILTER_VALIDATE_BOOLEAN: int', 'For `filter_var()`: the same as FILTER_VALIDATE_BOOL.',
  r'''echo FILTER_VALIDATE_BOOLEAN > 0 ? "a filter" : "", "\n";''', kind="constant")
f("hash", SEC, 'hash(string $algo, string $data): string', "SHA-256 of a string, as 64 lowercase hex characters.",
  r'''echo hash("sha256", "abc"), "\n";''',
  ['`$algo` must be the literal `"sha256"`: MD5 and SHA-1 are broken, so they do not compile.',
   "For passwords use `password_hash()`, not a plain hash: it is salted and slow on purpose."],
  php="`hash('sha256', $data)`; no `md5()` / `sha1()`.")
f("hash_hmac", SEC, 'hash_hmac(string $algo, string $data, string $key): string',
  "HMAC-SHA256 of `$data` with `$key`, as hex: a signature only someone with the key can make.",
  r'''$sig = hash_hmac("sha256", "user=7", "server-secret");
echo strlen($sig), " ", hash_equals($sig, hash_hmac("sha256", "user=7", "server-secret")) ? "valid" : "forged", "\n";''',
  ['`$algo` must be the literal `"sha256"`.',
   "Compare a signature that came from a client with `hash_equals()`, never `==`."],
  php="Same argument order as PHP: algorithm, data, key.")
f("hash_hmac_hex", SEC, 'hash_hmac_hex(string $algo, string $data, string $hex_key): string',
  "HMAC-SHA256 with a key given as hex (another HMAC's output): chained keys, as AWS Signature V4 derives them.",
  r'''$k = hash_hmac("sha256", "20130524", "AWS4" . "secret");     // hex
$k2 = hash_hmac_hex("sha256", "us-east-1", $k);                   // keyed by those 32 bytes, not by the hex text
echo strlen($k2), " ", $k2 == hash_hmac("sha256", "us-east-1", $k) ? "same" : "different", "\n";''',
  ['`$algo` must be the literal `"sha256"`. A key that is not hex (an even number of `0-9 a-f`) panics.',
   "Pin strings are UTF-8, so PHP's raw output (`hash_hmac(..., true)`) cannot exist; this takes the hex form "
   "of such a key instead."],
  php="`hash_hmac('sha256', $data, hex2bin($hex_key))`.")
f("hash_equals", SEC, "hash_equals(string $known, string $user): bool",
  "Compare two strings in a time that does not depend on where they differ.",
  r'''echo hash_equals("abc", "abc") ? "same" : "differ", " ", hash_equals("abc", "abd") ? "same" : "differ", "\n";''',
  ["Use it for tokens, API keys and signatures: `==` stops at the first different byte, which lets a client "
   "guess a secret one byte at a time by measuring."])
f("random_token", SEC, "random_token(int $bytes): string",
  "`$bytes` random bytes from the operating system, as hex (twice as many characters).",
  r'''$t = random_token(16);
echo strlen($t), "\n";                    // 32 hex characters: a 128-bit session token''',
  ["Secure for session tokens, API keys, password-reset links. 16 bytes is enough for a token.",
   "`$bytes` must be 1 to 1024 (else panic)."],
  php="`bin2hex(random_bytes($bytes))`.", run=True)
f("random_int", SEC, "random_int(int $min, int $max): int",
  "A random integer from `$min` to `$max` (both included), from the operating system's secure source.",
  r'''$d = random_int(1, 6);
echo $d >= 1 && $d <= 6 ? "a dice roll\n" : "impossible\n";''',
  ["Every value is equally likely (no modulo bias). `$min > $max` panics."],
  php="Same as PHP's `random_int`. There is no `rand()` / `mt_rand()`: use this.")
f("password_hash", SEC, "password_hash(string $password): string",
  "A salted, slow hash of a password, to store instead of the password.",
  r'''$h = password_hash("correct horse");
echo substr($h, 0, 22), "...\n";''',
  ["PBKDF2-HMAC-SHA256 with 600,000 rounds (OWASP's figure for this algorithm) and a random 16-byte salt, "
   "stored as `$pbkdf2-sha256$600000$<salt>$<hash>`; two calls give different strings.",
   "Slow on purpose: about 0.04 s on an Apple M2 (the CPU's SHA-256 instructions on arm64), about 0.5 s where "
   "the portable code runs (x86 for now). It keeps the server thread busy meanwhile: call it at sign-up, "
   "sign-in and password change only.",
   "Store the whole string (it fits in TEXT); check with `password_verify()`."],
  php="`password_hash($password, PASSWORD_DEFAULT)` without the second argument; PHP uses bcrypt, Pin PBKDF2, so "
      "hashes do not move between them.")
f("password_verify", SEC, "password_verify(string $password, string $hash): bool",
  "Whether `$password` matches a hash made by `password_hash()`.",
  r'''$h = password_hash("correct horse");
echo password_verify("correct horse", $h) ? "yes" : "no", " ", password_verify("wrong", $h) ? "yes" : "no", "\n";''',
  ["A string that is not such a hash gives `false` (never a panic): it usually comes from a database.",
   "As slow as `password_hash()`; the comparison takes constant time."])

CATEGORIES = [{"id": S, "title": "Strings"}, {"id": L, "title": "Lists and maps"}, {"id": N, "title": "Numbers"},
              {"id": V, "title": "Conversions"}, {"id": J, "title": "JSON"}, {"id": H, "title": "HTTP"},
              {"id": "database", "title": "Database (SQLite)"}, {"id": E, "title": "Errors"}, {"id": T, "title": "Tasks (go / await)"},
              {"id": HB, "title": "Hub (messages between requests)"}, {"id": CL, "title": "Other servers and programs"}, {"id": FI, "title": "Files"},
              {"id": SEC, "title": "Security (hashes, passwords, random)"}]
