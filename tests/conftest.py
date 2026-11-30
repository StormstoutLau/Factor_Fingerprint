# -*- coding: utf-8 -*-
"""pytest 共享配置：路径注入。

替代此前 6 个测试文件与 demo.py 中硬编码的盘符绝对路径（评审 R-07）。
包名取自本仓目录名，故要求 checkout 目录保持 ``Factor_Fingerprint``；
彻底解耦需 src/ 布局重构（DESIGN §11.1 U-18）。
"""
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
_PARENT = _REPO_ROOT.parent

if str(_PARENT) not in sys.path:
    sys.path.insert(0, str(_PARENT))
