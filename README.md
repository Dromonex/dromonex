# Dromonex for Claude Code

Run AI on fewer tokens. Dromonex is a relay service: the long documents and logs your AI reads are sent in a way that
uses fewer tokens. Website: https://dromonex.com/

There are two ways to use it with Claude Code:

- **The plugin** (new): Claude reads long text files (notes, logs, articles, docs) through Dromonex, for fewer
  tokens than a whole-file Read. It works with a Claude subscription or an Anthropic API key.
- **The gateway setup**: Claude Code's requests go through Dromonex, which uses fewer tokens on long documents and
  long command output; code and short content are passed on as they are. It needs an Anthropic Console API key; a
  Claude subscription sign-in does not work with it.

You need only one of them: the gateway setup already covers long file reads.

## Your Dromonex key

Dromonex is in a free test. Both ways need a Dromonex key, which starts with `dmx_`: sign up at
https://account.dromonex.com/signup, confirm your email address, and copy your key (it is shown once; if you lose it, make a
new one there). On the same site you see what you have saved this month, and you can pause the key or replace it.

The Dromonex key is not your Anthropic API key (`sk-ant-...`), which you get from Anthropic. The Terms of Use and the Privacy
Policy call the Dromonex key the invite code.

### Trial key

To try Dromonex before you sign up, use the trial key. Everybody can use it, for both ways, until we announce its end on
https://dromonex.com/, at least 30 days ahead:

```
dmx_hRfDyoyBeBH9aLPspclSxkxSRtNrB86lgM8CggIhliQ
```

## One shared server

Dromonex runs on one small shared server. When many people use it at the same time, requests wait
their turn, so Claude Code can be slower. With the plugin, a file is read the normal way when Dromonex is busy or
cannot be reached. With the gateway setup, if a wait gets too long, Dromonex answers "busy" and Claude Code retries on
its own; nothing is sent to Anthropic while a request waits, so you are not billed for it. You always use your own
Anthropic account (Anthropic bills you directly). For more capacity, a team setup or anything else, contact
service@dromonex.com (never put a key in an email).

## The plugin

You need: Claude Code 2.1.285 or later, Python 3.8 or later (on Windows `py` or `python`, on macOS and Linux
`python3` or `python`, or set `DMX_PYTHON` to the path of one), and a Dromonex key.

In Claude Code, run these three commands one at a time:

```
/plugin marketplace add Dromonex/dromonex
/plugin install dromonex@dromonex
/plugin configure dromonex@dromonex
```

At the third one, paste your Dromonex key. Then restart Claude Code. If adding the marketplace fails because you have
no SSH key for GitHub, start Claude Code with the environment variable `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1` and try
again.

What it does, and what it sends:

- When Claude asks to read a whole long text file (`.md`, `.txt` or `.log`, 4,000 characters or more), the plugin
  points it to the plugin's `read_doc` tool instead. Reads of a few lines, code and other files go on as usual.
- `read_doc` sends the file's text, the file's name (not its folder) and a short question from Claude about what it
  is looking for to the Dromonex server, with your Dromonex key. The server returns a version that costs fewer
  tokens.
- It sends only text documents inside your project folder. It refuses files that look like they hold secrets, such
  as `.env` files, key files, files in `.ssh` or `.aws` folders, and names with "secret", "password" or "api_key".
- Your Claude login and your Anthropic API key are never sent to Dromonex, and of your conversation only that question is:
  everything else stays between Claude Code and Anthropic. If an Anthropic API key, or anything else that is not a Dromonex
  key, is pasted into the plugin's field, the plugin stops it on your computer: it is not sent, shown or logged, files are
  read the normal way, and Claude Code shows you one line that says so.
- The server works on the text in memory and never writes the text, the file name or the question to disk or to its
  logs. For each call it records only the time, the result and an estimate of the tokens saved, under your Dromonex
  key.
- When Dromonex is busy, cannot be reached or passes a file on as it is, `read_doc` gives Claude the file's own text,
  so a read never fails because of Dromonex. Without a Dromonex key the plugin changes nothing. If your key is not accepted
  (a typing mistake, or a key you have replaced or paused), Claude Code shows you one line that says so, and files are read
  the normal way. To enter another key, run `/plugin configure dromonex@dromonex` again and restart Claude Code.
- When `read_doc` has saved tokens on a file, Claude Code shows you one line such as "Dromonex: about 4,700 tokens saved on
  this file (estimate)". The number comes from the Dromonex server with its answer; it is reckoned against a whole-file Read
  of the same file and is low on purpose. The line costs no tokens (Claude does not see it), and nothing more is sent or
  recorded for it. To turn it off, set the environment variable `DMX_SHOW_SAVED=0`. It is in English, or in Chinese if your
  system's language is Chinese; `DMX_LANG` (`en`, `zh-TW` or `zh-CN`) sets it yourself.

Tested on Windows: with Claude Code 2.1.346; version 0.2.0 with 2.1.358 in the terminal and in the VS Code extension; version
0.3.1 with 2.1.358 in the terminal. Not yet tested on real macOS or Linux machines: if it does not work there, please tell us
at service@dromonex.com.

To remove it, in Claude Code:

```
/plugin uninstall dromonex
/plugin marketplace remove dromonex
```

## The gateway setup (Anthropic API key only)

You need: Claude Code, a Dromonex key, and an Anthropic Console API key (it starts with `sk-ant-api`; a
Claude subscription sign-in does not work).

Models: Sonnet and Opus. Haiku requests are passed on unchanged.

Your data: your Anthropic API key is used only to pass your requests on; it is not written to any database or log. The content of
your conversations is handled only in the server's memory. Usage records hold only numbers and short codes and are
deleted after 90 days; copies in backups are normally gone within 112 days. Details:
[Privacy Policy](https://dromonex.com/privacy/), [Terms of Use](https://dromonex.com/terms/).

### Install

Windows (PowerShell):

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/Dromonex/dromonex/main/install.ps1))) -Lang en
```

macOS / Linux:

```sh
curl -fsSL https://raw.githubusercontent.com/Dromonex/dromonex/main/install.sh | sh -s -- --lang en
```

The installer asks for your Dromonex key and your Anthropic API key without showing them (if you mix them up, it says so and
changes nothing), then:

- makes a timestamped backup of your Claude Code settings file (`~/.claude/settings.json`, or the one in
  `CLAUDE_CONFIG_DIR`), next to it;
- adds `ANTHROPIC_BASE_URL`, `ANTHROPIC_AUTH_TOKEN` (your Anthropic API key) and `ANTHROPIC_CUSTOM_HEADERS` (your Dromonex
  key) under `env`;
- adds `ANTHROPIC_DEFAULT_HAIKU_MODEL` = `claude-haiku-5-5` there, unless you already chose a model there or in your
  environment: with your Anthropic API key in `ANTHROPIC_AUTH_TOKEN`, Claude Code would otherwise use your main model, which
  costs far more, for small background tasks such as titles and summaries of fetched pages;
- sets `autoCompactWindow` to 200000, unless you already chose a value;
- adds a `PreCompact` hook with compaction instructions;
- adds a small local reminder (a `PostToolUse` hook): when one tool output is longer than your free limit, you see
  one line saying so. The free test has no such limit now, so the reminder shows nothing. It costs no tokens and
  sends nothing to the model. Because your limit can change, at the first tool output of each session it asks the
  Dromonex gateway for your current limit (after that once a day per session at most, or after 10 minutes if the
  gateway did not answer), sending only your Dromonex key and the session id, nothing from the output. If the gateway
  does not answer within 2 seconds, it uses the limit it already has and shows nothing about it. On Windows it adds
  about 0.3 seconds to each tool call, plus the gateway's answer time once per session;
- keeps every other setting and hook you have. Running it again does not add anything twice.

If your settings file already has a different `ANTHROPIC_BASE_URL`, another service's token in `ANTHROPIC_AUTH_TOKEN`, a cloud
provider switch (`CLAUDE_CODE_USE_BEDROCK`, `CLAUDE_CODE_USE_VERTEX`, ...) or `apiKeyHelper`, which would keep your Anthropic API
key or Dromonex from being used, it lists them and asks before replacing or removing them (the uninstaller puts them back).
An Anthropic API key of your own in the settings file, in `ANTHROPIC_API_KEY` or `ANTHROPIC_AUTH_TOKEN`, is taken out without
a question, so that the file holds only one of them, and put back by the uninstaller; if you had set up Dromonex by hand, the key
that stood in `ANTHROPIC_AUTH_TOKEN` is replaced and is then only in the backup. So is what you add later, if you run the
installer again.
If another address, a provider switch or an `ANTHROPIC_API_KEY` is set in your environment outside the settings file, it tells
you; it does not change that.

With your Anthropic API key in `ANTHROPIC_AUTH_TOKEN`, Claude Code cannot fetch Anthropic's feature flags, so
[some features](https://code.claude.com/docs/en/env-vars#features-that-need-feature-flag-fetching) can be missing, and `/fast` is
off unless you set `CLAUDE_CODE_SKIP_FAST_MODE_ORG_CHECK=1`.

An earlier version of this installer put your Anthropic API key into `ANTHROPIC_API_KEY`. In the terminal that setup keeps
working. Only if you use the extension for VS Code, run the installer again: the key moves to `ANTHROPIC_AUTH_TOKEN`, which the
extension uses at once.

On macOS and Linux the settings file is made readable by you only, because it holds your keys. The macOS/Linux script
needs python3 or Node.js (on macOS it can also use the built-in osascript).

Restart Claude Code afterwards: sessions that were already open keep the old settings. You do not need to sign in: Claude
Code in the terminal and its extension for VS Code both use the Anthropic API key from your settings.

Options: `-Limit` / `--limit` (the limit the reminder assumes until the gateway says otherwise; 0, the default,
means no limit) and `-Contact` / `--contact` set what the reminder says, `-Gateway` / `--gateway` the Dromonex
address, `-Replace` / `--replace` replaces or removes the settings listed above without asking.
For automation only, the Dromonex key and the Anthropic API key can come from the environment variables `DROMONEX_KEY` and
`DROMONEX_ANTHROPIC_API_KEY` (read once, never printed; their earlier names, `DROMONEX_INVITE_CODE` and `DROMONEX_API_KEY`, still
work).

### Uninstall

Use the uninstaller rather than deleting the lines by hand: it also puts back what was there before.

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/Dromonex/dromonex/main/uninstall.ps1)))
```

```sh
curl -fsSL https://raw.githubusercontent.com/Dromonex/dromonex/main/uninstall.sh | sh
```

It makes a backup first, then removes what the installer added, both keys included (they are in the backup), and puts back what
was there before. Everything else stays. If you have changed the address (`ANTHROPIC_BASE_URL`), a key or a cloud provider switch
by hand since, it may leave the keys that are there and not put the earlier values back, so that no key is sent to the wrong
place. It then tells you which file has the earlier values, and where a key is still left. Backups next to the settings file can
contain your Anthropic API key; delete them when you no longer need them.

## Credits

The plugin's "tokens saved" line is an idea from Token Monitor (https://github.com/Javis603/token-monitor, MIT
License). No code from it is used.

---

Claude is a trademark of Anthropic. Dromonex is not affiliated with Anthropic and has no partnership with it.
