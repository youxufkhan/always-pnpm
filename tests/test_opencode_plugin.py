import json
import unittest
import os
import tempfile
import subprocess
import shutil


class TestOpenCodePlugin(unittest.TestCase):
    def test_plugin_file_exists_and_valid_syntax(self):
        plugin_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "plugins", "opencode", "always-pnpm.js"))
        self.assertTrue(os.path.exists(plugin_path), "Plugin file must exist")

        # If node is installed, verify JS syntax
        if shutil.which("node"):
            proc = subprocess.run(["node", "--check", plugin_path], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, f"Syntax error in plugin: {proc.stderr}")

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_plugin_rewrites_command_in_project_directory(self):
        plugin_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "plugins", "opencode", "always-pnpm.js"))
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "node_modules", ".bin"))
            open(os.path.join(root, "node_modules", ".bin", "tsc"), "w").close()
            # .mjs copy: the repo has no package.json, so older node versions would load .js as CommonJS
            module = os.path.join(root, "plugin.mjs")
            shutil.copy(plugin_path, module)
            script = """
                const [module, directory] = process.argv.slice(1);
                const plugin = (await import(module)).default;
                const out = { id: plugin.id, v1: [], v2: [] };
                const v1 = (await plugin.server({ directory }))["tool.execute.before"];
                let v2;
                await plugin.setup({
                  location: { directory },
                  tool: { hook: async (name, fn) => { if (name === "execute.before") v2 = fn; } },
                });
                for (const command of ["npx tsc", "npm i foo", "git status"]) {
                  const args = { command, timeout: 5 };
                  await v1({ tool: "bash" }, { args });
                  out.v1.push(args);  // V1 runs its own reference, so it must change in place
                  const event = { tool: "shell", input: Object.freeze({ command, timeout: 5 }) };
                  await v2(event);
                  out.v2.push(event.input);
                }
                const other = { tool: "read", input: { command: "npm i" } };
                await v2(other);
                out.other = other.input.command;
                console.log(JSON.stringify(out));
            """
            env = {**os.environ, "ALWAYS_PNPM_SCRIPT": os.path.join(os.path.dirname(plugin_path), "..", "..", "scripts", "rewrite_npm.py")}
            proc = subprocess.run(["node", "--input-type=module", "-e", script, module, root],
                                  capture_output=True, text=True, env=env)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            expected = [{"command": c, "timeout": 5} for c in ("pnpm exec tsc", "pnpm add foo", "git status")]
            self.assertEqual(json.loads(proc.stdout),
                             {"id": "always-pnpm", "v1": expected, "v2": expected, "other": "npm i"})


if __name__ == "__main__":
    unittest.main()
