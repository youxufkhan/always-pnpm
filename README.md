<p align="center">
  <img src="assets/readme/hero.svg" alt="always-pnpm - Zero Package Redundancy. Deterministic pnpm Enforcement for Antigravity, Claude Code, OpenCode, and Codex" width="100%" />
</p>

<p align="center">
  <a href="https://github.com/youxufkhan/always-pnpm/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square" alt="License: MIT" /></a>
  <a href="https://pnpm.io"><img src="https://img.shields.io/badge/pnpm-Enforced-orange.svg?style=flat-square" alt="pnpm Enforced" /></a>
  <img src="https://img.shields.io/badge/Agents-Antigravity%20%7C%20Claude%20%7C%20OpenCode%20%7C%20Codex-8b5cf6.svg?style=flat-square" alt="Supported Agents" />
  <img src="https://img.shields.io/badge/Python-3.8+-38bdf8.svg?style=flat-square" alt="Python 3.8+" />
  <a href="https://github.com/youxufkhan/always-pnpm/actions/workflows/test.yml"><img src="https://github.com/youxufkhan/always-pnpm/actions/workflows/test.yml/badge.svg?branch=main" alt="Test status" /></a>
</p>

**Your agent keeps typing `npm` in your pnpm repo. This hook catches it and gives the right pnpm command**, for Claude Code, Codex, OpenCode and Antigravity.

<p align="center">
  <img src="assets/readme/demo.gif" alt="Claude Code runs npm install is-odd, always-pnpm blocks it and suggests pnpm add is-odd, and Claude runs that instead" width="720" />
</p>

**Claude Code:** install the plugin inside a session (2.1.275 or newer):

```
/plugin install always-pnpm --marketplace youxufkhan/always-pnpm
```

Other agents: see [Quick Installation](#installation). Needs `python3`.

It is more than a find-and-replace. `npx tsc` becomes `pnpm exec tsc`, because `pnpm dlx tsc` would download an unrelated package. `npm run build -w app` becomes `pnpm --filter app run build`. Chained commands work, and files your agent writes are left alone.

<p align="center">
  <img src="assets/readme/section-why.svg" alt="Why always-pnpm?" width="100%" />
</p>

In modern web development, running `npm install` across multiple projects duplicates hundreds of megabytes of identical dependencies in local `node_modules` folders, rapidly consuming tens of gigabytes of disk space.

`pnpm` solves this fundamentally by storing packages **once** in a global content-addressable store (`~/.local/share/pnpm/store`) and linking them into projects via filesystem hard links.

However, AI coding agents (**Antigravity**, **Claude Code**, **OpenCode**, and **Codex**) frequently default to `npm` or `npx` commands. **`always-pnpm`** intercepts commands at the tool lifecycle level, automatically rewriting or redirecting `npm` and `npx` invocations to `pnpm` with zero agent friction.

<p align="center">
  <img src="assets/readme/comparison.svg" alt="Storage Architecture Comparison: npm vs always-pnpm" width="100%" />
</p>

---

<p align="center">
  <img src="assets/readme/section-how.svg" alt="How It Works" width="100%" />
</p>

<p align="center">
  <img src="assets/readme/workflow.svg" alt="always-pnpm Hook Execution Lifecycle" width="100%" />
</p>

`always-pnpm` operates on a two-layer defense strategy:

1. **Cognitive Alignment (`AGENTS.md` / `CLAUDE.md`)**: Instructs the model upfront to select `pnpm`, write `pnpm` documentation, and convert legacy `package-lock.json` files via `pnpm import`.
2. **Runtime Lifecycle Enforcement**: Intercepts terminal commands deterministically according to each agent's native lifecycle model:

| Agent | Enforcement Mechanism | Hook / Plugin Type | Behavior |
| :--- | :--- | :--- | :--- |
| **Antigravity** | `PreToolUse` hook on `run_command` | `hooks.json` | Transparent in-place command overwrite |
| **Claude Code** | `PreToolUse` hook on `Bash` | `settings.json` or plugin `hooks/hooks.json` | Denies `npm` and instructs Claude with exact `pnpm` syntax |
| **OpenCode** | `tool.execute.before` plugin | `plugins/always-pnpm.js` | Transparent in-place command mutation |
| **Codex** | `PreToolUse` hook on `bash` | `hooks.json` | Blocks `npm` and instructs agent with exact `pnpm` syntax |

---

<a id="installation"></a>
<p align="center">
  <img src="assets/readme/section-install.svg" alt="Quick Installation" width="100%" />
</p>

### Claude Code Plugin
```bash
claude plugin marketplace add youxufkhan/always-pnpm
claude plugin install always-pnpm@always-pnpm
```
The plugin adds the hook and a pnpm skill. It does not edit your `CLAUDE.md`. Use the plugin or the script below for Claude Code, not both, or the hook runs twice.

### Option 1: Universal Auto-Detect Install
Automatically detects which agents are installed on your system and configures all of them:
```bash
curl -fsSL https://raw.githubusercontent.com/youxufkhan/always-pnpm/main/scripts/install.sh | bash
```
[Read the script first](scripts/install.sh). It downloads this repo, copies the files, adds a hook to each agent's config and appends pnpm rules to its `CLAUDE.md` or `AGENTS.md`. The hook itself makes no network requests.

**OpenCode:** works on V2, and on V1 from 1.18.29.

**Codex users:** open Codex and run `/hooks` once to review and trust the hook. Codex skips new or changed hooks until you do.

### Option 2: Target-Specific Installation
You can explicitly target one or more agents:
```bash
# Target specific agents
./scripts/install.sh --claude
./scripts/install.sh --opencode
./scripts/install.sh --codex
./scripts/install.sh --antigravity

# Configure all four targets regardless of detection
./scripts/install.sh --all
```

### Option 3: Clone & Symlink (For Developers / Live Updates)
Symlinks the repository so local changes apply immediately across your agent environments:
```bash
git clone https://github.com/youxufkhan/always-pnpm.git
cd always-pnpm
./scripts/install.sh --symlink
```

### Option 4: Repository-Specific Only (Local Workspace)
Enforces `always-pnpm` strictly inside the current project (`.claude/`, `.opencode/`, `.codex/`, `.agents/`):
```bash
./scripts/install.sh --local
```

### Uninstall
- **Claude Code plugin:** `claude plugin uninstall always-pnpm@always-pnpm`
- **Script install:**
  1. Delete the `rewrite_npm.py` hook entry from `~/.claude/settings.json` and `~/.codex/hooks.json`.
  2. Delete the "Mandatory pnpm Usage" section from `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md` and `~/.config/opencode/AGENTS.md`.
  3. Run `rm -rf ~/.local/share/always-pnpm ~/.gemini/config/plugins/always-pnpm ~/.config/opencode/skills/always-pnpm ~/.config/opencode/plugins/always-pnpm.js`

---

<p align="center">
  <img src="assets/readme/section-matrix.svg" alt="Command Translation Matrix" width="100%" />
</p>

The zero-dependency Python engine translates common `npm` and `npx` commands and flags:

| Input Command Pattern | Rewritten Output | Description |
| :--- | :--- | :--- |
| `npm install <pkgs>` / `npm i <pkgs>` | `pnpm add <pkgs>` | Add dependency |
| `npm i -D <pkgs>` / `--save-dev` | `pnpm add -D <pkgs>` | Add dev dependency |
| `npm i -E <pkgs>` / `--save-exact` | `pnpm add -E <pkgs>` | Add exact version |
| `npm i -O <pkgs>` / `--save-optional` | `pnpm add -O <pkgs>` | Add optional dependency |
| `npm i --save-peer <pkgs>` | `pnpm add --save-peer <pkgs>` | Add peer dependency |
| `npm i -g <pkgs>` / `--global` | `pnpm add -g <pkgs>` | Global package install |
| `npm install` / `npm i` (no args) | `pnpm install` | Install from lockfile |
| `npm ci` | `pnpm install --frozen-lockfile` | CI frozen lockfile install |
| `--omit=dev` / `--omit=optional` | `--prod` / `--no-optional` | Install flags |
| `--save`, `--legacy-peer-deps`, `--no-audit`, `--no-fund` | *(dropped)* | Install flags pnpm rejects |
| `npm update` / `npm up` | `pnpm update` | Update dependencies |
| `npm uninstall <pkgs>` / `npm rm` | `pnpm remove <pkgs>` | Remove dependency |
| `npx <cmd>` / `npm exec <cmd>` | `pnpm exec <cmd>` | Tool installed in the project |
| `npx <cmd>` / `npm exec <cmd>` | `pnpm dlx <cmd>` | Tool not installed in the project |
| `npx -p <pkg> <cmd>` | `pnpm dlx --package <pkg> <cmd>` | Binary from a named package |
| `npm run <script> -- <args>` | `pnpm run <script> <args>` | Execute npm script |
| `npm <cmd> -w <name>` / `--workspaces` | `pnpm --filter <name> <cmd>` / `pnpm -r <cmd>` | Workspace commands |
| `npm test` / `npm t` | `pnpm test` | Test script shortcut |
| `npm start` / `npm stop` | `pnpm start` / `pnpm stop` | Lifecycle shortcuts |
| `npm create <template>` | `pnpm create <template>` | Scaffolding |
| `npm init <template>` | `pnpm create <template>` | Initializer mapping |
| `npm init` / `npm init -y` | `pnpm init` | Package initialization |
| `npm ls` / `npm list` | `pnpm ls` | List installed packages |
| `npm why <pkg>` / `npm explain` | `pnpm why <pkg>` | Inspect dependency path |
| `npm outdated` | `pnpm outdated` | Check outdated packages |
| `npm audit` / `npm audit fix` | `pnpm audit` / `pnpm audit --fix` | Security audit |
| `npm cache clean --force` | `pnpm store prune` | Reclaim global disk space |
| `npm link` / `npm unlink` | `pnpm link` / `pnpm unlink` | Link local packages |
| `npm pack` / `npm publish` | `pnpm pack` / `pnpm publish` | Packaging & publishing |
| `npm rebuild` | `pnpm rebuild` | Rebuild native modules |

#### False-Positive Protection
Commands where `npm` appears only as an argument, in a string, in a comment or in a heredoc body remain untouched:
- `git commit -m "fix: npm build error"` $\rightarrow$ *unchanged*
- `echo "install with npm"` $\rightarrow$ *unchanged*
- `grep -r "npm" ./docs` $\rightarrow$ *unchanged*

#### Known Limits
- `npm` inside a quoted string is never rewritten, including `bash -c "npm install"` and `"$(npm root)"`.
- `npm` behind other wrappers (`xargs npm`, `sudo -u user npm`) and `yarn` are not caught at runtime; the rules file covers those.
- `npx` looks for the project tool before the command runs, so `npm install && npx tsc` on a fresh clone picks `pnpm dlx`.

---

## Testing & Verification

Run the comprehensive unit test suite and installer verification:

```bash
# Run unit & multi-agent integration tests
python3 -m unittest discover tests

# Run multi-agent installer test suite
bash tests/test_installer.sh
```

---

<p align="center">
  <a href="https://github.com/oil-oil/beautify-github-readme">
    <img src="assets/readme/footer-badge.svg" alt="README crafted with beautify-github-readme" />
  </a>
</p>

## License

MIT © [Yousuf Khan](https://github.com/youxufkhan)
