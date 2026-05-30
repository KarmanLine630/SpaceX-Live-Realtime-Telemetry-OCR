#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Automatic dependency detection and installation.

Call ensure_deps() at program startup. It will:
1. Check if all required packages are importable
2. If any are missing, ask the user and auto-install via pip
3. Retry imports after installation
"""

from __future__ import annotations

import subprocess
import sys


# ── Required packages: (import_name, pip_name) ──────────────
_REQUIRED = [
    ("mss", "mss"),
    ("PIL", "Pillow"),
    ("numpy", "numpy"),
    ("rapidocr_onnxruntime", "rapidocr-onnxruntime"),
    ("pandas", "pandas"),
    ("openpyxl", "openpyxl"),
    ("matplotlib", "matplotlib"),
]


def _check_imports() -> list[str]:
    """Return list of pip package names that failed to import."""
    missing = []
    for import_name, pip_name in _REQUIRED:
        try:
            __import__(import_name)
        except ImportError:
            missing.append(pip_name)
    return missing


def _install_packages(packages: list[str]) -> bool:
    """Run pip install for the given packages. Returns True on success."""
    if not packages:
        return True
    print(f"正在安装缺失的依赖: {' '.join(packages)}")
    print("请稍候…")
    try:
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "-q", *packages],
            stdout=sys.stdout,
            stderr=sys.stderr,
        )
        print("依赖安装完成。")
        return True
    except subprocess.CalledProcessError as e:
        print(f"依赖安装失败: {e}")
        return False


def ensure_deps(silent: bool = False) -> bool:
    """Check and auto-install missing dependencies.

    Args:
        silent: If True, install without asking (used by GUI).

    Returns:
        True if all dependencies are ready, False otherwise.
    """
    missing = _check_imports()
    if not missing:
        return True

    print(f"检测到 {len(missing)} 个缺失的依赖: {', '.join(missing)}")

    if not silent:
        try:
            ans = input("是否自动安装？(y/n，默认 y): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return False
        if ans and ans not in ("y", "yes", "是"):
            print("已取消。请手动执行: pip install -r requirements.txt")
            return False

    if not _install_packages(missing):
        return False

    # Verify after install
    still_missing = _check_imports()
    if still_missing:
        print(f"安装后仍缺失: {', '.join(still_missing)}")
        print("请手动执行: pip install -r requirements.txt")
        return False

    return True


def ensure_deps_gui(parent) -> bool:
    """GUI version: check deps, show dialogs, auto-install.

    Args:
        parent: tkinter root or Toplevel for dialog parenting.

    Returns:
        True if all dependencies are ready.
    """
    import tkinter.messagebox as mb

    missing = _check_imports()
    if not missing:
        return True

    msg = f"检测到 {len(missing)} 个缺失的依赖:\n\n"
    msg += "\n".join(f"  • {p}" for p in missing)
    msg += "\n\n是否自动安装？"

    if not mb.askyesno("依赖缺失", msg, parent=parent):
        mb.showwarning(
            "提示",
            "请手动执行:\npip install -r requirements.txt\n\n然后重新启动程序。",
            parent=parent,
        )
        return False

    # Show a "please wait" message box doesn't block, so we print to console too
    print(f"正在安装缺失的依赖: {' '.join(missing)}")
    parent.update()

    if not _install_packages(missing):
        mb.showerror(
            "安装失败",
            "依赖安装失败。请手动执行:\npip install -r requirements.txt",
            parent=parent,
        )
        return False

    still_missing = _check_imports()
    if still_missing:
        mb.showerror(
            "安装不完整",
            f"安装后仍缺失:\n{chr(10).join(still_missing)}\n\n请手动执行: pip install -r requirements.txt",
            parent=parent,
        )
        return False

    mb.showinfo("安装完成", "所有依赖已安装成功，程序将继续启动。", parent=parent)
    return True
