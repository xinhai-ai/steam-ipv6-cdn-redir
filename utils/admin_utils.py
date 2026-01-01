"""
管理员权限检查工具
"""

import ctypes
import sys


def is_admin() -> bool:
    """
    检查当前程序是否以管理员权限运行

    Returns:
        是否有管理员权限
    """
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False


def run_as_admin():
    """
    以管理员权限重新启动程序
    """
    try:
        ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            sys.executable,
            " ".join(sys.argv),
            None,
            1
        )
    except Exception as e:
        print(f"以管理员权限启动失败: {e}")


def require_admin():
    """
    要求管理员权限，如果没有则退出
    """
    if not is_admin():
        print("此程序需要管理员权限才能运行")
        print("正在尝试以管理员权限重启...")
        run_as_admin()
        sys.exit()
