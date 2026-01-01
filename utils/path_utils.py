"""
路径工具
处理 PyInstaller 打包后的路径问题
"""

import os
import sys


def get_app_dir() -> str:
    """
    获取应用程序目录（配置文件存放位置）

    开发模式：返回项目根目录
    打包模式：返回 exe 文件所在目录

    Returns:
        应用程序目录的绝对路径
    """
    if getattr(sys, 'frozen', False):
        # 打包后的环境
        # sys.executable 是 exe 文件的完整路径
        return os.path.dirname(sys.executable)
    else:
        # 开发环境
        # 返回项目根目录（main.py 所在目录）
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_resource_path(relative_path: str) -> str:
    """
    获取资源文件的绝对路径

    用于访问打包进 exe 的资源文件（如证书）

    Args:
        relative_path: 相对路径

    Returns:
        资源文件的绝对路径
    """
    if getattr(sys, 'frozen', False):
        # 打包后的环境
        # _MEIPASS 是 PyInstaller 解压临时文件的目录
        base_path = sys._MEIPASS
    else:
        # 开发环境
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    return os.path.join(base_path, relative_path)


def get_config_path(filename: str) -> str:
    """
    获取配置文件的绝对路径

    配置文件总是存放在 exe 同目录（开发时为项目根目录）

    Args:
        filename: 配置文件名

    Returns:
        配置文件的绝对路径
    """
    return os.path.join(get_app_dir(), filename)
