"""通过 MoviePilot V3 的测试环境加载本仓库插件。"""
from pathlib import Path

from app.testing.bootstrap import prepare_v3_backend
from app.testing.network import block_real_network  # noqa: F401

prepare_v3_backend(Path(__file__).resolve().parents[2])
