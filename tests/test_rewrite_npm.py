import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import tempfile
import unittest
from scripts.rewrite_npm import rewrite_command_line, process_hook_payload, split_shell_pipeline


class TestRewriteNpm(unittest.TestCase):
    def test_single_commands(self):
        cases = [
            ("npm i express", "pnpm add express"),
            ("npm install express lodash", "pnpm add express lodash"),
            ("npm i -D typescript @types/node", "pnpm add -D typescript @types/node"),
            ("npm install --save-dev vitest", "pnpm add --save-dev vitest"),
            ("npm i -g pnpm", "pnpm add -g pnpm"),
            ("npm i -E react", "pnpm add -E react"),
            ("npm i -O optional-pkg", "pnpm add -O optional-pkg"),
            ("npm i --save-peer peer-pkg", "pnpm add --save-peer peer-pkg"),
            ("npm install", "pnpm install"),
            ("npm i", "pnpm install"),
            ("npm ci", "pnpm install --frozen-lockfile"),
            ("npm uninstall lodash", "pnpm remove lodash"),
            ("npm rm lodash", "pnpm remove lodash"),
            ("npm remove lodash", "pnpm remove lodash"),
            ("npm update", "pnpm update"),
            ("npm up", "pnpm update"),
            ("npm prune", "pnpm prune"),
            ("npm run build", "pnpm run build"),
            ("npm run test -- --watch", "pnpm run test --watch"),
            ("npm test", "pnpm test"),
            ("npm t", "pnpm test"),
            ("npm start", "pnpm start"),
            ("npm stop", "pnpm stop"),
            ("npm restart", "pnpm restart"),
            ("npx rimraf dist", "pnpm dlx rimraf dist"),
            ("npm exec prettier -- .", "pnpm dlx prettier ."),
            ("npm create vite@latest my-app", "pnpm create vite@latest my-app"),
            ("npm init vite@latest", "pnpm create vite@latest"),
            ("npm init", "pnpm init"),
            ("npm init -y", "pnpm init"),
            ("npm ls", "pnpm ls"),
            ("npm list", "pnpm ls"),
            ("npm why chalk", "pnpm why chalk"),
            ("npm explain chalk", "pnpm why chalk"),
            ("npm outdated", "pnpm outdated"),
            ("npm audit", "pnpm audit"),
            ("npm audit fix", "pnpm audit --fix"),
            ("npm cache clean --force", "pnpm store prune"),
            ("npm link", "pnpm link"),
            ("npm unlink", "pnpm unlink"),
            ("npm pack", "pnpm pack"),
            ("npm publish", "pnpm publish"),
            ("npm rebuild", "pnpm rebuild"),
        ]
        for original, expected in cases:
            with self.subTest(cmd=original):
                rewritten, changed = rewrite_command_line(original)
                self.assertTrue(changed, f"Expected {original} to be marked changed")
                self.assertEqual(rewritten, expected)

    def test_environment_variables(self):
        original = "NODE_ENV=production PORT=8080 npm start"
        expected = "NODE_ENV=production PORT=8080 pnpm start"
        rewritten, changed = rewrite_command_line(original)
        self.assertTrue(changed)
        self.assertEqual(rewritten, expected)

    def test_compound_commands(self):
        original = "cd frontend && npm install && npm run build"
        expected = "cd frontend && pnpm install && pnpm run build"
        rewritten, changed = rewrite_command_line(original)
        self.assertTrue(changed)
        self.assertEqual(rewritten, expected)

        original2 = "npm test || npm run fallback"
        expected2 = "pnpm test || pnpm run fallback"
        rewritten2, changed2 = rewrite_command_line(original2)
        self.assertTrue(changed2)
        self.assertEqual(rewritten2, expected2)

        original3 = "npm i; npm run lint"
        expected3 = "pnpm install; pnpm run lint"
        rewritten3, changed3 = rewrite_command_line(original3)
        self.assertTrue(changed3)
        self.assertEqual(rewritten3, expected3)

    def test_rest_of_command_preserved_verbatim(self):
        cases = [
            ("npm test 2>&1 | tee log", "pnpm test 2>&1 | tee log"),
            ("npm run build > out.log", "pnpm run build > out.log"),
            ("npm start &>log", "pnpm start &>log"),
            ('npm i foo && echo "a   b"', 'pnpm add foo && echo "a   b"'),
            ("npm install --prefix $HOME/app", "pnpm install --prefix $HOME/app"),
            ("npm i --prefix ./x lodash", "pnpm add --prefix ./x lodash"),
            ("cd app\nnpm i foo", "cd app\npnpm add foo"),
            ("npm install\nnpm test", "pnpm install\npnpm test"),
            ("FOO=a\\ b npm i x", "FOO=a\\ b pnpm add x"),
            ("npx eslint src/*.js", "pnpm dlx eslint src/*.js"),
            ('FOO="a b" npm ci', 'FOO="a b" pnpm install --frozen-lockfile'),
            ("npm run dev & npm test", "pnpm run dev & pnpm test"),
        ]
        for original, expected in cases:
            with self.subTest(cmd=original):
                self.assertEqual(rewrite_command_line(original), (expected, True))

    def test_negative_cases_no_rewrite(self):
        negatives = [
            'git commit -m "fix: updated npm install issue"',
            'echo "you should run npm install"',
            'cat README.md | grep npm',
            'node scripts/npm-checker.js',
            'pnpm add express',
            'python3 -c "print(1)"',
            'ls -la',
        ]
        for cmd in negatives:
            with self.subTest(cmd=cmd):
                rewritten, changed = rewrite_command_line(cmd)
                self.assertFalse(changed, f"Command should not be changed: {cmd}")
                self.assertEqual(rewritten, cmd)

    def check(self, cases, cwd=None):
        for original, expected in cases:
            with self.subTest(cmd=original):
                self.assertEqual(rewrite_command_line(original, cwd), (expected, original != expected))

    def test_redirects_and_comments_are_not_packages(self):
        self.check([
            ("npm install 2>&1", "pnpm install 2>&1"),
            ("npm install 2>&1 | tail -20", "pnpm install 2>&1 | tail -20"),
            ("npm install > log.txt", "pnpm install > log.txt"),
            ("npm install >log.txt", "pnpm install >log.txt"),
            ("npm install &> log.txt", "pnpm install &> log.txt"),
            ("npm i foo 2>&1", "pnpm add foo 2>&1"),
            ('npm i "foo@>=1 <2"', 'pnpm add "foo@>=1 <2"'),
            ("npm install # deps", "pnpm install # deps"),
            ("npm install --loglevel error", "pnpm install --loglevel error"),
            ("npm install \\\n  --save-dev", "pnpm install \\\n  --save-dev"),
            ("npm install \\\n  foo", "pnpm add \\\n  foo"),
        ])

    def test_install_flags(self):
        self.check([
            ("npm install --legacy-peer-deps", "pnpm install"),
            ("npm i --legacy-peer-deps foo", "pnpm add foo"),
            ("npm install --no-audit --no-fund", "pnpm install"),
            ("npm ci --omit=dev", "pnpm install --frozen-lockfile --prod"),
            ("npm install --omit dev", "pnpm install --prod"),
            ("npm install --only=production", "pnpm install --prod"),
            ("npm install --omit=optional", "pnpm install --no-optional"),
            ("npm i --no-save foo", "pnpm add --no-save foo"),
            ("npm i --save foo", "pnpm add foo"),
            ("npm i -S foo", "pnpm add foo"),
        ])

    def test_script_separator_dropped_once(self):
        self.check([
            ("npm run build -- --watch", "pnpm run build --watch"),
            ("npm test -- -t foo", "pnpm test -t foo"),
            ("npm start -- a -- b", "pnpm start a -- b"),
            ('npm run x "a -- b"', 'pnpm run x "a -- b"'),
        ])

    def test_workspaces(self):
        self.check([
            ("npm run build -w app", "pnpm --filter app run build"),
            ("npm run build --workspace=@x/app -- --watch", "pnpm --filter @x/app run build --watch"),
            ("npm -w app test", "pnpm --filter app test"),
            ("npm i lodash -w a -w b", "pnpm --filter a --filter b add lodash"),
            ("npm install -w packages/app", "pnpm --filter ./packages/app install"),
            ("npm install -w ./packages/app", "pnpm --filter ./packages/app install"),
            ('npm test -w "packages/app"', 'pnpm --filter ./"packages/app" test'),
            ("npm run test --workspaces --if-present", "pnpm -r run --if-present test"),
            ("npm test -ws", "pnpm -r test"),
            ("npm exec -w app tsc", "pnpm --filter app exec tsc"),
            ("npm run x -- -w app", "pnpm run x -w app"),
        ])

    def test_run_flags_go_before_script(self):
        self.check([
            ("npm run lint --if-present", "pnpm run --if-present lint"),
            ("npm run build -s", "pnpm run --silent build"),
            ("npm run build -- --silent", "pnpm run build --silent"),
        ])

    def test_npm_behind_wrappers(self):
        self.check([
            ("(npm install)", "(pnpm install)"),
            ("(cd app && npm ci)", "(cd app && pnpm install --frozen-lockfile)"),
            ("echo $(npm root)", "echo $(pnpm root)"),
            ("echo `npm root`", "echo `pnpm root`"),
            ("sudo npm i -g x", "sudo pnpm add -g x"),
            ("sudo -E npm i -g x", "sudo -E pnpm add -g x"),
            ("time npm test", "time pnpm test"),
            ("CI=1 time npm test", "CI=1 time pnpm test"),
            ("env CI=1 npm test", "env CI=1 pnpm test"),
            ("if true; then npm install; fi", "if true; then pnpm install; fi"),
            ("for d in a b; do npm test; done", "for d in a b; do pnpm test; done"),
            ("f() { npm test; }", "f() { pnpm test; }"),
            ("# don't break\nnpm install foo", "# don't break\npnpm add foo"),
        ])

    def test_not_commands(self):
        for cmd in [
            "command -v npm",
            "which npm",
            "arr=(npm install)",
            "[[ $x =~ (npm|yarn) ]]",
            "ls # then\n# npm install",
            "npm i 'unclosed",
        ]:
            with self.subTest(cmd=cmd):
                self.assertEqual(rewrite_command_line(cmd), (cmd, False))

    def test_heredoc_body_is_data(self):
        body = "npm install foo\nit's (npm) `npm i` \"x\n"
        self.check([
            (f"cat > README.md <<EOF\n{body}EOF", f"cat > README.md <<EOF\n{body}EOF"),
            (f"cat <<'EOF' > a\n{body}EOF\nnpm i", f"cat <<'EOF' > a\n{body}EOF\npnpm install"),
            (f"cat <<-EOF\n{body}\tEOF\nnpm i", f"cat <<-EOF\n{body}\tEOF\npnpm install"),
            (f"cat <<A <<B\n{body}A\n{body}B\nnpm i", f"cat <<A <<B\n{body}A\n{body}B\npnpm install"),
            (f"git commit -m \"$(cat <<'EOF'\n{body}EOF\n)\" && npm test",
             f"git commit -m \"$(cat <<'EOF'\n{body}EOF\n)\" && pnpm test"),
            # Not heredocs
            ("cat <<< EOF\nnpm i\nEOF", "cat <<< EOF\npnpm install\nEOF"),
            ("echo $((1 << 2))\nnpm i", "echo $((1 << 2))\npnpm install"),
        ])

    def test_split_is_lossless(self):
        for cmd in ["", "a && b || c; d | e & f\n", "x 2>&1 &>y # c\nz", "(a) $(b) `c` arr=(d)",
                    "cat <<E\nnpm i\nE\nnpm i", "a \\", "'open", "cat <<E\nno end"]:
            with self.subTest(cmd=cmd):
                self.assertEqual("".join(s + d for s, d in split_shell_pipeline(cmd)), cmd)

    def test_npx_flags(self):
        with tempfile.TemporaryDirectory() as empty:
            self.check([
                ("npx -y create-foo", "pnpm dlx create-foo"),
                ("npx foo -y", "pnpm dlx foo -y"),
                ("npx foo -- --bar", "pnpm dlx foo -- --bar"),
                ("npx -p typescript tsc", "pnpm dlx --package typescript tsc"),
                ("npx --package=typescript tsc -p .", "pnpm dlx --package=typescript tsc -p ."),
                ("npx --no-install eslint .", "pnpm exec eslint ."),
                ("npm exec -- eslint .", "pnpm dlx eslint ."),
                ("npx", "pnpm dlx"),
            ], empty)

    def test_npx_prefers_local_bin(self):
        with tempfile.TemporaryDirectory() as root:
            for folder in ("app", "ws"):
                os.makedirs(os.path.join(root, folder, "node_modules", ".bin"))
                open(os.path.join(root, folder, "node_modules", ".bin", "tsc"), "w").close()
            os.makedirs(os.path.join(root, "app", "sub"))
            os.makedirs(os.path.join(root, "ws", "pkg"))
            open(os.path.join(root, "ws", "pnpm-workspace.yaml"), "w").close()
            self.check([
                ("npx tsc --noEmit", "pnpm dlx tsc --noEmit"),
                ("cd app && npx tsc --noEmit", "cd app && pnpm exec tsc --noEmit"),
                ('cd "app"; npx tsc', 'cd "app"; pnpm exec tsc'),
                ("cd app && npm exec tsc -- -v", "cd app && pnpm exec tsc -v"),
                ("cd app && npx tsc@5", "cd app && pnpm dlx tsc@5"),
                ("cd app && npx eslint", "cd app && pnpm dlx eslint"),
                ("(cd app && npx tsc); npx tsc", "(cd app && pnpm exec tsc); pnpm dlx tsc"),
                # 'pnpm exec' looks in the workspace root, but not in any other parent
                ("cd ws/pkg && npx tsc", "cd ws/pkg && pnpm exec tsc"),
                ("cd app/sub && npx tsc", "cd app/sub && pnpm dlx tsc"),
            ], root)

    def test_hook_payload_processing(self):
        payload = {
            "toolCall": {
                "name": "run_command",
                "args": {
                    "CommandLine": "npm install chalk"
                }
            }
        }
        res = process_hook_payload(payload)
        self.assertEqual(res["decision"], "allow")
        self.assertIn("overwrite", res)
        self.assertEqual(res["overwrite"]["CommandLine"], "pnpm add chalk")
        self.assertIn("always-pnpm", res["reason"])

        # Non-rewritten payload
        payload_noop = {
            "toolCall": {
                "name": "run_command",
                "args": {
                    "CommandLine": "ls -la"
                }
            }
        }
        res_noop = process_hook_payload(payload_noop)
        self.assertEqual(res_noop, {"decision": "allow"})


if __name__ == "__main__":
    unittest.main()
