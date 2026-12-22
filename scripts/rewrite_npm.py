#!/usr/bin/env python3
"""
always-pnpm: Antigravity PreToolUse hook for run_command.
Intercepts shell commands and transparently rewrites npm/npx invocations to pnpm.
"""

import sys
import json
import os
import re


ALIAS = {"i": "add", "rm": "remove", "uninstall": "remove", "up": "update", "t": "test", "list": "ls", "explain": "why"}

GAP = r"(?:\s|\\\n)"  # whitespace, including a backslash line continuation
WORD = r"""(?:'[^']*'|"(?:[^"\\]|\\.)*"|\\[^\n]|[^\s'"\\])"""
ARG_RE = re.compile(rf"({GAP}*)({WORD}+)", re.S)

# Shell keywords, wrappers and KEY=VAL assignments that can precede the npm/npx word itself.
CMD_RE = re.compile(
    rf"(\s*(?:(?:if|then|else|elif|do|while|until|!|\{{|time|env|command|sudo(?:\s+-\w+)*|[A-Za-z_]\w*={WORD}*)\s+)*)"
    r"(np[mx])(?=\s|\\\n|$)(.*)", re.S)
CD_RE = re.compile(rf"\s*cd\s+({WORD}+)\s*", re.S)
REDIRECT_RE = re.compile(r"(?:\d+|&)?[<>]")
HEREDOC_RE = re.compile(r"""<<(-?)[ \t]*(?:'([^'\n]+)'|"([^"\n]+)"|\\?([\w.-]+))""")

# ponytail: common npm flags that take a separate value; extend when another one shows up.
VALUE_FLAGS = {"--prefix", "--registry", "--cache", "--userconfig", "--tag", "--loglevel"}

# npm install flags pnpm rejects -> pnpm equivalent (None = drop, no equivalent needed).
INSTALL_FLAGS = {
    "--omit=dev": "--prod", "--only=production": "--prod", "--only=prod": "--prod",
    "--omit=optional": "--no-optional",
    "--save": None, "-S": None, "--legacy-peer-deps": None, "--no-audit": None, "--no-fund": None,
}


def drop_first(args, word):
    """Remove the first argument equal to word. args is a list of (leading_gap, word)."""
    i = next((i for i, (_, w) in enumerate(args) if w == word), len(args))
    return args[:i] + args[i + 1:]


def translate_install_flags(args):
    out = []
    args = iter(args)
    for gap, word in args:
        if word in ("--omit", "--only"):
            word += "=" + next(args, ("", ""))[1]
        word = INSTALL_FLAGS.get(word, word)
        if word is not None:
            out.append((gap, word))
    return out


def take_workspaces(args):
    """Split npm's workspace flags off args; pnpm wants them as filters in front of the subcommand."""
    filters = ""
    out = []
    args = iter(args)
    for gap, word in args:
        if word == "--":
            return filters, out + [(gap, word), *args]
        name, eq, value = word.partition("=")
        if word in ("-ws", "--workspaces"):
            filters += " -r"
        elif name in ("-w", "--workspace"):
            value = value if eq else next(args, ("", ""))[1]
            # npm also takes a folder here; pnpm only treats it as one when it starts with ./
            is_folder = "/" in value and value.lstrip("'\"")[:1] not in ("@", ".", "/")
            filters += " --filter " + ("./" if is_folder else "") + value
        else:
            out.append((gap, word))
    return filters, out


def has_local_bin(tool, cwd):
    """Look where 'pnpm exec' looks: the current folder, then the workspace root."""
    # shortcut: checks before the command runs, so 'npm install && npx tsc' on a fresh clone still picks dlx;
    # resolve at run time if that matters.
    if os.path.isfile(os.path.join(cwd, "node_modules", ".bin", tool)):
        return True
    folder = os.path.abspath(cwd)
    while not os.path.isfile(os.path.join(folder, "pnpm-workspace.yaml")):
        parent = os.path.dirname(folder)
        if parent == folder:
            return False
        folder = parent
    return os.path.isfile(os.path.join(folder, "node_modules", ".bin", tool))


def translate_tool(args, cwd, local_only=False):
    """npx / npm exec: project tools run with 'pnpm exec', everything else with 'pnpm dlx'."""
    packages = ""
    while args and args[0][1].startswith("-"):
        flag = args[0][1]
        if flag in ("--no-install", "--no"):
            local_only = True
        elif flag in ("-p", "--package") and len(args) > 1:
            packages += " --package " + args[1][1]
            args = args[1:]
        elif flag.startswith("--package="):
            packages += " " + flag
        elif flag not in ("-y", "--yes", "--"):
            break
        args = args[1:]
        if flag == "--":
            break
    if local_only or (args and not packages and has_local_bin(args[0][1], cwd)):
        return "pnpm exec", args
    return "pnpm dlx" + packages, args


def translate(cmd, args, cwd):
    """Return (new_head, remaining_args)."""
    if cmd == "npx":
        return translate_tool(args, cwd)
    filters, args = take_workspaces(args)
    if filters:
        head, args = translate_npm(args, cwd, True)
        return head.replace("pnpm", "pnpm" + filters, 1), args
    return translate_npm(args, cwd)


def translate_npm(args, cwd, in_workspace=False):
    if not args:
        return "pnpm", args
    sub = ALIAS.get(args[0][1], args[0][1])
    rest = args[1:]
    first = rest[0][1] if rest else ""
    if sub in ("install", "add"):
        # 'npm install' -> 'pnpm install'; 'npm install <pkgs>' -> 'pnpm add <pkgs>'
        rest = translate_install_flags(rest)
        words = [w for _, w in rest]
        pkgs = [w for prev, w in zip([""] + words, words) if not w.startswith("-") and prev not in VALUE_FLAGS]
        return ("pnpm add" if pkgs else "pnpm install"), rest
    if sub == "ci":
        return "pnpm install --frozen-lockfile", translate_install_flags(rest)
    if sub == "init":
        if first and not first.startswith("-"):
            return "pnpm create", rest
        return "pnpm init", drop_first(rest, "-y")
    if sub == "exec":
        return translate_tool(drop_first(rest, "--"), cwd, in_workspace)
    if sub == "audit" and first == "fix":
        return "pnpm audit --fix", rest[1:]
    if sub == "cache" and first == "clean":
        return "pnpm store prune", drop_first(rest[1:], "--force")
    if sub in ("run", "run-script", "test", "start", "stop", "restart"):
        # npm swallows the first '--'; pnpm would hand it to the script.
        # npm reads these flags anywhere before it; pnpm only before the script name.
        head = f"pnpm {sub}"
        words = [w for _, w in rest]
        own = words[:words.index("--")] if "--" in words else words
        for flag, name in (("--if-present", "--if-present"), ("--silent", "--silent"), ("-s", "--silent")):
            if flag in own and sub in ("run", "run-script"):
                head += " " + name
                rest = drop_first(rest, flag)
        return head, drop_first(rest, "--")
    return f"pnpm {sub}", rest


def rewrite_segment(seg, cwd):
    """Rewrite one simple command; quotes, spacing and everything from the first redirect on survive as written."""
    m = CMD_RE.match(seg)
    if not m:
        return seg
    prefix, cmd, tail = m.groups()
    args = []
    pos = 0
    while True:
        arg = ARG_RE.match(tail, pos)
        if not arg or REDIRECT_RE.match(arg[2]):
            break
        args.append(arg.groups())
        pos = arg.end()
    if not arg and re.sub(GAP, "", tail[pos:]):
        return seg  # unclosed quote: not something we can parse
    head, args = translate(cmd, args, cwd)
    return prefix + head + "".join(gap + word for gap, word in args) + tail[pos:]


def heredoc_end(cmd_line, start, markers):
    """Index just past the heredoc bodies starting at start, or start if a closing marker is missing."""
    pos = start
    for dash, marker in markers:
        end = re.compile(r"^%s%s$" % (r"\t*" if dash else "", re.escape(marker)), re.M).search(cmd_line, pos)
        if not end:
            return start
        pos = end.end()
    return pos


def split_shell_pipeline(cmd_line):
    """
    Splits a compound shell command line by operators (&&, ||, ;, |, &, newline, subshell brackets)
    outside of quotes. Returns [(segment, delimiter)]; joining them gives back cmd_line.
    Comments and heredoc bodies are data, not commands, so they travel inside the delimiter.
    """
    segments = []
    start = 0  # where the current segment begins
    quote = ""
    heredocs = []
    i = 0
    n = len(cmd_line)

    while i < n:
        c = cmd_line[i]
        if c == "\\" and quote != "'":
            i += 2
            continue

        # Also inside double quotes: git commit -m "$(cat <<'EOF' ... EOF)"
        if c == "<" and quote != "'":
            if cmd_line.startswith("<<<", i):
                i += 3
                continue
            m = HEREDOC_RE.match(cmd_line, i)
            if m:
                heredocs.append((m[1], m[2] or m[3] or m[4]))
                i = m.end()
                continue

        size = 0
        if c == "\n" and quote != "'" and heredocs:
            size = heredoc_end(cmd_line, i + 1, heredocs) - i
            heredocs = []
            if quote:
                i += size
                continue
        elif quote:
            if c == quote:
                quote = ""
        elif c in "'\"":
            quote = c
        elif c == "#" and (i == 0 or cmd_line[i-1] in " \t\n;|&()`"):
            end = cmd_line.find("\n", i)
            size = (n if end < 0 else end) - i
        elif cmd_line[i:i+2] in ("&&", "||"):
            size = 2
        elif c == "&":
            # '&' inside a redirection (2>&1, &>file, >&2) is not a separator
            size = 0 if (i and cmd_line[i-1] in "<>") or cmd_line[i+1:i+2] == ">" else 1
        elif c == "(":
            # Only a subshell or $(...); not arr=(...) or a [[ =~ (...) ]] pattern
            size = 1 if not cmd_line[start:i].strip() or cmd_line[i-1] in "$<>" else 0
        elif c in ";|\n)`":
            size = 1

        if size:
            segments.append((cmd_line[start:i], cmd_line[i:i+size]))
            start = i + size
        i += size or 1

    segments.append((cmd_line[start:], ""))
    return segments


def rewrite_command_line(cmd_line, cwd=None):
    """
    Takes a shell command line string, rewrites any npm/npx invocations,
    and returns (rewritten_cmd_line, bool_changed). cwd is where the command will run.
    """
    try:
        cwd = cwd or os.getcwd()
        outer = []  # folders to return to when a subshell closes
        rewritten = ""
        for seg, delim in split_shell_pipeline(cmd_line):
            rewritten += rewrite_segment(seg, cwd) + delim
            cd = CD_RE.fullmatch(seg)
            if cd:
                cwd = os.path.join(cwd, os.path.expanduser(cd[1].strip("'\"")))
            if delim == "(":
                outer.append(cwd)
            elif delim == ")" and outer:
                cwd = outer.pop()
        return rewritten, rewritten != cmd_line
    except Exception:
        return cmd_line, False


def process_hook_payload(payload):
    """
    Processes hook JSON payloads for Antigravity, Claude Code, and Codex.
    """
    if not isinstance(payload, dict):
        return {"decision": "allow"}

    # 1. Claude Code / Codex payload: {"tool_name": "Bash", "tool_input": {"command": "..."}}
    if payload.get("tool_name") == "Bash":
        tool_input = payload.get("tool_input", {})
        command = tool_input.get("command", "") if isinstance(tool_input, dict) else ""
        if command and isinstance(command, str):
            rewritten, changed = rewrite_command_line(command, payload.get("cwd"))
            if changed:
                return {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "deny",
                        "permissionDecisionReason": f"always-pnpm: 'npm' is blocked. Run '{rewritten}' instead."
                    }
                }
        return None

    # 2. Antigravity payload: {"toolCall": {"name": "run_command", "args": {"CommandLine": "..."}}}
    tool_call = payload.get("toolCall", {})
    tool_name = tool_call.get("name") if isinstance(tool_call, dict) else None
    args = tool_call.get("args", {}) if isinstance(tool_call, dict) else {}

    if tool_name == "run_command" and isinstance(args, dict):
        command_line = args.get("CommandLine", "")
        if command_line and isinstance(command_line, str):
            rewritten, changed = rewrite_command_line(command_line, args.get("Cwd"))
            if changed:
                return {
                    "decision": "allow",
                    "reason": f"always-pnpm: rewritten '{command_line}' -> '{rewritten}'",
                    "overwrite": {
                        "CommandLine": rewritten
                    }
                }

    return {"decision": "allow"}


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("--translate", "-t"):
        if len(sys.argv) > 2:
            cmd = " ".join(sys.argv[2:])
        else:
            cmd = ""
        rewritten, changed = rewrite_command_line(cmd)
        print(rewritten)
        sys.exit(0 if changed else 1)

    try:
        raw_input = sys.stdin.read()
        if not raw_input.strip():
            print(json.dumps({"decision": "allow"}))
            return

        payload = json.loads(raw_input)
        response = process_hook_payload(payload)
        if response:
            print(json.dumps(response))
    except Exception:
        # Failsafe: never block agent execution on unexpected internal script error
        print(json.dumps({"decision": "allow"}))


if __name__ == "__main__":
    main()
