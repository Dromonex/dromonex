# Dromonex for Claude Code

Dromonex saves tokens on long tool outputs. These scripts connect your Claude Code to Dromonex, and remove it again.
[中文說明在下面](#中文說明)

You need: Claude Code, your Dromonex invite code (`dmx_...`, from your key page), and an Anthropic Console API key
(it starts with `sk-ant-api`; a Claude subscription sign-in does not work).

**Free test, shared server.** Dromonex is in a free test on a shared server with limited capacity. When many people
use it at the same time, requests wait their turn, so Claude Code can be slower. If a wait gets too long, Dromonex
answers "busy" and Claude Code retries on its own; nothing is sent to Anthropic while a request waits, so you are not
billed for it. Each person gets their own invite code, and you always use your own Anthropic API key (Anthropic bills
you directly). To join, email service@dromonex.com (never put your API key in an email). For more capacity, a team
setup or anything else, contact service@dromonex.com.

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
- adds a small local reminder (a `PostToolUse` hook): when one tool output is longer than your free limit (20,000
  characters unless your plan says otherwise), you see one line saying so. Such an output is sent to the model
  unchanged; a higher limit is available at dromonex.com. The reminder costs no tokens and sends nothing to the model.
  Because your limit can change, at the first tool output of each session it asks the Dromonex gateway for your
  current limit (after that once a day per session at most, or after 10 minutes if the gateway did not answer),
  sending only your invite code and the session id, nothing from the output. If the gateway does not answer within
  2 seconds, it uses the limit it already has and shows nothing about it. On Windows it adds about 0.3 seconds to each
  tool call, plus the gateway's answer time once per session;
- keeps every other setting and hook you have. Running it again does not add anything twice.

If your settings already have a different `ANTHROPIC_BASE_URL`, or `ANTHROPIC_AUTH_TOKEN`, a cloud provider switch
(`CLAUDE_CODE_USE_BEDROCK`, `CLAUDE_CODE_USE_VERTEX`, ...) or `apiKeyHelper`, which would keep your API key or
Dromonex from being used, it lists them and asks before replacing or removing them (the uninstaller puts them back).
If one of these is set in your environment outside the settings file, it tells you; it does not change that.
On macOS and Linux the settings file is made readable by you only, because it holds your key. The macOS/Linux script
needs python3 or Node.js (on macOS it can also use the built-in osascript).

Restart Claude Code afterwards: sessions that were already open keep the old settings. The first time, Claude Code may
ask whether to use the API key from your settings: answer yes.

Options: `-Limit` / `--limit` (the limit the reminder assumes until the gateway says otherwise) and `-Contact` /
`--contact` set what the reminder says, `-Gateway` / `--gateway` the Dromonex address, `-Replace` / `--replace`
replaces or removes the settings listed above without asking.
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

---

## 中文說明

Dromonex 可以幫你在很長的工具輸出上省 token。這些腳本把你的 Claude Code 接上 Dromonex，也可以再移除。

需要：Claude Code、你的 Dromonex 邀請碼（`dmx_...`，在金鑰頁面上）、Anthropic Console 的 API 金鑰（以 `sk-ant-api`
開頭；Claude 訂閱方案的登入不能用）。

### 安裝

Windows（PowerShell）：

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/Dromonex/dromonex/main/install.ps1))) -Lang zh-TW
```

macOS / Linux：

```sh
curl -fsSL https://raw.githubusercontent.com/Dromonex/dromonex/main/install.sh | sh -s -- --lang zh-TW
```

安裝程式會請你輸入邀請碼和 API 金鑰（畫面上不會顯示），然後：

- 先在 Claude Code 設定檔（`~/.claude/settings.json`，或 `CLAUDE_CONFIG_DIR` 裡的那一個）旁邊存一份加上時間的備份；
- 在 `env` 裡加上 `ANTHROPIC_BASE_URL`、`ANTHROPIC_API_KEY` 和 `ANTHROPIC_CUSTOM_HEADERS`（你的邀請碼）；
- 把 `autoCompactWindow` 設成 200000，你原本有設別的值就保留你的；
- 加上一個 `PreCompact` hook（壓縮時的指示）；
- 加上一個在你電腦上執行的小提醒（`PostToolUse` hook）：單次工具輸出超過你的免費上限（沒有另外約定時是 20,000 字元）
  時，畫面上會出現一行說明。這樣的輸出會原封不動送給模型；需要更高的上限請到 dromonex.com。提醒不花 token，也不會傳給
  模型。因為上限可能改變，每個對話的第一個工具輸出時，它會向 Dromonex 閘道詢問你目前的上限（之後每個對話一天最多
  一次；閘道沒回應時 10 分鐘後再問），只送出你的邀請碼和對話編號，不含輸出內容。閘道 2 秒內沒回應時，就用它已知的
  上限，畫面上不會出現錯誤。在 Windows 上每次工具呼叫大約多 0.3 秒，每個對話第一次還要加上閘道回應的時間；
- 你原本的其他設定和 hook 都保留。重複執行不會重複加入。

如果設定裡原本就有別的 `ANTHROPIC_BASE_URL`，或是 `ANTHROPIC_AUTH_TOKEN`、雲端供應商開關（`CLAUDE_CODE_USE_BEDROCK`、
`CLAUDE_CODE_USE_VERTEX` 等）、`apiKeyHelper` 這些會讓你的 API 金鑰或 Dromonex 用不到的設定，會先列出來，問你要不要換掉
或移除（移除時會放回去）。如果是設定檔以外的環境變數設了它們，會提醒你，但不會去改。在 macOS 和 Linux 上，設定檔會改成
只有你自己能讀，因為裡面有你的金鑰。macOS/Linux 的腳本需要 python3 或 Node.js（macOS 也可以用內建的 osascript）。

裝好後請重新啟動 Claude Code：已經開著的對話還在用舊設定。第一次使用時，Claude Code 可能會問要不要使用設定裡的
API 金鑰：請選 yes。

選項：`-Limit` / `--limit`（閘道回覆前，提醒先用的上限）和 `-Contact` / `--contact` 設定提醒的內容，`-Gateway` /
`--gateway` 設定 Dromonex 位址，`-Replace` / `--replace` 不詢問就換掉或移除上面列出的設定。只限自動化時，邀請碼和金鑰
可以放在環境變數 `DROMONEX_INVITE_CODE` 和 `DROMONEX_API_KEY`（只讀一次，不會顯示）。

### 移除

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/Dromonex/dromonex/main/uninstall.ps1))) -Lang zh-TW
```

```sh
curl -fsSL https://raw.githubusercontent.com/Dromonex/dromonex/main/uninstall.sh | sh -s -- --lang zh-TW
```

只移除安裝程式加上的東西，被換掉或移除的設定會放回去，其他都不動，並且先做備份。設定檔旁邊的備份可能含有
API 金鑰，不需要時請刪掉。
