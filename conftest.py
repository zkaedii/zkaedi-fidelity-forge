import os
import pytest

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

def pytest_addoption(parser):
    parser.addoption(
        "--live-fal", action="store_true", default=False, help="run tests against live fal.ai API"
    )

def pytest_configure(config):
    config.addinivalue_line("markers", "live_fal: mark test as requiring live fal.ai API")
