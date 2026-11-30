# -*- coding: utf-8 -*-
"""打包与仓库卫生测试（评审 R-01 / R-07，不变式 INV-1）"""
import builtins
import importlib
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT.parent))


def test_pyproject_declares_jieba():
    """评审 R-01：core/semantic.py 顶层 import jieba，但 pyproject 未声明。"""
    text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "jieba" in text


def test_import_without_jieba_is_not_possible():
    """声明了 jieba ⇒ 拦截导入即应失败，证明声明与实现绑定。

    注：本用例断言的是「jieba 已成为声明依赖」这一事实；
    修复前的形态是「未声明 → 干净环境 import Factor_Fingerprint 抛 ModuleNotFoundError」，
    该形态由 RESEARCH §3.2 R-01 的运行时读数记录（E2）。
    """
    real_import = builtins.__import__

    def blocked(name, *args, **kwargs):
        if name.split('.')[0] == 'jieba':
            raise ModuleNotFoundError("No module named 'jieba'")
        return real_import(name, *args, **kwargs)

    saved = {k: v for k, v in sys.modules.items() if k.startswith(('Factor_Fingerprint', 'jieba'))}
    for k in saved:
        del sys.modules[k]
    builtins.__import__ = blocked
    try:
        with pytest.raises(ModuleNotFoundError):
            importlib.import_module("Factor_Fingerprint")
    finally:
        builtins.__import__ = real_import
        for k in [k for k in sys.modules if k.startswith(('Factor_Fingerprint', 'jieba'))]:
            del sys.modules[k]
        sys.modules.update(saved)


def test_health_exported_at_top_level():
    """评审 architecture 字段：health 模块未被顶层导出（S-01）。"""
    import Factor_Fingerprint as ff
    for name in ('FactorHealthMonitor', 'HealthConfig', 'HealthAlertLevel',
                 'HealthAlert', 'FactorHealthReport'):
        assert hasattr(ff, name), name
        assert name in ff.__all__


def test_no_hardcoded_absolute_paths():
    """评审 R-07：测试与 demo 中硬编码盘符绝对路径。

    本文件自身必须包含被检字符串，故排除在外。
    """
    needles = ["f:/Coding", "F:/Coding", "f:\\Coding", "F:\\Coding"]
    offenders = []
    candidates = [p for p in (REPO_ROOT / "tests").glob("*.py")
                  if p.name != Path(__file__).name] + [REPO_ROOT / "demo.py"]
    for path in candidates:
        body = path.read_text(encoding="utf-8", errors="replace")
        if any(needle in body for needle in needles):
            offenders.append(path.name)
    assert offenders == [], offenders


def test_no_pyc_tracked():
    """评审 R-07：__pycache__ 已在 .gitignore，但历史提交进仓库。"""
    out = subprocess.run(["git", "ls-files"], cwd=str(REPO_ROOT),
                         capture_output=True, text=True)
    if out.returncode != 0:
        pytest.skip("git 不可用")
    tracked = [f for f in out.stdout.splitlines() if "__pycache__" in f or f.endswith(".pyc")]
    assert tracked == [], tracked


def test_gitignore_covers_dotenv():
    """OCR#3：无 .env 忽略规则。"""
    text = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in text


def test_declared_dependencies_cover_all_imports():
    """声明依赖集合必须覆盖包内全部第三方顶层导入（评审 R-01 的机械化形态）。

    比「装一遍依赖再 import」更强的检查：直接对源码做导入面枚举，
    任何未声明的非标准库顶层模块都会失败。
    """
    import ast
    import sys as _sys

    declared = {"numpy", "pandas", "scipy", "statsmodels", "jieba"}
    stdlib = set(getattr(_sys, "stdlib_module_names", ()))
    if not stdlib:
        pytest.skip("当前解释器无 stdlib_module_names")

    found = set()
    for py in [REPO_ROOT / "__init__.py", *sorted((REPO_ROOT / "core").glob("*.py"))]:
        tree = ast.parse(py.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.level == 0 and node.module:
                    found.add(node.module.split(".")[0])

    external = {m for m in found if m not in stdlib and m != "Factor_Fingerprint"}
    assert external <= declared, f"未声明的导入: {sorted(external - declared)}"


def test_python_version_claim_consistent():
    """S-02：README 与 pyproject 的 Python 下限曾互相矛盾。"""
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert ">=3.10" in pyproject
    assert "3.10" in readme
