"""Isolated sandbox runner and counterfactual differential verification."""

from __future__ import annotations

import contextlib
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from aegisops.config import get_settings
from aegisops.remediation.patcher import PatchProposal, locate_repo_fixture
from aegisops.security.sanitizer import sha256_digest

# Fixed allowlist of verification commands (never accepts arbitrary LLM shell strings)
ALLOWLISTED_COMMAND_TEMPLATES: dict[str, list[str]] = {
    "pytest_target": ["-m", "pytest", "-q", "-p", "no:anyio", "-p", "no:asyncio"],
    "pytest_suite": ["-m", "pytest", "-q", "-p", "no:anyio", "-p", "no:asyncio"],
    "py_compile": ["-m", "compileall", "-q", "."],
}


@dataclass(frozen=True)
class CommandRunResult:
    exit_code: int
    passed: bool
    output_digest: str
    excerpt: str
    duration_ms: int


@dataclass(frozen=True)
class DifferentialVerificationResult:
    sandbox_id: str
    sandbox_mode: str
    command_allowlist_id: str
    baseline_passed: bool
    baseline_exit_code: int
    baseline_output_digest: str
    candidate_passed: bool
    candidate_exit_code: int
    candidate_output_digest: str
    regression_suite_passed: bool
    static_checks_passed: bool
    verdict: str
    duration_ms: int
    failure_feedback: str
    artifacts: dict[str, object]


def _run_allowlisted_local(
    workspace: Path,
    command_id: str,
    target_test: str | None = None,
    timeout_seconds: int = 20,
) -> CommandRunResult:
    if command_id not in ALLOWLISTED_COMMAND_TEMPLATES:
        raise ValueError(f"Command '{command_id}' is not in the allowlisted command registry.")

    args = [sys.executable, *ALLOWLISTED_COMMAND_TEMPLATES[command_id]]
    if command_id == "pytest_target" and target_test:
        # Validate target_test has only safe path/identifier characters
        allowed_chars = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:/-")
        if not set(target_test).issubset(allowed_chars):
            raise ValueError("Unsafe characters in target_test identifier.")
        args.append(target_test)

    safe_env = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONPATH": str(workspace),
        "PYTHONDONTWRITEBYTECODE": "1",
        "HOME": str(workspace),
        "TEMP": str(workspace),
        "TMP": str(workspace),
    }
    if "SYSTEMROOT" in os.environ:
        safe_env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    if "COMSPEC" in os.environ:
        safe_env["COMSPEC"] = os.environ["COMSPEC"]
    started = time.perf_counter()
    try:
        proc = subprocess.run(
            args,
            cwd=str(workspace),
            env=safe_env,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
        duration_ms = int((time.perf_counter() - started) * 1000)
        combined = (proc.stdout + "\n" + proc.stderr).strip()
        return CommandRunResult(
            exit_code=proc.returncode,
            passed=proc.returncode == 0,
            output_digest=sha256_digest(combined),
            excerpt=combined[:800],
            duration_ms=duration_ms,
        )
    except subprocess.TimeoutExpired:
        duration_ms = int((time.perf_counter() - started) * 1000)
        return CommandRunResult(
            exit_code=124,
            passed=False,
            output_digest=sha256_digest("timeout"),
            excerpt=f"Sandbox command timed out after {timeout_seconds}s.",
            duration_ms=duration_ms,
        )


def _run_allowlisted_docker(
    workspace: Path,
    command_id: str,
    target_test: str | None = None,
    timeout_seconds: int = 20,
    memory_limit: str = "256m",
    cpu_limit: float = 0.5,
    network_enabled: bool = False,
) -> CommandRunResult:
    """Execute allowlisted verification command inside a hardened non-root Docker container."""
    if command_id not in ALLOWLISTED_COMMAND_TEMPLATES:
        raise ValueError(f"Command '{command_id}' is not in the allowlisted command registry.")

    cmd = ["python", *ALLOWLISTED_COMMAND_TEMPLATES[command_id]]
    if command_id == "pytest_target" and target_test:
        allowed_chars = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:/-")
        if not set(target_test).issubset(allowed_chars):
            raise ValueError("Unsafe characters in target_test identifier.")
        cmd.append(target_test)

    import docker

    client = docker.from_env(timeout=5)
    container = None
    started = time.perf_counter()
    try:
        container = client.containers.run(
            image="python:3.13-slim",
            command=cmd,
            working_dir="/workspace",
            environment={
                "PYTHONPATH": "/workspace",
                "PYTHONDONTWRITEBYTECODE": "1",
                "HOME": "/tmp",
            },
            volumes={str(workspace.resolve()): {"bind": "/workspace", "mode": "ro"}},
            tmpfs={"/tmp": "rw,noexec,nosuid,size=64m"},
            network_disabled=not network_enabled,
            read_only=True,
            cap_drop=["ALL"],
            security_opt=["no-new-privileges:true"],
            user="65534:65534",
            mem_limit=memory_limit,
            nano_cpus=int(cpu_limit * 1_000_000_000),
            pids_limit=64,
            detach=True,
        )
        wait_res = container.wait(timeout=timeout_seconds)
        exit_code = int(wait_res.get("StatusCode", 1))
        logs_raw = container.logs(stdout=True, stderr=True).decode("utf-8", errors="replace").strip()
        duration_ms = int((time.perf_counter() - started) * 1000)
        return CommandRunResult(
            exit_code=exit_code,
            passed=exit_code == 0,
            output_digest=sha256_digest(logs_raw),
            excerpt=logs_raw[:800],
            duration_ms=duration_ms,
        )
    except Exception as exc:
        duration_ms = int((time.perf_counter() - started) * 1000)
        return CommandRunResult(
            exit_code=124,
            passed=False,
            output_digest=sha256_digest(str(exc)),
            excerpt=f"Docker sandbox execution failed or timed out: {exc}"[:800],
            duration_ms=duration_ms,
        )
    finally:
        if container is not None:
            with contextlib.suppress(Exception):
                container.remove(force=True)


def _run_allowlisted_command(
    workspace: Path,
    command_id: str,
    sandbox_mode: str,
    target_test: str | None = None,
) -> CommandRunResult:
    settings = get_settings()
    if sandbox_mode == "docker_isolated":
        return _run_allowlisted_docker(
            workspace=workspace,
            command_id=command_id,
            target_test=target_test,
            timeout_seconds=settings.sandbox_timeout_seconds,
            memory_limit=settings.sandbox_memory_limit,
            cpu_limit=settings.sandbox_cpu_limit,
            network_enabled=settings.sandbox_network_enabled,
        )
    return _run_allowlisted_local(
        workspace=workspace,
        command_id=command_id,
        target_test=target_test,
        timeout_seconds=settings.sandbox_timeout_seconds,
    )


def _docker_daemon_available() -> bool:
    try:
        import docker

        client = docker.from_env(timeout=2)
        client.ping()
        return True
    except Exception:
        return False


def verify_patch_differentially(
    *,
    fixture_name: str,
    proposal: PatchProposal,
    force_baseline_pass_test: str | None = None,
) -> DifferentialVerificationResult:
    """Run counterfactual differential verification:

    1. Run target regression test on unmodified baseline (MUST fail).
    2. Apply candidate patch in isolated workspace.
    3. Run target regression test on candidate (MUST pass).
    4. Run full regression suite & static compile check on candidate (MUST pass).
    5. Clean up ephemeral workspaces in finally.
    """
    settings = get_settings()
    sandbox_id = f"sbx-{uuid.uuid4().hex[:10]}"
    sandbox_mode = "local_allowlist"
    if settings.sandbox_mode in ("docker", "auto") and _docker_daemon_available():
        sandbox_mode = "docker_isolated"

    source_repo = locate_repo_fixture(fixture_name)
    temp_root = Path(tempfile.mkdtemp(prefix=f"aegisops_{sandbox_id}_"))
    baseline_dir = temp_root / "baseline"
    candidate_dir = temp_root / "candidate"
    started = time.perf_counter()

    try:
        shutil.copytree(source_repo, baseline_dir)
        shutil.copytree(source_repo, candidate_dir)

        target_test = force_baseline_pass_test or proposal.target_regression_test

        # Step 1: Verify baseline reproduces the failure
        baseline_res = _run_allowlisted_command(
            baseline_dir,
            "pytest_target",
            sandbox_mode=sandbox_mode,
            target_test=target_test,
        )
        if baseline_res.passed:
            total_ms = int((time.perf_counter() - started) * 1000)
            return DifferentialVerificationResult(
                sandbox_id=sandbox_id,
                sandbox_mode=sandbox_mode,
                command_allowlist_id="pytest_target+pytest_suite+py_compile",
                baseline_passed=True,
                baseline_exit_code=baseline_res.exit_code,
                baseline_output_digest=baseline_res.output_digest,
                candidate_passed=False,
                candidate_exit_code=1,
                candidate_output_digest=sha256_digest("skipped"),
                regression_suite_passed=False,
                static_checks_passed=False,
                verdict="rejected_baseline_did_not_fail",
                duration_ms=total_ms,
                failure_feedback=("Regression test passed on unmodified baseline; test does not prove a fix."),
                artifacts={"baseline_excerpt": baseline_res.excerpt},
            )

        # Step 2: Apply candidate patch ONLY inside isolated candidate workspace
        for rel_path, content in proposal.changed_files.items():
            dest = (candidate_dir / rel_path).resolve()
            if not str(dest).startswith(str(candidate_dir.resolve())):
                raise ValueError("Path traversal blocked in candidate patch.")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content, encoding="utf-8")

        # Step 3: Target regression test on candidate
        candidate_res = _run_allowlisted_command(
            candidate_dir,
            "pytest_target",
            sandbox_mode=sandbox_mode,
            target_test=target_test,
        )
        if not candidate_res.passed:
            total_ms = int((time.perf_counter() - started) * 1000)
            return DifferentialVerificationResult(
                sandbox_id=sandbox_id,
                sandbox_mode=sandbox_mode,
                command_allowlist_id="pytest_target+pytest_suite+py_compile",
                baseline_passed=False,
                baseline_exit_code=baseline_res.exit_code,
                baseline_output_digest=baseline_res.output_digest,
                candidate_passed=False,
                candidate_exit_code=candidate_res.exit_code,
                candidate_output_digest=candidate_res.output_digest,
                regression_suite_passed=False,
                static_checks_passed=False,
                verdict="rejected_candidate_failed",
                duration_ms=total_ms,
                failure_feedback=candidate_res.excerpt,
                artifacts={
                    "baseline_excerpt": baseline_res.excerpt,
                    "candidate_excerpt": candidate_res.excerpt,
                },
            )

        # Step 4: Full regression suite + static compile check on candidate
        suite_res = _run_allowlisted_command(
            candidate_dir,
            "pytest_suite",
            sandbox_mode=sandbox_mode,
        )
        static_res = _run_allowlisted_command(
            candidate_dir,
            "py_compile",
            sandbox_mode=sandbox_mode,
        )
        total_ms = int((time.perf_counter() - started) * 1000)

        if not suite_res.passed or not static_res.passed:
            return DifferentialVerificationResult(
                sandbox_id=sandbox_id,
                sandbox_mode=sandbox_mode,
                command_allowlist_id="pytest_target+pytest_suite+py_compile",
                baseline_passed=False,
                baseline_exit_code=baseline_res.exit_code,
                baseline_output_digest=baseline_res.output_digest,
                candidate_passed=True,
                candidate_exit_code=candidate_res.exit_code,
                candidate_output_digest=candidate_res.output_digest,
                regression_suite_passed=suite_res.passed,
                static_checks_passed=static_res.passed,
                verdict="rejected_regression",
                duration_ms=total_ms,
                failure_feedback=suite_res.excerpt or static_res.excerpt,
                artifacts={
                    "baseline_excerpt": baseline_res.excerpt,
                    "candidate_excerpt": candidate_res.excerpt,
                    "suite_excerpt": suite_res.excerpt,
                    "static_excerpt": static_res.excerpt,
                },
            )

        return DifferentialVerificationResult(
            sandbox_id=sandbox_id,
            sandbox_mode=sandbox_mode,
            command_allowlist_id="pytest_target+pytest_suite+py_compile",
            baseline_passed=False,
            baseline_exit_code=baseline_res.exit_code,
            baseline_output_digest=baseline_res.output_digest,
            candidate_passed=True,
            candidate_exit_code=candidate_res.exit_code,
            candidate_output_digest=candidate_res.output_digest,
            regression_suite_passed=True,
            static_checks_passed=True,
            verdict="verified",
            duration_ms=total_ms,
            failure_feedback="",
            artifacts={
                "baseline_excerpt": baseline_res.excerpt,
                "candidate_excerpt": candidate_res.excerpt,
                "suite_excerpt": suite_res.excerpt,
                "static_passed": True,
                "patch_digest": proposal.patch_digest,
            },
        )
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)
