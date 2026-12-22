import { execFileSync } from "node:child_process";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

// install.sh substitutes the installed rewrite_npm.py path; unsubstituted means we're running from the repo.
const INSTALLED = "__ALWAYS_PNPM_SCRIPT__";
const REWRITER_PATH = process.env.ALWAYS_PNPM_SCRIPT ||
  (INSTALLED.startsWith("__") ? fileURLToPath(new URL("../../scripts/rewrite_npm.py", import.meta.url)) : INSTALLED);

const SHELL_TOOLS = ["bash", "shell", "execute"];

// Returns the tool arguments with npm/npx rewritten, or the same object when there is nothing to do.
function rewriteArgs(tool, args, directory) {
  const cmd = args?.command;
  if (!SHELL_TOOLS.includes(tool) || typeof cmd !== "string" || !/np[mx]/.test(cmd)) return args;
  try {
    const rewritten = execFileSync(
      "python3",
      [REWRITER_PATH, "--translate", cmd],
      { encoding: "utf8", timeout: 3000, cwd: resolve(directory || ".", args.workdir || "") }
    ).trim();
    return rewritten ? { ...args, command: rewritten } : args;
  } catch (err) {
    // Exit 1 = nothing to rewrite. Anything else: fail open, but say so.
    if (err.status !== 1) console.error(`always-pnpm: rewriter failed (${REWRITER_PATH}): ${err.message}`);
    return args;
  }
}

export default {
  id: "always-pnpm",
  // OpenCode V2
  async setup(ctx) {
    await ctx.tool.hook("execute.before", (event) => {
      event.input = rewriteArgs(event.tool, event.input, ctx.location.directory);
    });
  },
  // OpenCode V1 (1.18.29 or newer)
  async server({ directory }) {
    return {
      "tool.execute.before": async (input, output) => {
        // V1 keeps its own reference to args, so change it in place.
        if (output.args) Object.assign(output.args, rewriteArgs(input.tool, output.args, directory));
      },
    };
  },
};
