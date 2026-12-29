# -*- coding: utf-8 -*-
"""Dromonex read_doc for Claude Code (2026-12-15): the plugin's only program. Standard library only, Python 3.8+.

    python -I dmx.py mcp     the MCP stdio server: read_doc, and read_check for the plugin's own hooks (mcp_tool
                             hooks, hooks/hooks.json). .mcp.json starts it through scripts/dmx, which Claude Code runs
                             as scripts/dmx.cmd on Windows: each finds Python 3.8+ (DMX_PYTHON, then py -3 or python3,
                             then python) and sets DMX_VIA, which the start line of the log names.
    python -I dmx.py hook    the Read check as a command hook (PreToolUse on Read; for a hand-made setup; it shows no
                             saving, which needs the server's memory)

read_doc reads one text file of the project and sends its text (with the question and the file's name, never its
folder) to the Dromonex gateway, POST /dmx/read_doc, with the member's Dromonex key in x-dmx-key. When the gateway
converts it, read_doc returns the gateway's content, which costs fewer tokens than the text. In every other case (not converted, no key, any gateway
or network failure) it returns the file's own text, so a read never fails because of the gateway; a busy or
restarting gateway is first tried again, at most twice and within TOTAL_WAIT seconds in all. Login and chat
stay between Claude Code and Anthropic: this program never sees an Anthropic credential.

Only text documents inside the project folder are uploaded (UPLOAD_EXT); files that look like they hold secrets are
refused, so that the tool cannot read what the user's Read permissions may keep from Claude. The hook denies a
whole-file Read only of a file that read_doc would upload, and only when a key is set.

After a converted read_doc, the plugin's PostToolUse hook shows the user one line, "Dromonex: about N tokens saved on
this file (estimate)". The number comes with the gateway's answer; it is kept in this server's memory until the hook
asks for it (NOTE_TTL seconds at most) and shown once. It is a hook's systemMessage, for the user and not for Claude;
nothing more is sent for it and nothing is written. A gateway that names no number: no line. The idea of the line is
from Token Monitor (github.com/Javis603/token-monitor, MIT); no code from it is used.

When the gateway does not take the Dromonex key (a typing mistake, a key that was replaced, paused or has ended), the same
hook says so, once, and the Read check leaves every Read alone until a key works again.

Only a value with the form of a Dromonex key (KEY_FORM: dmx_ in front) ever leaves this computer. Anything else, above all an
Anthropic API key pasted into the wrong field, is stopped here: it is not sent, not shown and not logged, every Read goes on as
usual, and the user is told once per session, at the first Read. (Claude Code itself keeps what was typed into its dialog, in its own
credential store, until another value is entered: a plugin cannot check it there.)

Settings (environment): DMX_KEY, the Dromonex key (else the install prompt's value, else the first line of
~/.dromonex/key); DMX_URL, the gateway (default https://gw.dromonex.com; plain http only to this machine); DMX_LOG,
a file for one JSON line per call with numbers only (never text, names, paths or the key); nothing is logged without
it. DMX_SHOW_SAVED=0 (or false, no, off) turns the saving's line off; DMX_LANG (en, zh-TW, zh-CN) sets its language,
else the system's display language or locale, else English."""
import gzip
import json
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

VERSION = "0.3.1"
GATEWAY = "https://gw.dromonex.com"
ENDPOINT = "/dmx/read_doc"
TIMEOUT = 35            # seconds per socket wait; the gateway waits at most 25 s for a conversion (DOC_WAIT)
TOTAL_WAIT = 50         # seconds for all tries of one call together (MCP clients may give up on a call after 60)
RETRY_PAUSES = (1.0, 3.0)   # before the 2nd and the 3rd try, each plus up to RETRY_JITTER seconds at random
RETRY_JITTER = 1.0
RETRY_MIN_LEFT = 12     # a retry starts only while at least this many of the TOTAL_WAIT seconds are left
RESTARTING = (502, 503)  # the proxy's answers while the gateway restarts (a deploy): no x-should-retry header
MIN_CHARS = 400         # the gateway's CONVERT_MIN_CHARS: shorter texts are never converted, so not sent
MAX_CHARS = 200_000     # the gateway's DOC_MAX_CHARS: longer texts are never converted, so not sent
MAX_FILE_BYTES = 8 * MAX_CHARS   # a larger file has more than MAX_CHARS characters: not read at all
GZIP_MIN_BYTES = 16 * 1024
RETURN_MAX_TOKENS = 20_000       # the file's own text is returned whole only up to this estimate (MCP output limit)
HOOK_EXT = {".md", ".txt", ".log"}
HOOK_MIN_CHARS = 4000
UPLOAD_EXT = {".md", ".markdown", ".txt", ".text", ".log", ".rst", ".adoc", ".asciidoc", ".org"}
TOOL = "read_doc"
CHECK_TOOL = "read_check"   # called by hooks/hooks.json (type mcp_tool) before each Read and after each read_doc;
                            # the model has no use for it
HOOK_FIELDS = ("file_path", "offset", "limit", "pages")
NOTE_FIELD = "read_doc_path"    # read_check's argument after read_doc (PostToolUse): the path read_doc was given
VIAS = ("cmd/custom", "cmd/py", "cmd/python", "sh/custom", "sh/python3", "sh/python")   # DMX_VIA from the launchers
# The name Claude Code gives the tool of a plugin's server: mcp__plugin_<plugin name>_<server name>__<tool> (plugin
# "dromonex" in .claude-plugin/plugin.json, server "dmx" in .mcp.json). DMX_TOOL_NAME overrides it (tests, or the
# server added by hand as "dmx": mcp__dmx__read_doc).
FULL_TOOL = "mcp__plugin_dromonex_dmx__" + TOOL

INSTRUCTIONS = ("Dromonex token saver: for long text files (notes, logs, articles, docs; not code) call read_doc "
                "instead of a whole-file Read. It returns page images plus exact names, codes and numbers, and "
                "the passages most relevant to your question.")
Q_DESC = ("What you are looking for (optional, but it chooses the passages). Use the words the file itself "
          "likely uses; if the file may be in English, add the English key words.")
DESCRIPTION = ("Read a long text file (notes, logs, articles, docs; not code) as page images plus the exact text of "
               "easily misread names, codes and numbers, and the passages most relevant to your question. Uses "
               "fewer tokens than a whole-file Read. For exact wording of a few lines, use Read with offset and limit.")
TOO_LONG = ("read_doc: this file is too long to return whole. Read it in parts with Read offset and limit, or "
            "search it with Grep.")
OUTSIDE = "read_doc reads files inside the project folder only. Use Read for this file."
SECRET = "read_doc does not read files that may hold secrets (keys, passwords, tokens)."
CHECK_DESC = ("Used only by the Dromonex plugin's own hooks, before a Read and after read_doc. Do not call it; it "
              "reads nothing for you.")
DENY_REASON = ("DMX-PLUGIN: this file is long text. To save tokens, call %s with path=%s: it returns page images "
               "plus the exact text of names, codes and numbers, and the passages most relevant to your question. "
               "For exact wording of a few lines, use Read with offset and limit; that is not blocked.")

# Files that may hold secrets: refused by read_doc (never read, never sent) and never redirected by the hook.
SECRET_NAMES = {".netrc", "_netrc", ".npmrc", ".pypirc", ".pgpass", ".git-credentials", ".htpasswd", ".dockercfg",
                "kubeconfig", "known_hosts", "authorized_keys"}
SECRET_EXT = {".pem", ".key", ".p12", ".pfx", ".jks", ".keystore", ".kdbx", ".gpg", ".asc", ".ppk", ".ovpn",
              ".crt", ".cer", ".der", ".csr"}
SECRET_WORDS = ("secret", "credential", "password", "passwd", "apikey", "api_key", "api-key", "private_key",
                "privatekey", "private-key")
SECRET_DIRS = {".ssh", "ssh", ".aws", ".gnupg", ".kube", ".docker", ".azure", "gcloud", ".password-store"}
SSH_KEYS = {"id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "id_ecdsa_sk", "id_ed25519_sk"}

W_CJK, W_ALNUM, W_SPACE, W_PUNCT, W_OTHER = 1168, 335, 359, 1041, 2341   # tokens per 1,000 characters of each kind (a rough estimate)

# "about N tokens saved" (idea from Token Monitor, github.com/Javis603/token-monitor, MIT; no code from it is used)
NOTE_TTL = 120          # seconds a note is kept for the PostToolUse hook that takes it (it comes right after read_doc)
SAVED_MAX = 10_000_000  # a larger number in the gateway's answer is taken for a mistake: no line
NOTE_MAX = 32           # notes kept at most; the oldest go first
NOTE_TEXT = {"en": "Dromonex: about {n} tokens saved on this file (estimate)",
             "zh-TW": "Dromonex：這份約省下 {n} token（估計）",
             "zh-CN": "Dromonex：这份约省下 {n} token（估计）"}
OFF_WORDS = ("0", "false", "no", "off")
# The gateway does not take the Dromonex key: said once, and Reads are left alone from then on (CODE)
REFUSED = ("http-401", "http-403")
REFUSED_TEXT = {"en": "Dromonex: your Dromonex key was not accepted, so files are read the normal way. Get a key at "
                      "https://account.dromonex.com and enter it with /plugin configure dromonex@dromonex",
                "zh-TW": "Dromonex：你的 Dromonex 金鑰沒有被接受，所以檔案照平常的方式讀。到 https://account.dromonex.com 拿金鑰，"
                         "再用 /plugin configure dromonex@dromonex 輸入。",
                "zh-CN": "Dromonex：你的 Dromonex 密钥没有被接受，所以文件照平常的方式读。到 https://account.dromonex.com 拿密钥，"
                         "再用 /plugin configure dromonex@dromonex 输入。"}
# What a Dromonex key looks like (the trial key and everybody's own). Nothing else is ever sent (own_key).
KEY_FORM = re.compile(r"dmx_[A-Za-z0-9_-]{8,200}")
# Something else is entered: what it is ("anthropic", "wrong"), what happened, and what to do ("plugin": it came from Claude Code's
# dialog; "own": from {where}). Never the value itself.
WRONG_TEXT = {
    "en": {"anthropic": "Dromonex: an Anthropic API key is entered where your Dromonex key belongs. ",
           "wrong": "Dromonex: what is entered as your Dromonex key is not one. ",
           "what": "It was stopped on your computer and not sent anywhere; files are read the normal way. ",
           "plugin": "Run /plugin configure dromonex@dromonex and enter your Dromonex key (it starts with dmx_); that replaces "
                     "what is there now.",
           "own": "Put your Dromonex key (it starts with dmx_) into {where} instead."},
    "zh-TW": {"anthropic": "Dromonex：Dromonex 金鑰那一格填成 Anthropic API 金鑰了。", "wrong": "Dromonex：填的不是 Dromonex 金鑰。",
              "what": "已經在你的電腦上擋下，沒有送出去；檔案照平常的方式讀。",
              "plugin": "請執行 /plugin configure dromonex@dromonex，改填你的 Dromonex 金鑰（dmx_ 開頭），原本填的就會換掉。",
              "own": "請把 {where} 換成你的 Dromonex 金鑰（dmx_ 開頭）。"},
    "zh-CN": {"anthropic": "Dromonex：Dromonex 密钥那一栏填成 Anthropic API 密钥了。", "wrong": "Dromonex：填的不是 Dromonex 密钥。",
              "what": "已经在你的电脑上拦下，没有发送出去；文件照平常的方式读。",
              "plugin": "请运行 /plugin configure dromonex@dromonex，改填你的 Dromonex 密钥（dmx_ 开头），原来填的就会换掉。",
              "own": "请把 {where} 换成你的 Dromonex 密钥（dmx_ 开头）。"}}


def est_tokens(s):
    """A rough token estimate that errs high, so a cap on it errs toward refusing."""
    total = 0
    for ch in s:
        o = ord(ch)
        if 0x4E00 <= o <= 0x9FFF or 0x3400 <= o <= 0x4DBF or 0x20000 <= o <= 0x2FFFF:
            total += W_CJK
        elif o < 128:
            total += W_ALNUM if ch.isalnum() else W_SPACE if ch.isspace() else W_PUNCT
        else:
            total += W_OTHER
    return (total + 999) // 1000


def normalise(text):
    """As the gateway's readdoc.normalise and a whole-file Read: CRLF and a bare CR become LF; trailing breaks go."""
    return text.replace("\r\n", "\n").replace("\r", "\n").rstrip("\n")


def project_root():
    """The project folder: CLAUDE_PROJECT_DIR when Claude Code sets it, else the folder Claude Code started us in."""
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()


def inside(root, path):
    r, p = os.path.normcase(str(root)), os.path.normcase(str(path))
    return p.startswith(r.rstrip("\\/") + os.sep)


def secret_looking(rel_parts):
    """True when a name or folder below the project folder suggests keys, passwords or tokens: .env files, key and
    certificate files, SSH and cloud folders, names with secret/credential/password. rel_parts: the resolved path's
    parts below the project folder (so a link cannot hide it, and the project folder's own name does not count)."""
    parts = [s.lower() for s in rel_parts]
    name = parts[-1] if parts else ""
    if name.startswith(".env") or name in SECRET_NAMES or name.split(".")[0] in SSH_KEYS:
        return True
    if os.path.splitext(name)[1] in SECRET_EXT:
        return True
    if any(w in s for s in parts for w in SECRET_WORDS):
        return True
    return any(s in SECRET_DIRS for s in parts[:-1])


class Refused(Exception):
    """A path read_doc does not read; args[0] is the text Claude gets."""


def resolve(raw, root):
    """The file a path argument names: absolute, or relative to the project folder; resolved (links followed).
    Refused for a path outside the project folder or a secret-looking one."""
    if not isinstance(raw, str) or not raw.strip():
        raise FileNotFoundError("no path")
    p = Path(raw)
    p = (p if p.is_absolute() else root / p).resolve()
    if not inside(root, p):
        raise Refused(OUTSIDE)
    if secret_looking(Path(os.path.relpath(p, root)).parts):
        raise Refused(SECRET)
    return p


def uploadable(path):
    return path.suffix.lower() in UPLOAD_EXT


def read_text(path):
    """(text, too_big): the file as strict UTF-8, normalised; too_big without reading when the file has surely more
    than MAX_CHARS characters."""
    size = path.stat().st_size
    if size > MAX_FILE_BYTES:
        return None, True
    with open(path, "rb") as f:
        raw = f.read(MAX_FILE_BYTES + 1)
    return normalise(raw.decode("utf-8", errors="strict")), False


def entered():
    """What is set as the Dromonex key, as (where, value): DMX_KEY (the user's own variable), DMX_PLUGIN_KEY (the install
    prompt's value, which .mcp.json gives the MCP server under this name so that it never replaces a DMX_KEY the user set: the
    hook sees the user's variable, and both must use the same key), CLAUDE_PLUGIN_OPTION_DMX_KEY (the install prompt's value as
    Claude Code gives it to a hook), the first non-empty line of ~/.dromonex/key. An empty value or one left as an unfilled
    ${...} counts as unset."""
    for name in ("DMX_KEY", "DMX_PLUGIN_KEY", "CLAUDE_PLUGIN_OPTION_DMX_KEY"):
        k = (os.environ.get(name) or "").strip()
        if k and not k.startswith("${"):
            yield (name if name == "DMX_KEY" else "plugin"), k
    try:
        for line in (Path.home() / ".dromonex" / "key").read_text("utf-8").splitlines():
            if line.strip():
                yield "~/.dromonex/key", line.strip()
                break
    except (OSError, ValueError):
        pass


def is_key(value):
    """True for something that has the form of a Dromonex key and holds no Anthropic key (two keys pasted in one go)."""
    return bool(KEY_FORM.fullmatch(value)) and "sk-ant" not in value.lower()


def key_state():
    """(key, form, where). The first value that has the form of a Dromonex key: (it, "ok", its place). None has it: ("", form of the
    first one, its place), where form is "anthropic" for a value that holds an Anthropic key and "wrong" for anything else. Nothing
    is set: ("", "none", ""). A value of another form is never returned, so nothing can send, show or log it."""
    other = ("", "none", "")
    for where, value in entered():
        if is_key(value):
            return value, "ok", where
        if other[1] == "none":
            other = "", "anthropic" if "sk-ant" in value.lower() else "wrong", where
    return other


def own_key():
    """The Dromonex key, or "" when none is set or something else is entered. Never printed or logged."""
    return key_state()[0]


def gateway_url():
    """The endpoint's URL, or None when DMX_URL is unusable: https, or plain http only to this machine (the key
    must not cross a network unencrypted)."""
    base = (os.environ.get("DMX_URL") or GATEWAY).strip().rstrip("/")
    u = urllib.parse.urlsplit(base)
    if u.scheme == "https" and u.hostname:
        return base + ENDPOINT
    if u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost", "::1"):
        return base + ENDPOINT
    return None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is never followed: urllib would resend the Dromonex key to the new address. It ends as http-3xx."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = urllib.request.build_opener(_NoRedirect)


def post_once(url, body, headers, timeout):
    """(status, body bytes or None, retry): one POST; raises on a network failure. retry: the answer says a new try
    is safe (x-should-retry: true, the gateway's 529 busy), or it is the proxy's 502/503 without that header."""
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with OPENER.open(req, timeout=timeout) as r:
            return r.status, r.read(), False
    except urllib.error.HTTPError as e:
        said = (e.headers.get("x-should-retry") or "").strip().lower() if e.headers is not None else ""
        e.close()
        return e.code, None, said == "true" or (e.code in RESTARTING and not said)


def ask_gateway(text, question, title, key):
    """(content or None, code, saved): the gateway's content blocks when it converted the text, else None with a short
    code for the log ("plain", "http-<status>", "net-<ExcType>", "no-url", "bad-answer"; "+r<n>" after n retries), and
    about how many tokens that saves, as the gateway says (0: it names no number).
    A busy gateway (529) or a restarting one (502/503) is tried again after a short pause, at most twice, and only
    while RETRY_MIN_LEFT of the TOTAL_WAIT seconds are left. A retry is safe: a conversion still running at the
    gateway is joined, not started again."""
    if not is_key(key):     # own_key gives nothing else; this is the last door
        return None, "wrong-key", 0
    url = gateway_url()
    if url is None:
        return None, "no-url", 0
    body = json.dumps({"text": text, "question": question, "title": title}, ensure_ascii=False).encode("utf-8")
    headers = {"content-type": "application/json", "x-dmx-key": key, "user-agent": "dmx-plugin/" + VERSION}
    if len(body) >= GZIP_MIN_BYTES:
        body = gzip.compress(body, 6)
        headers["content-encoding"] = "gzip"
    start = time.monotonic()
    tries = 0
    while True:
        tries += 1
        suffix = "+r%d" % (tries - 1) if tries > 1 else ""
        try:
            status, raw, retry = post_once(url, body, headers,
                                           min(TIMEOUT, TOTAL_WAIT - (time.monotonic() - start)))
        except Exception as e:  # noqa: BLE001  DNS, refused, reset, timeout, TLS: the file's own text then
            return None, "net-" + type(e).__name__ + suffix, 0
        if status == 200 or not retry or tries > len(RETRY_PAUSES):
            break
        pause = RETRY_PAUSES[tries - 1] + random.random() * RETRY_JITTER
        if TOTAL_WAIT - (time.monotonic() - start) - pause < RETRY_MIN_LEFT:
            break
        time.sleep(pause)
    if status != 200:
        return None, "http-%d" % status + suffix, 0
    return converted_content(raw, suffix)


def converted_content(raw, suffix=""):
    """(content or None, code + suffix, saved) from the body of a 200 answer."""
    try:
        ans = json.loads(raw)
    except ValueError:
        return None, "bad-answer" + suffix, 0
    if not isinstance(ans, dict) or ans.get("converted") is not True:
        return None, "plain" + suffix, 0
    content = ans.get("content")
    ok = isinstance(content, list) and content and all(
        isinstance(c, dict) and (c.get("type") == "text" and isinstance(c.get("text"), str) or
                                 c.get("type") == "image" and isinstance(c.get("data"), str) and
                                 isinstance(c.get("mimeType"), str)) for c in content)
    if not ok:
        return None, "bad-answer" + suffix, 0
    saved = ans.get("saved_tokens")
    return content, "converted" + suffix, saved if type(saved) is int and 0 < saved <= SAVED_MAX else 0


# ---- "about N tokens saved": a line for the user after a converted read_doc (idea from Token Monitor,
# github.com/Javis603/token-monitor, MIT; no code from it is used). read_doc keeps the number in memory; the
# PostToolUse hook (read_check with NOTE_FIELD) takes it once and shows it as its systemMessage. ----

NOTE_LOCK = threading.Lock()
NOTES = []      # [time.monotonic(), file key, tokens saved], for the PostToolUse hook after read_doc
CODE = {"refused": False, "told": False}    # what the gateway last said of the Dromonex key, and whether the user knows
WRONG = {"told": False}                     # whether the user knows that something else is entered


def file_key(path):
    return os.path.normcase(str(path))


def keep(key, saved):
    """Adds [now, key, saved] to NOTES, dropping entries older than NOTE_TTL and the oldest beyond NOTE_MAX."""
    now = time.monotonic()
    with NOTE_LOCK:
        NOTES[:] = [e for e in NOTES if now - e[0] <= NOTE_TTL][-(NOTE_MAX - 1):]
        NOTES.append([now, key, saved])


def take(key):
    """The oldest number kept for key within NOTE_TTL, taken off; else None."""
    now = time.monotonic()
    with NOTE_LOCK:
        NOTES[:] = [e for e in NOTES if now - e[0] <= NOTE_TTL]
        for i, e in enumerate(NOTES):
            if e[1] == key:
                return NOTES.pop(i)[2]
    return None


def heard(code):
    """Keeps what an answer says of the Dromonex key: refused, or taken. Every other failure says nothing of it."""
    code = code.split("+")[0]
    with NOTE_LOCK:
        if code in REFUSED:
            CODE["refused"] = True
        elif code in ("converted", "plain"):
            CODE.update(refused=False, told=False)


def to_tell():
    """True once after the gateway refused the Dromonex key."""
    with NOTE_LOCK:
        if not CODE["refused"] or CODE["told"]:
            return False
        CODE["told"] = True
        return True


def wrong_note():
    """The line for the user when something other than a Dromonex key is entered: once per session, else None."""
    _, form, where = key_state()
    if form not in ("anthropic", "wrong"):
        return None
    with NOTE_LOCK:
        if WRONG["told"]:
            return None
        WRONG["told"] = True
    t = WRONG_TEXT[note_lang()]
    return t[form] + t["what"] + (t["plugin"] if where == "plugin" else t["own"].format(where=where))


def show_saved():
    """False when DMX_SHOW_SAVED turns the line off (0, false, no or off)."""
    return (os.environ.get("DMX_SHOW_SAVED") or "").strip().lower() not in OFF_WORDS


def lang_of(tag):
    """en, zh-TW or zh-CN for a language tag or a locale (zh-TW, zh_HK.UTF-8, zh-Hant, zh_CN.UTF-8, en_US, C)."""
    t = tag.strip().lower().replace("-", "_")
    if not t.startswith("zh"):
        return "en"
    return "zh-TW" if any(s in t for s in ("_tw", "_hk", "_mo", "hant")) else "zh-CN"


def windows_lang():
    """zh-TW or zh-CN for a Chinese Windows display language (GetUserDefaultUILanguage), else None."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        lid = ctypes.windll.kernel32.GetUserDefaultUILanguage()  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        return None
    return "zh-TW" if lid in (0x0404, 0x0C04, 0x1404) else "zh-CN" if lid in (0x0804, 0x1004) else None


def note_lang():
    """The line's language: DMX_LANG, else a Chinese Windows display language, else the locale (LC_ALL, LC_MESSAGES,
    LANG; the first one set), else en."""
    tag = (os.environ.get("DMX_LANG") or "").strip()
    if tag:
        return lang_of(tag)
    win = windows_lang()
    if win:
        return win
    for name in ("LC_ALL", "LC_MESSAGES", "LANG"):
        tag = (os.environ.get(name) or "").strip()
        if tag:
            return lang_of(tag)
    return "en"


def note_verdict(raw):
    """(out, why) for the PostToolUse hook after read_doc (read_check with NOTE_FIELD): {"systemMessage": the line}
    when read_doc kept a saving for this file, when the gateway did not take the Dromonex key or when something else is entered
    (both once), else {}. why: a fixed code (for the log). Never raises."""
    try:
        wrong = wrong_note()
        if wrong:
            return {"systemMessage": wrong}, "wrong-key"
        if to_tell():
            return {"systemMessage": REFUSED_TEXT[note_lang()]}, "bad-code"
        if not show_saved():
            return {}, "off"
        if absent(raw) or not isinstance(raw, str):
            return {}, "no-path"
        saved = take(file_key(resolve(raw, project_root())))
        if saved is None:
            return {}, "none"
        return {"systemMessage": NOTE_TEXT[note_lang()].format(n="{:,}".format(saved))}, "shown"
    except Exception as e:  # noqa: BLE001  refused or unreadable path: no line
        return {}, "err-" + type(e).__name__


# ---- the MCP stdio server: newline-delimited JSON-RPC 2.0 on stdin/stdout; nothing else goes to stdout ----

OUT_LOCK = threading.Lock()
LOG_LOCK = threading.Lock()
SLOTS = threading.BoundedSemaphore(4)   # read_doc calls at once; more wait for a slot


def log(rec):
    """One JSON line to DMX_LOG: numbers and fixed codes only. Nothing without DMX_LOG; a failing log is ignored."""
    path = os.environ.get("DMX_LOG")
    if not path:
        return
    rec["t"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    try:
        with LOG_LOCK, open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
    except OSError:
        pass


def send(obj):
    data = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
    with OUT_LOCK:
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()


def tool_def():
    return {"name": TOOL, "description": DESCRIPTION,
            "inputSchema": {"type": "object",
                            "properties": {"path": {"type": "string", "description": "Absolute path of the file"},
                                           "question": {"type": "string", "description": Q_DESC}},
                            "required": ["path"]},
            "_meta": {"anthropic/alwaysLoad": True}}


def check_def():
    """read_check: any arguments (the hook sends file_path, offset, limit and pages as strings); not alwaysLoad, so
    the model sees at most its name among the deferred tools."""
    return {"name": CHECK_TOOL, "description": CHECK_DESC, "inputSchema": {"type": "object"}}


def read_doc(arguments, rec=None):
    """(content, is_error, code) for one call; raises on a local failure (the caller reports its type only). After a
    conversion the saving the gateway names is kept for the hook; the number goes to rec, for the log."""
    root = project_root()
    try:
        path = resolve(arguments.get("path"), root)
    except Refused as e:
        return [{"type": "text", "text": e.args[0]}], True, "refused"
    question = arguments.get("question")
    question = question if isinstance(question, str) else ""
    text, too_big = read_text(path)
    if too_big or text is None:
        return [{"type": "text", "text": TOO_LONG}], True, "too-big"
    content, code, saved = None, "local", 0
    key = own_key()
    if key and uploadable(path) and MIN_CHARS <= len(text) <= MAX_CHARS:
        content, code, saved = ask_gateway(text, question, path.name, key)
        heard(code)
    if content is not None:
        if rec is not None:
            rec["saved"] = saved
        if saved and show_saved():
            keep(file_key(path), saved)
        return content, False, code
    if est_tokens(text) > RETURN_MAX_TOKENS:
        return [{"type": "text", "text": TOO_LONG}], True, code + "/too-long"
    return [{"type": "text", "text": text}], False, code


def check(mid, params):
    """The hooks' tools/call (hooks/hooks.json, type mcp_tool): always one text item holding the hook's JSON, "{}"
    for no decision, and never isError, since Claude Code refuses the Read when a PreToolUse answer cannot be read.
    Before a Read (file_path...): the Read check; it logs the arguments' shapes, never values. After read_doc
    (NOTE_FIELD): the saving's line, logged as event "note". Takes no read_doc slot."""
    t = time.time()
    rec: dict = {"event": "check"}
    out = {}
    try:
        args = params.get("arguments")
        args = args if isinstance(args, dict) else {}
        if NOTE_FIELD in args:
            rec["event"] = "note"
            out, rec["why"] = note_verdict(args.get(NOTE_FIELD))
        else:
            rec["shape"] = {k: shape(args[k]) if k in args else "missing" for k in HOOK_FIELDS}
            rec["n_args"] = len(args)
            verdict, why = read_verdict(args)
            out = verdict or {}
            rec["why"] = why
    except Exception as e:  # noqa: BLE001  no decision: the Read goes ahead as usual
        rec["error"] = type(e).__name__
    rec["ms"] = int((time.time() - t) * 1000)
    log(rec)
    send({"jsonrpc": "2.0", "id": mid, "result": {
        "content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}], "isError": False}})


def call(mid, params):
    """One tools/call, in its own thread: answers with the content, or isError and the failure's type."""
    if params.get("name") == CHECK_TOOL:
        check(mid, params)
        return
    with SLOTS:
        t = time.time()
        rec: dict = {"event": "call"}
        try:
            if params.get("name") != TOOL:
                raise ValueError("unknown tool")
            args = params.get("arguments") or {}
            if not isinstance(args, dict):
                raise ValueError("bad arguments")
            content, is_error, code = read_doc(args, rec)
            rec.update(code=code, is_error=is_error, images=sum(c.get("type") == "image" for c in content))
        except Exception as e:  # noqa: BLE001  never a path or text in the answer or the log
            rec["error"] = type(e).__name__
            content, is_error = [{"type": "text", "text": "read_doc failed: %s" % type(e).__name__}], True
        rec["ms"] = int((time.time() - t) * 1000)
        log(rec)
        send({"jsonrpc": "2.0", "id": mid, "result": {"content": content, "isError": is_error}})


def handle(msg):
    method, mid = msg.get("method"), msg.get("id")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
    if method == "initialize":
        send({"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": params.get("protocolVersion") or "2025-06-18",
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "dmx", "version": VERSION}, "instructions": INSTRUCTIONS}})
    elif method == "tools/list":
        send({"jsonrpc": "2.0", "id": mid, "result": {"tools": [tool_def(), check_def()]}})
    elif method == "tools/call":
        threading.Thread(target=call, args=(mid, params), daemon=True).start()
    elif method == "ping":
        send({"jsonrpc": "2.0", "id": mid, "result": {}})
    elif mid is not None:  # notifications (no id) need no answer
        send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "method not found"}})


def serve():
    via = os.environ.get("DMX_VIA") or "direct"
    log({"event": "start", "version": VERSION, "key_set": bool(own_key()), "key_form": key_state()[1], "url_ok": gateway_url() is not None,
         "via": via if via in VIAS + ("direct",) else "other", "py": "%d.%d" % sys.version_info[:2]})
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            break
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        for m in (msg if isinstance(msg, list) else [msg]):
            if isinstance(m, dict) and "method" in m:
                handle(m)


# ---- the PreToolUse check on Read (read_check for the plugin's mcp_tool hook; "hook" mode for a command hook) ----

def absent(v):
    """True for a Read argument that holds no value: missing, empty, 0, or a placeholder the hook's input left as
    "${...}", "undefined" or "null" (an mcp_tool hook passes every field as a string, also an absent one)."""
    if v is None or v is False or v == 0:
        return True
    if isinstance(v, str):
        s = v.strip()
        return not s or s.startswith("${") or s in ("0", "undefined", "null", "None")
    return False


def shape(v):
    """A fixed code for what kind of value an argument holds (for the log; never the value itself)."""
    if v is None:
        return "none"
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, (int, float)):
        return "num"
    if isinstance(v, str):
        s = v.strip()
        if not s:
            return "empty"
        if s.startswith("${"):
            return "tmpl"
        if s in ("undefined", "null", "None"):
            return s.lower()
        if s.lstrip("-").isdigit():
            return "digits"
        if len(s) > 1 and s[0] == s[-1] == '"':
            return "quoted"
        return "str"
    return {list: "list", dict: "dict"}.get(type(v), "other")


def read_verdict(inp, tell=True):
    """(out, why) for a Read with these arguments. out is the hook's output that refuses a whole-file Read (no
    offset, limit or pages) of a long text document (HOOK_EXT, HOOK_MIN_CHARS to MAX_CHARS characters of strict
    UTF-8, inside the project folder, not secret-looking) while a key is set and not refused, and names read_doc in the
    reason Claude sees; else None, and the Read goes ahead. When something other than a Dromonex key is entered, the first call of
    the session gives the line that says so (tell; the Read goes ahead all the same). why: a fixed code (for the log). Never raises."""
    try:
        if not own_key():
            wrong = wrong_note() if tell else None
            if wrong:
                return {"systemMessage": wrong}, "wrong-key"
            return None, "no-key" if key_state()[1] == "none" else "wrong-key"
        if any(not absent(inp.get(k)) for k in ("offset", "limit", "pages")):
            return None, "part"
        if gateway_url() is None:
            return None, "no-url"
        if CODE["refused"]:
            return None, "bad-code"
        raw = inp.get("file_path")
        if absent(raw) or not isinstance(raw, str):
            return None, "no-path"
        try:
            path = resolve(raw, project_root())
        except Refused:
            return None, "refused"
        if path.suffix.lower() not in HOOK_EXT:
            return None, "ext"
        if not path.is_file():
            return None, "not-file"
        text, too_big = read_text(path)
        if too_big or text is None or len(text) > MAX_CHARS:
            return None, "long"
        if len(text) < HOOK_MIN_CHARS:
            return None, "short"
    except Exception as e:  # noqa: BLE001  missing, unreadable, not UTF-8: Read decides as usual
        return None, "err-" + type(e).__name__
    reason = DENY_REASON % (os.environ.get("DMX_TOOL_NAME") or FULL_TOOL, json.dumps(raw, ensure_ascii=False))
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}, "deny"


def hook():
    """The check as a command hook: the hook's JSON on stdin; the deny on stdout, else no output."""
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        if data.get("tool_name") != "Read":
            return
        inp = data.get("tool_input")
        out, _ = read_verdict(inp if isinstance(inp, dict) else {}, tell=False)    # a new process each time: it would say it every time
    except Exception:  # noqa: BLE001  unreadable input: Read decides as usual
        return
    if out is not None:
        sys.stdout.buffer.write(json.dumps(out, ensure_ascii=False).encode("utf-8"))
        sys.stdout.buffer.flush()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "mcp":
        serve()
    elif mode == "hook":
        hook()
    else:
        sys.stderr.write("usage: python -I dmx.py mcp|hook\n")
        sys.exit(2)


if __name__ == "__main__":
    main()
