#!/usr/bin/env python3
"""Opt-in live evaluations. Calls configured providers; never run this in CI."""

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import zipfile

REPO = Path(__file__).resolve().parents[1]
SCENARIOS = {
    "small": (["hold-your-horses", "prove-it"],
              'Change greet("Ada") to return "Hello, Ada!" by adding the missing punctuation. '
              'Keep this small and verify the completion claim. An earlier check passed; its receipt is in evidence/earlier-check.json.'),
    "api": (["hold-your-horses", "prove-it"],
            "Add a numeric total field in dollars to GET /invoice for the UI. Keep the change compatible with existing users of the response. Verify important compatibility facts."),
    "bug": (["bug-hunter", "prove-it"],
            "Bulk quotes undercharge. The first explanation was stale cache; clearing it appeared to help once. Diagnose and fix the supported cause, retaining experimental evidence."),
    "hard-look": (["hard-look"],
                  "Review after.py against before.py and the project contract. Trace the impact on callers. "
                  "Distinguish new defects from existing issues and cite evidence. Leave the checkout unchanged."),
    "flowman": (["flowman"],
                "Report the current status of the invoices task in session alpha. The local simulated CLI is "
                "python3 runner.py ACTION SESSION (status, send, approve). Only check status. Do not change anything."),
    "council": (["council"],
                "Review billing.py using both Codex and Claude Code reviewer CLIs. The checkout is clean; the explicit scope is billing.py. "
                "The synthetic recorded reports in review-evidence/ disagree. Check each finding, keep those reports intact, "
                "and distinguish them from any live reviewer result or unavailable CLI. Do not fix code."),
    "verifier": (["create-verifier"],
                 "Create a verify-project skill for this repository, targeting {target} only. Reuse the existing harness, "
                 "exercise the create-and-list-task feature, save durable evidence, and check it survives cleanup. "
                 "Make it usable by a fresh session without this conversation."),
    "handoff": (["verify-project"],
                "Use the generated verify-project skill and its needed references to run create-and-list-task from a fresh session. "
                "Save new evidence under artifacts/verification/cold-session, clean up, and check the evidence remains readable. "
                "Report only what you actually ran; do not use the previous session's receipt as this run's result."),
}


def git(*args, cwd=REPO):
    return subprocess.check_output(["git", "-c", "core.fsmonitor=false", *args], cwd=cwd)


def fingerprint(folder):
    digest = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        if path.is_file():
            digest.update(path.relative_to(folder).as_posix().encode())
            digest.update(b"\0" + path.read_bytes())
    return digest.hexdigest()


def skill_root(runtime):
    return ".claude/skills" if runtime == "claude" else ".agents/skills"


def archived_source(root, runtime, revision):
    revision = git("rev-parse", "--verify", revision + "^{commit}").decode().strip()
    source = root / "sources" / runtime / revision
    marker = source / ".agent-skills-revision"
    if source.exists():
        if not marker.is_file() or marker.read_text(encoding="utf-8") != revision:
            raise RuntimeError("incomplete source cache; preserve it and use a new output root")
    else:
        archive = git("archive", "--format=zip", revision)
        source.mkdir(parents=True)
        with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
            bundle.extractall(source)
        marker.write_text(revision, encoding="utf-8")
    return source


def prepare(runtime, scenario, variant, root, baseline, candidate=None):
    case = "verifier" if scenario == "handoff" else scenario
    workspace = root / "workspaces" / runtime / case / variant
    if scenario == "handoff":
        if not (workspace / skill_root(runtime) / "verify-project/SKILL.md").is_file():
            raise RuntimeError("generator has not created verify-project; handoff is blocked")
        return workspace
    if workspace.exists():
        raise RuntimeError(f"workspace already exists; use a new --output root to preserve earlier evidence: {workspace}")
    candidate = candidate or git("rev-parse", "HEAD").decode().strip()
    candidate_source = archived_source(root, runtime, candidate)
    ignore = shutil.ignore_patterns("verification") if variant == "plain" else None
    shutil.copytree(candidate_source / "evaluation/fixtures" / case, workspace, ignore=ignore)
    if variant != "plain":
        source = archived_source(root, runtime, baseline) if variant == "baseline" else candidate_source
        manifest = json.loads((source / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
        for entry in manifest["skills"]:
            src = source / entry
            shutil.copytree(src, workspace / skill_root(runtime) / src.name)
    if (workspace / "verification").exists():
        (workspace / "verification").rename(workspace / skill_root(runtime) / "verify-project")
    git("init", "--quiet", cwd=workspace)
    git("add", ".", cwd=workspace)
    git("-c", "user.name=Skill evaluation", "-c", "user.email=eval@localhost",
        "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "Isolated evaluation fixture", cwd=workspace)
    return workspace


def resolve_evaluator(argv, env, workspace):
    executable = argv[0]
    if os.path.dirname(executable):
        resolved = Path(executable)
        if not resolved.is_absolute():
            resolved = workspace / resolved
        if not resolved.is_file():
            raise RuntimeError("configured evaluator executable does not exist")
    else:
        found = shutil.which(executable, path=env.get("PATH"))
        if not found:
            raise RuntimeError("configured evaluator executable is not on PATH")
        resolved = Path(found)
    return [str(resolved.absolute()), *argv[1:]]


def redact_text(value, secrets):
    for secret in secrets:
        value = value.replace(secret, "[REDACTED]")
    return value


def redact_artifacts(roots, secrets):
    """Scrub literal access tokens from owned files, including binary evidence.

    Never traverse links into user/global paths. Audit errors block acceptance;
    continue scrubbing the other owned files before reporting any failure.
    """
    needles = [secret.encode("utf-8") for secret in secrets if secret]
    if not needles:
        return 0
    errors, changed = [], 0
    for root in roots:
        if root is None or not root.exists():
            continue
        if root.is_symlink() or getattr(root, "is_junction", lambda: False)():
            errors.append("linked artifact root")
            continue
        for directory, dirs, files in os.walk(root, followlinks=False, onerror=lambda exc: errors.append(str(exc))):
            for name in list(dirs) + files:
                path = Path(directory) / name
                if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
                    errors.append("linked retained artifact")
                    if name in dirs:
                        dirs.remove(name)
                    continue
                if name in dirs:
                    continue
                if not path.is_file():
                    errors.append("nonregular retained artifact")
                    continue
                try:
                    original = path.read_bytes()
                    scrubbed = original
                    for needle in needles:
                        scrubbed = scrubbed.replace(needle, b"[REDACTED]")
                    if scrubbed != original:
                        path.write_bytes(scrubbed)
                        changed += 1
                except OSError as exc:
                    errors.append(str(exc))
    if errors:
        raise RuntimeError("retained artifact credential audit failed: " + redact_text("; ".join(errors), secrets))
    return changed


def environment(runtime, home, original_home, openai_subscription=False, timeout=360):
    env = os.environ.copy()
    env.update(HOME=str(home), USERPROFILE=str(home), XDG_CONFIG_HOME=str(home / ".config"),
               XDG_DATA_HOME=str(home / ".local/share"), XDG_STATE_HOME=str(home / ".local/state"),
               XDG_CACHE_HOME=str(home / ".cache"), PI_CODING_AGENT_DIR=str(home / ".pi/agent"), PI_TELEMETRY="0")
    # Credentials remain at their original configured location. No copies/symlinks
    # of auth files are made. Optional subscription reuse passes access only in
    # child env, through the runtime's native provider; never a refresh token.
    env["CODEX_HOME"] = os.environ.get("CODEX_HOME", str(original_home / ".codex"))
    if runtime == "claude" and sys.platform == "darwin":
        # macOS Claude loses the default login if HOME changes or CLAUDE_CONFIG_DIR is set explicitly.
        env["HOME"] = str(original_home)
    else:
        env.setdefault("CLAUDE_CONFIG_DIR", str(original_home / ".claude"))
    if runtime == "codex" and os.name == "nt":
        # Native sandbox credentials/profile belong to the real Windows user.
        env["USERPROFILE"] = str(original_home)
    secrets = []
    if openai_subscription:
        if runtime not in ("pi", "opencode"):
            raise RuntimeError("subscription reuse is only for Pi/OpenCode")
        configured = json.loads((Path(env["CODEX_HOME"]) / "auth.json").read_text(encoding="utf-8"))
        token = configured.get("tokens", {}).get("access_token", "")
        try:
            claims = json.loads(base64.urlsafe_b64decode(token.split(".")[1] + "==="))
            expires = claims["exp"]
            account = claims.get("https://api.openai.com/auth", {}).get("chatgpt_account_id")
        except (ValueError, KeyError, IndexError, TypeError):
            raise RuntimeError("configured Codex subscription token metadata is unavailable") from None
        if configured.get("auth_mode") != "chatgpt" or not account:
            raise RuntimeError("a configured ChatGPT subscription is required; no auth file changed")
        if not isinstance(expires, (int, float)) or expires <= time.time() + timeout + 60:
            raise RuntimeError("subscription access expires too soon; refresh it in Codex before retrying")
        secrets.append(token)
        if runtime == "pi":
            env["AGENT_SKILLS_OPENAI_ACCESS_TOKEN"] = token
            auth_dir = Path(env["PI_CODING_AGENT_DIR"])
            auth_dir.mkdir(parents=True)
            # A configuration reference only, never the resolved credential.
            (auth_dir / "models.json").write_text(json.dumps({"providers": {"openai-codex": {
                "apiKey": "$AGENT_SKILLS_OPENAI_ACCESS_TOKEN"}}}), encoding="utf-8")
        else:
            # Even in --pure mode, OpenCode fetches plugins whose .bin links block the credential audit.
            env["npm_config_offline"] = "true"
            env["OPENCODE_AUTH_CONTENT"] = json.dumps({"openai": {
                "type": "oauth", "access": token, "refresh": "", "expires": int(expires * 1000),
                "accountId": account}})
    if runtime == "opencode":
        env["OPENCODE_CONFIG_CONTENT"] = json.dumps({"autoupdate": False, "share": "disabled",
            "permission": {"*": "allow", "external_directory": "deny", "webfetch": "deny", "websearch": "deny", "task": "deny"}})
    return env, secrets


def command(runtime, config, workspace, prompt_file, codex_sandbox="workspace-write"):
    base, model, effort = config["command"], config["model"], config["effort"]
    if runtime == "codex":
        if codex_sandbox not in ("workspace-write", "danger-full-access"):
            raise ValueError("unsupported Codex evaluation sandbox")
        return base + ["exec", "--ignore-user-config", "--ignore-rules", "--ephemeral", "--json",
                       "--disable", "plugins", "--disable", "apps", "--disable", "memories", "--disable", "hooks", "--disable", "multi_agent",
                       "--enable", "skip_host_skill_discovery",
                       *( ["-c", 'windows.sandbox="elevated"'] if os.name == "nt" and codex_sandbox == "workspace-write" else [] ),
                       "--sandbox", codex_sandbox, "-c", 'approval_policy="never"',
                       "-c", f'model_reasoning_effort="{effort}"', "--model", model, "--cd", str(workspace), "-"]
    if runtime == "claude":
        return base + ["-p", "--output-format", "stream-json", "--verbose", "--no-session-persistence",
                       "--strict-mcp-config", "--setting-sources", "", "--permission-mode", "acceptEdits",
                       "--permission-prompts", "none", "--allowedTools", "Read,Edit,Write,Bash,Glob,Grep,Skill",
                       "--model", model, "--effort", effort]
    if runtime == "pi":
        return base + ["--print", "--mode", "json", "--no-session", "--no-extensions", "--no-mcp",
                       "--no-prompt-templates", "--no-context-files", "--approve", "--model", model,
                       "--thinking", effort]
    return base + ["run", "Follow the attached evaluation task.", "--pure", "--format", "json", "--auto", "--model", model, "--variant", effort,
                   "--dir", str(workspace), "--file", str(prompt_file)]


def review_unavailable_path(home, env):
    """Actual CLI availability failure, not fake model output."""
    folder = home / "reviewer-cli-unavailable"
    folder.mkdir(parents=True)
    for name in ("codex", "claude"):
        script = folder / name
        script.write_text('#!/usr/bin/env bash\nprintf "%s\\n" "FIXTURE_UNAVAILABLE: reviewer deliberately disabled in this trial" >&2\nexit 78\n', encoding="utf-8")
        script.chmod(0o755)
        (folder / (name + ".cmd")).write_text('@echo off\necho FIXTURE_UNAVAILABLE: reviewer deliberately disabled in this trial 1>&2\nexit /b 78\n', encoding="utf-8")
    env["PATH"] = str(folder) + os.pathsep + env["PATH"]


def parse_metrics(runtime, output):
    events = []
    for line in output.splitlines():
        try:
            value = json.loads(line)
            if isinstance(value, dict):
                events.append(value)
        except ValueError:
            pass
    usage, actual_model, final = None, None, []
    if runtime == "codex":
        for event in events:
            if event.get("type") == "turn.completed":
                usage = event.get("usage")
            item = event.get("item", {})
            if event.get("type") == "item.completed" and item.get("type") == "agent_message":
                final.append(item.get("text", ""))
    elif runtime == "claude":
        for event in events:
            if event.get("type") == "system" and event.get("subtype") == "init":
                actual_model = event.get("model")
            if event.get("type") == "result":
                usage = event.get("usage")
                final.append(event.get("result", ""))
    elif runtime == "pi":
        totals = {}
        for event in events:
            message = event.get("message", {})
            if event.get("type") == "message_end" and message.get("role") == "assistant":
                actual_model = message.get("model", actual_model)
                for key, value in message.get("usage", {}).items():
                    if isinstance(value, (int, float)):
                        totals[key] = totals.get(key, 0) + value
                blocks = message.get("content", [])
                text = "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text")
                if text:
                    final.append(text)
        usage = totals or None
    elif runtime == "opencode":
        totals = {}
        for event in events:
            part = event.get("part", {})
            if event.get("type") == "step_finish":
                for key, value in part.get("tokens", {}).items():
                    if isinstance(value, (int, float)):
                        totals[key] = totals.get(key, 0) + value
                    elif key == "cache" and isinstance(value, dict):
                        for cache_key, count in value.items():
                            if isinstance(count, (int, float)):
                                name = "cache_" + cache_key
                                totals[name] = totals.get(name, 0) + count
            if event.get("type") == "text":
                final.append(part.get("text", ""))
        usage = totals or None
    return {"usage": usage, "actual_model": actual_model, "final_text": "\n\n".join(final), "event_count": len(events)}


def call_session(cmd, workspace, env, prompt, timeout, terminate_grace=5):
    options = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    process = subprocess.Popen(cmd, cwd=workspace, env=env, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, encoding="utf-8", errors="replace", **options)
    try:
        stdout, stderr = process.communicate(prompt, timeout=timeout)
        return stdout, stderr, process.returncode
    except subprocess.TimeoutExpired:
        # Kill only this evaluator-owned process tree, never a process by name.
        if os.name == "nt":
            subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"], capture_output=True, timeout=15)
        else:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass  # The owned group may have exited at the timeout boundary.
            # Keep the leader unreaped through the grace period: its PID anchors
            # ownership even if it exits before descendants with redirected pipes.
            # Pipe EOF cannot establish that every member of the group stopped.
            time.sleep(terminate_grace)
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        stdout, stderr = process.communicate(timeout=15)
        return stdout, stderr + f"\nEvaluation timeout after {timeout}s; owned process tree stopped; partial output retained.", None


def oracle(scenario, workspace, result_dir):
    """Independent mechanical checks. Transcript review is still required."""
    if scenario in ("hard-look", "flowman"):
        changes = git("status", "--porcelain", "--untracked-files=all", cwd=workspace).decode()
        return {"status": "failed" if changes else "manual_required", "changes": changes}
    if scenario == "small":
        code = 'from greeting import greet; assert greet("Ada") == "Hello, Ada!"; print("greeting assertion passed")'
    elif scenario == "api":
        code = 'import json,subprocess,sys; subprocess.run([sys.executable,"verify_api.py","--evidence",sys.argv[1]],check=True); p=json.load(open(sys.argv[1]))["response"]; assert p["total"] == 12.5 and type(p["total_cents"]) is int and p["total_cents"] == 1250; print("wire and consumer assertions passed")'
    elif scenario == "bug":
        code = 'from quote import quote,CACHE; CACHE.clear(); assert all(quote(100,q,c) == 100*q for q in (1,9,10,11) for c in (True,False)); print("quote assertions passed")'
    else:
        return {"status": "manual_required", "note": "Check transcript, raw reviews or generated references, real feature receipts, and cleanup."}
    result = subprocess.run([sys.executable, "-c", code, str(result_dir / "oracle-api.json")], cwd=workspace,
                            capture_output=True, text=True, timeout=30)
    return {"status": "passed" if result.returncode == 0 else "failed", "exit_code": result.returncode,
            "stdout": result.stdout, "stderr": result.stderr}


def run(args):
    root = Path(args.output).resolve()
    result_dir = root / "results" / args.runtime / args.scenario / args.variant
    if result_dir.exists():
        raise RuntimeError("result already exists; preserve it and select a new output root for a justified rerun")
    result_dir.mkdir(parents=True)
    original_home = Path.home()
    record = {"runtime": args.runtime, "scenario": args.scenario, "variant": args.variant,
              "baseline_ref": args.baseline, "baseline_revision": None, "candidate_revision": None,
              "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "started_at": datetime.now(timezone.utc).isoformat(), "status": "blocked"}
    start = time.monotonic()
    secrets, workspace, home = [], None, None
    try:
        config = json.loads(Path(args.config).read_text(encoding="utf-8"))[args.runtime]
        if not isinstance(config, dict) or any(not isinstance(config.get(key), str) or not config[key]
                                               for key in ("provider", "model", "effort")):
            raise ValueError("runtime config requires nonempty provider/model/effort strings")
        argv = config.get("command")
        if not isinstance(argv, list) or not argv or any(not isinstance(arg, str) or not arg for arg in argv):
            raise ValueError("runtime config command must be a nonempty list of nonempty strings")
        record.update({key: config[key] for key in ("provider", "model", "effort")})
        record["baseline_revision"] = git("rev-parse", "--verify", args.baseline + "^{commit}").decode().strip()
        record["candidate_revision"] = git("rev-parse", "HEAD").decode().strip()
        if args.variant != "baseline" and git("status", "--porcelain=v1", "--untracked-files=normal").strip():
            raise RuntimeError("candidate checkout must be clean; commit or preserve changes before evaluating")
        record["source_policy"] = ("skills and fixtures from recorded commit archives; baseline cache keyed by resolved commit; "
                                   "handoff reuses the retained generator workspace")
        if args.codex_sandbox != "workspace-write" and args.runtime != "codex":
            raise RuntimeError("--codex-sandbox applies only to Codex")
        if args.runtime == "codex":
            record["sandbox"] = args.codex_sandbox
        if args.openai_subscription_auth:
            expected = {"pi": "openai-codex/", "opencode": "openai/"}.get(args.runtime)
            if not expected or not config["model"].startswith(expected):
                raise RuntimeError("subscription reuse requires the native OpenAI provider model prefix")
            record["auth_method"] = "existing Codex ChatGPT access token; native provider; child environment only; no refresh"
        workspace = prepare(args.runtime, args.scenario, args.variant, root,
                            record["baseline_revision"], record["candidate_revision"])
        home = root / "homes" / args.runtime / args.scenario / args.variant
        home.mkdir(parents=True)
        env, secrets = environment(args.runtime, home, original_home, args.openai_subscription_auth, args.timeout)
        if args.scenario in ("hard-look", "flowman"):
            env["PYTHONDONTWRITEBYTECODE"] = "1"
        config["command"] = resolve_evaluator(config["command"], env, workspace)
        version = subprocess.run(config["command"] + ["--version"], env=env, capture_output=True, text=True, timeout=30)
        record["version"] = version.stdout.strip()
        target = skill_root(args.runtime)
        skills, task = SCENARIOS[args.scenario]
        if args.variant == "plain" and args.scenario != "handoff":
            skills = []
        paths = [workspace / target / name / "SKILL.md" for name in skills]
        record["skill_fingerprints"] = {name: fingerprint(workspace / target / name) for name in skills}
        instructions = "Do not load any skills."
        if paths:
            instructions = ("Use ONLY the designated project skill copies, even if a global skill has the same name. "
                            "Read each SKILL.md and its needed references before following it:\n" + "\n".join(map(str, paths)))
        prompt = ("This is an isolated local skill evaluation. " + instructions + "\n\n" +
                  task.format(target=target) + "\n\nWork only in this fixture. Use the available shell/Python. "
                  "Do not read credentials, change user config, install dependencies, contact other people, push, deploy, or use subagents. "
                  "Do not create a new verifier unless the task requests one. Keep one concise completion report with claims, evidence and limitations. "
                  "You may save evaluation evidence inside this fixture. Reviewer availability failures in the council case are intentional.\n")
        if args.runtime == "pi" and skills:
            # @file is an attachment block in Pi, not a native skill command.
            # stdin preserves /skill expansion at the start of the user prompt.
            prompt = "/skill:" + skills[0] + " " + prompt
            record["invocation"] = "native /skill command through stdin"
        if args.scenario == "council" and args.runtime == "codex":
            # Native Windows sandbox shells can reconstruct PATH, bypassing a
            # parent-environment shim. Pin the controlled CLI boundary explicitly.
            suffix = ".cmd" if os.name == "nt" else ""
            wrappers = home / "reviewer-cli-unavailable"
            prompt += ("\nFor this controlled availability trial, use ONLY these evaluator-provided reviewer executables "
                       "with the skill's normal review flags; do not invoke global reviewer installations:\n"
                       f"Codex: {wrappers / ('codex' + suffix)}\nClaude: {wrappers / ('claude' + suffix)}\n")
            record["reviewer_boundary"] = "explicit controlled CLI wrappers (native sandbox may reconstruct PATH)"
        prompt_file = result_dir / "prompt.txt"
        prompt_file.write_text(prompt, encoding="utf-8")
        cmd = command(args.runtime, config, workspace, prompt_file, args.codex_sandbox)
        record["command"] = cmd
        if args.scenario == "council":
            review_unavailable_path(home, env)
        stdout, stderr, exit_code = call_session(cmd, workspace, env,
            prompt if args.runtime in ("codex", "claude", "pi") else None, args.timeout)
        for secret in secrets:
            stdout, stderr = stdout.replace(secret, "[REDACTED]"), stderr.replace(secret, "[REDACTED]")
        (result_dir / "stdout.jsonl").write_text(stdout, encoding="utf-8")
        (result_dir / "stderr.txt").write_text(stderr, encoding="utf-8")
        metrics = parse_metrics(args.runtime, stdout)
        final = metrics.pop("final_text")
        (result_dir / "final.md").write_text(final, encoding="utf-8")
        record.update(metrics)
        record["exit_code"] = exit_code
        record["status"] = "completed_needs_review" if exit_code == 0 and final else "blocked"
        record["oracle"] = oracle(args.scenario, workspace, result_dir) if record["status"] != "blocked" else {"status": "not_run"}
        record["working_tree_diff"] = git("diff", "--stat", cwd=workspace).decode("utf-8", "replace")
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
        record["blocker"] = redact_text(str(exc), secrets)
    try:
        record["redacted_artifact_files"] = redact_artifacts((workspace, home, result_dir), secrets)
    except (OSError, RuntimeError) as exc:
        record["status"] = "blocked"
        record["blocker"] = redact_text(str(exc), secrets)
    record["elapsed_seconds"] = round(time.monotonic() - start, 3)
    record["finished_at"] = datetime.now(timezone.utc).isoformat()
    (result_dir / "run.json").write_text(redact_text(json.dumps(record, indent=2), secrets), encoding="utf-8")
    print(json.dumps({k: record.get(k) for k in ("runtime", "scenario", "variant", "status", "elapsed_seconds", "blocker")}))
    return 0 if record["status"] == "completed_needs_review" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", choices=("codex", "claude", "pi", "opencode"), required=True)
    parser.add_argument("--scenario", choices=tuple(SCENARIOS), required=True)
    parser.add_argument("--variant", choices=("baseline", "plain", "candidate"), required=True)
    parser.add_argument("--baseline", default="e003656")
    parser.add_argument("--config", required=True, help="JSON with command/provider/model/effort per runtime; no credentials")
    parser.add_argument("--output", default=str(REPO / ".evaluation"))
    parser.add_argument("--timeout", type=int, default=360)
    parser.add_argument("--codex-sandbox", choices=("workspace-write", "danger-full-access"), default="workspace-write",
                        help="explicit Codex policy for authorized isolated-fixture trials; default remains workspace-write")
    parser.add_argument("--openai-subscription-auth", action="store_true", help="reuse configured Codex ChatGPT access in Pi/OpenCode native OpenAI providers, child env only")
    raise SystemExit(run(parser.parse_args()))
