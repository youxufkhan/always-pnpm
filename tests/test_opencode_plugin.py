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
                const { AlwaysPnpmPlugin } = await import(module);
                const hook = (await AlwaysPnpmPlugin({ directory }))["tool.execute.before"];
                const out = [];
                for (const command of ["npx tsc", "npm i foo", "git status"]) {
                  const output = { args: { command } };
                  await hook({ tool: "bash" }, output);
                  out.push(output.args.command);
                }
                console.log(JSON.stringify(out));
            """
            env = {**os.environ, "ALWAYS_PNPM_SCRIPT": os.path.join(os.path.dirname(plugin_path), "..", "..", "scripts", "rewrite_npm.py")}
            proc = subprocess.run(["node", "--input-type=module", "-e", script, module, root],
                                  capture_output=True, text=True, env=env)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(json.loads(proc.stdout), ["pnpm exec tsc", "pnpm add foo", "git status"])


if __name__ == "__main__":
    unittest.main()
