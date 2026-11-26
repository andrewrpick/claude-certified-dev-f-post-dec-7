"""Unit tests for the optional LLM question-seeding CLI."""

from __future__ import annotations

import pytest

from ccdvf_prep.cli.seed_questions import main


def test_seed_cli_dry_run_valid_domain(capsys: pytest.CaptureFixture[str]) -> None:
    rc = main(
        [
            "--domain",
            "eval_testing_and_debugging",
            "--skill",
            "calibrated_llm_as_judge",
            "--count",
            "3",
            "--dry-run",
        ]
    )
    assert rc == 0
    out = capsys.readouterr().out
    assert "eval_testing_and_debugging" in out
    assert "calibrated_llm_as_judge" in out


def test_seed_cli_rejects_invalid_domain_or_skill(capsys: pytest.CaptureFixture[str]) -> None:
    rc = main(["--domain", "invalid_domain", "--dry-run"])
    assert rc == 2
    assert "Unknown domain" in capsys.readouterr().err

    rc2 = main(["--domain", "claude_code", "--skill", "messages_api_and_streaming", "--dry-run"])
    assert rc2 == 2
    assert "does not belong to domain" in capsys.readouterr().err
