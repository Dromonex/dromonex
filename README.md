# Dromonex for Claude Code

Dromonex saves tokens on long tool outputs. These scripts connect your Claude Code to Dromonex, and remove it again.

You need: Claude Code, the public invite code below, and an Anthropic Console API key (it starts with `sk-ant-api`;
a Claude subscription sign-in does not work).

**Free test, shared server.** Dromonex is in a free test. Everyone uses the same invite code:

```
dmx_hRfDyoyBeBH9aLPspclSxkxSRtNrB86lgM8CggIhliQ
```

It runs on one small shared server. When many people use it at the same time, requests wait their turn, so Claude
Code can be slower. If a wait gets too long, Dromonex answers "busy" and Claude Code retries on its own; nothing is
sent to Anthropic while a request waits, so you are not billed for it. You always use your own Anthropic API key
(Anthropic bills you directly). For more capacity, a team setup or anything else, contact service@dromonex.com
(never put your API key in an email).

## Install

Windows (PowerShell):

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/Dromonex/dromonex/main/install.ps1))) -Lang en
```

macOS / Linux:

```sh
curl -fsSL https://raw.githubusercontent.com/Dromonex/dromonex/main/install.sh | sh -s -- --lang en
```

The installer asks for your invite code and your API key without showing them, then:

- makes a timestamped backup of your Claude Code settings file (`~/.claude/settings.json`, or the one in
  `CLAUDE_CONFIG_DIR`), next to it;
- adds `ANTHROPIC_BASE_URL`, `ANTHROPIC_API_KEY` and `ANTHROPIC_CUSTOM_HEADERS` (your invite code) under `env`;
- sets `autoCompactWindow` to 200000, unless you already chose a value;
- adds a `PreCompact` hook with compaction instructions;
- adds a small local reminder (a `PostToolUse` hook): when one tool output is longer than your free limit, you see
  one line saying so. The free test has no such limit now, so the reminder shows nothing. It costs no tokens and
  sends nothing to the model. Because your limit can change, at the first tool output of each session it asks the
  Dromonex gateway for your current limit (after that once a day per session at most, or after 10 minutes if the
  gateway did not answer), sending only your invite code and the session id, nothing from the output. If the gateway
  does not answer within 2 seconds, it uses the limit it already has and shows nothing about it. On Windows it adds
  about 0.3 seconds to each tool call, plus the gateway's answer time once per session;
- keeps every other setting and hook you have. Running it again does not add anything twice.

If your settings already have a different `ANTHROPIC_BASE_URL`, or `ANTHROPIC_AUTH_TOKEN`, a cloud provider switch
(`CLAUDE_CODE_USE_BEDROCK`, `CLAUDE_CODE_USE_VERTEX`, ...) or `apiKeyHelper`, which would keep your API key or
Dromonex from being used, it lists them and asks before replacing or removing them (the uninstaller puts them back).
If one of these is set in your environment outside the settings file, it tells you; it does not change that.
On macOS and Linux the settings file is made readable by you only, because it holds your key. The macOS/Linux script
needs python3 or Node.js (on macOS it can also use the built-in osascript).

Restart Claude Code afterwards: sessions that were already open keep the old settings. The first time, Claude Code may
ask whether to use the API key from your settings: answer yes.

Options: `-Limit` / `--limit` (the limit the reminder assumes until the gateway says otherwise; 0, the default,
means no limit) and `-Contact` / `--contact` set what the reminder says, `-Gateway` / `--gateway` the Dromonex
address, `-Replace` / `--replace` replaces or removes the settings listed above without asking.
For automation only, the invite code and the key can come from the environment variables `DROMONEX_INVITE_CODE` and
`DROMONEX_API_KEY` (read once, never printed).

## Uninstall

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/Dromonex/dromonex/main/uninstall.ps1)))
```

```sh
curl -fsSL https://raw.githubusercontent.com/Dromonex/dromonex/main/uninstall.sh | sh
```

It removes exactly what the installer added, puts back the settings it replaced or removed, keeps everything else,
and makes a backup first. Backups next to the settings file can contain API keys; delete them when you no longer need
them.

