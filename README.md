# testgen

An agentic CLI that scans a codebase, plans which files need tests, generates
tests with language-specific agents, runs them against your local toolchain,
and adapts the plan when something unexpected happens (a real bug found, a
broken toolchain, etc.).

**v1 scope:** Python + JavaScript/TypeScript only, sequential execution, no
sandbox/Docker provisioning — it shells out to whatever `pytest` / `npx jest`
is already on your PATH.

## How it works

A single [LangGraph](https://github.com/langchain-ai/langgraph) state machine:

```
Detector → Planner → [confirm?] → Dispatch → Specialist (Python/JS) → Execute → Critic
                                      ^                                            │
                                      └──────────────── continue ──────────────────┤
                                                                                    │
                              Planner ◄──────────────────── replan ─────────────────┤
                                                                                    │
                                                                                   done
```

- **Detector** scans the repo for Python/JS source files and existing test
  coverage (pytest/unittest, jest/vitest/mocha).
- **Planner** turns that into an ordered task list (an LLM call), prioritizing
  zero-coverage files. You're asked to confirm the plan before it runs.
- **Dispatch** hands each task to the right **Specialist** (`PythonTestAgent`
  or `JSTestAgent`), which writes a test file into the output directory.
- **Execute** runs the generated test against your real toolchain.
- **Critic** (an LLM call) classifies the result as expected, an isolated bug
  in that file, or a systemic issue that should change the remaining plan —
  in which case it loops back to the Planner instead of continuing blind.

## Install & Usage

Every `vX.Y.Z` tag has a standalone binary. No Python install required on the machine running it.

**Linux**

```bash
curl -LO https://github.com/mihirkadam19/agentic-tester/releases/latest/download/testgen-linux
chmod +x testgen-linux
export ANTHROPIC_API_KEY=sk-ant-...
./testgen-linux run <path-to-repo> [--output-dir/-o testgen]
```

**macOS**

```bash
curl -LO https://github.com/mihirkadam19/agentic-tester/releases/latest/download/testgen-macos
chmod +x testgen-macos
xattr -d com.apple.quarantine testgen-macos   # unsigned binary; clears the Gatekeeper block
export ANTHROPIC_API_KEY=sk-ant-...
./testgen-macos run <path-to-repo> [--output-dir/-o testgen]
```

**Windows (PowerShell)**

```powershell
Invoke-WebRequest -Uri https://github.com/mihirkadam19/agentic-tester/releases/latest/download/testgen-windows.exe -OutFile testgen-windows.exe
$env:ANTHROPIC_API_KEY = "sk-ant-..."
.\testgen-windows.exe run <path-to-repo> --output-dir testgen
```
(Unsigned binary — if SmartScreen warns, click "More info" → "Run anyway".)

Generated tests are written into `<repo>/<output_dir>/`, mirroring the source
tree (e.g. `src/utils/foo.py` → `testgen/src/utils/test_foo.py`) rather than
sitting next to the source file.

You'll see a coverage table, a plan preview, a y/n confirmation prompt, and a
final summary of how many files passed, need review (possible real bugs),
were blocked, or were skipped due to a broken toolchain.


## Building from source (contributors)

```bash
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"   # Windows
# .venv/bin/pip install -e ".[dev]"     # macOS/Linux

.venv/Scripts/python -m PyInstaller --name testgen --onefile --paths . app/cli.py
```

Produces `dist/testgen.exe` (or `dist/testgen` on macOS/Linux) — this is what
`release.yml` does automatically per-platform on every tagged release.

## Project layout

```
app/
  agents/        # BaseAgent + Planner, Critic, PythonTestAgent, JSTestAgent
  tools/
    detector/    # Python/JS coverage & framework detection
    execute/     # pytest / jest runners
  graph/         # LangGraph wiring: dispatch, routing, build
  cli.py
```

## Non-goals (this pass)

- No Java/C# specialists
- No parallel/fan-out execution
- No Docker or environment provisioning — your toolchain must already work
- No VS Code extension or web dashboard — CLI (and its release binaries) only

## License

MIT — see [LICENSE](LICENSE).