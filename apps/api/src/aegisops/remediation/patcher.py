"""Patch generation interface and deterministic demo patch provider."""

from __future__ import annotations

import difflib
from dataclasses import dataclass
from pathlib import Path

from aegisops.security.sanitizer import sha256_digest


@dataclass(frozen=True)
class PatchProposal:
    base_revision: str
    candidate_revision: str
    changed_files: dict[str, str]  # relative_path -> new_content
    patch_diff: str
    patch_digest: str
    target_regression_test: str
    provider_name: str


def locate_repo_fixture(fixture_name: str) -> Path:
    candidates = [
        Path(__file__).resolve().parents[5] / "scenarios" / "repos" / fixture_name,
        Path.cwd() / "scenarios" / "repos" / fixture_name,
        Path.cwd().parent.parent / "scenarios" / "repos" / fixture_name,
    ]
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError(f"Scenario repo fixture '{fixture_name}' not found.")


def build_unified_diff(repo_dir: Path, changed_files: dict[str, str]) -> str:
    diffs: list[str] = []
    for rel_path, new_content in changed_files.items():
        orig_path = repo_dir / rel_path
        old_lines = orig_path.read_text(encoding="utf-8").splitlines(keepends=True) if orig_path.exists() else []
        new_lines = new_content.splitlines(keepends=True)
        diff = difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile=f"a/{rel_path}",
            tofile=f"b/{rel_path}",
        )
        diffs.append("".join(diff))
    return "\n".join(diffs)


class DeterministicDemoPatchProvider:
    """Produces deterministic, realistic candidate patches for demo scenarios."""

    def generate_patch(
        self,
        *,
        scenario_id: str,
        fixture_name: str,
        attempt_number: int = 1,
        failure_feedback: str = "",
        first_patch_introduces_regression: bool = False,
    ) -> PatchProposal:
        repo_dir = locate_repo_fixture(fixture_name)

        if fixture_name == "checkout_service":
            if (
                first_patch_introduces_regression
                and attempt_number == 1
                and "test_vip_discount" not in failure_feedback
            ):
                # Attempt 1 fixes zero subtotal, but mistakenly ignores VIP bonus
                new_code = '''"""Pricing module for simulated checkout-service."""


def calculate_effective_discount(subtotal: float, discount_amount: float, is_vip: bool = False) -> float:
    """Return effective discount percentage (0.0 to 1.0)."""
    if subtotal <= 0.0:
        return 0.0
    # Bug introduced on attempt 1: omits VIP bonus
    ratio = discount_amount / subtotal
    return min(1.0, max(0.0, ratio))
'''
            else:
                new_code = '''"""Pricing module for simulated checkout-service."""


def calculate_effective_discount(subtotal: float, discount_amount: float, is_vip: bool = False) -> float:
    """Return effective discount percentage (0.0 to 1.0)."""
    if subtotal <= 0.0:
        return 0.0
    effective_discount = discount_amount
    if is_vip:
        effective_discount += subtotal * 0.10
    ratio = effective_discount / subtotal
    return min(1.0, max(0.0, ratio))
'''
            changed = {"pricing.py": new_code}
            diff = build_unified_diff(repo_dir, changed)
            return PatchProposal(
                base_revision="v2.14.3",
                candidate_revision=f"v2.14.4-rc{attempt_number}",
                changed_files=changed,
                patch_diff=diff,
                patch_digest=sha256_digest(diff),
                target_regression_test="test_pricing.py::test_zero_subtotal_discount",
                provider_name="deterministic-demo-patcher",
            )

        if fixture_name == "order_service":
            new_code = '''"""Connection pool configuration for simulated order-service."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PoolSettings:
    max_pool_size: int
    wait_timeout_ms: int
    recycle_on_error: bool


def get_pool_settings() -> PoolSettings:
    return PoolSettings(max_pool_size=24, wait_timeout_ms=3000, recycle_on_error=True)
'''
            changed = {"pool_config.py": new_code}
            diff = build_unified_diff(repo_dir, changed)
            return PatchProposal(
                base_revision="v4.1.2",
                candidate_revision=f"v4.1.3-rc{attempt_number}",
                changed_files=changed,
                patch_diff=diff,
                patch_digest=sha256_digest(diff),
                target_regression_test="test_pool_config.py::test_pool_settings_support_concurrency",
                provider_name="deterministic-demo-patcher",
            )

        raise ValueError(f"No patch fixture mapped for '{fixture_name}' (scenario={scenario_id}).")
