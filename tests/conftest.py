"""Shared pytest fixtures for NaijaSME Optimizer mathematical validation tests."""

from __future__ import annotations

import pytest

from naijasme.engine.data_loader import build_problem_from_dict, load_sample_dataset
from naijasme.engine.milp_optimizer import OptimizationProblem


@pytest.fixture(scope="session")
def sample_dataset() -> dict:
    return load_sample_dataset()


@pytest.fixture()
def sample_problem(sample_dataset: dict) -> OptimizationProblem:
    return build_problem_from_dict(sample_dataset)
