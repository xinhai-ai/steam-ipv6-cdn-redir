"""
证书管理器
自动检测和安装 SSL CA 证书到系统信任存储
"""

import os
import subprocess
import platform
import tempfile
from typing import Tuple, List
from utils.path_utils import get_resource_path


def _get_subprocess_startupinfo():
    """
    获取 subprocess 启动信息，用于隐藏 Windows 命令行窗口

    Returns:
        Windows 平台返回配置好的 startupinfo，其他平台返回 None
    """
    if platform.system() == 'Windows':
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = subprocess.SW_HIDE
        return startupinfo
    return None


def _run_hidden_command(cmd: List[str], **kwargs):
    """
    运行命令并隐藏窗口（Windows 平台）

    Args:
        cmd: 命令列表
        **kwargs: 传递给 subprocess.run 的其他参数

    Returns:
        subprocess.CompletedProcess
    """
    if platform.system() == 'Windows':
        # 使用 CREATE_NO_WINDOW 标志隐藏窗口 (Python 3.7+)
        if not kwargs.get('creationflags'):
            kwargs['creationflags'] = subprocess.CREATE_NO_WINDOW
    return subprocess.run(cmd, **kwargs)


class CertificateManager:
    """证书管理器"""

    # 证书颁发者名称
    CERT_NAME = "Steam-CDN-Redir"

    def __init__(self, cert_file: str = "ca.crt"):
        """
        初始化证书管理器

        Args:
            cert_file: 证书文件名（相对路径）
        """
        self.cert_file = cert_file
        self.cert_path = get_resource_path(cert_file)
        self.system = platform.system()

    def is_certificate_installed(self) -> Tuple[bool, str]:
        """
        检测证书是否已安装到系统信任存储

        Returns:
            (是否已安装, 详细信息)
        """
        if not os.path.exists(self.cert_path):
            return False, f"证书文件不存在: {self.cert_path}"

        try:
            if self.system == "Windows":
                return self._check_windows_certificate()
            elif self.system == "Linux":
                return self._check_linux_certificate()
            elif self.system == "Darwin":  # macOS
                return self._check_macos_certificate()
            else:
                return False, f"不支持的操作系统: {self.system}"
        except Exception as e:
            return False, f"检测证书时出错: {str(e)}"

    def _check_windows_certificate(self) -> Tuple[bool, str]:
        """检测 Windows 系统证书"""
        try:
            # 使用 certutil 检查证书是否在根存储中
            result = _run_hidden_command(
                ['certutil', '-verifystore', 'Root'],
                capture_output=True,
                text=True,
                timeout=10
            )

            # 检查输出中是否包含证书颁发者名称
            if result.returncode == 0:
                if self.CERT_NAME in result.stdout:
                    return True, f"证书 '{self.CERT_NAME}' 已安装在系统根存储中"

            return False, "证书未安装在系统根存储中"

        except FileNotFoundError:
            return False, "certutil 命令不可用（Windows 系统组件缺失）"
        except subprocess.TimeoutExpired:
            return False, "检测证书超时"
        except Exception as e:
            return False, f"检测失败: {str(e)}"

    def _check_linux_certificate(self) -> Tuple[bool, str]:
        """检测 Linux 系统证书"""
        # Linux 证书通常在 /etc/ssl/certs/ 或 /usr/local/share/ca-certificates/
        cert_paths = [
            "/etc/ssl/certs/steam-cdn-ca.crt",
            "/usr/local/share/ca-certificates/steam-cdn-ca.crt"
        ]

        for path in cert_paths:
            if os.path.exists(path):
                return True, f"证书已安装: {path}"

        return False, "证书未安装在系统信任存储中"

    def _check_macos_certificate(self) -> Tuple[bool, str]:
        """检测 macOS 系统证书"""
        try:
            # 在 macOS 上使用 security 命令检查
            result = _run_hidden_command(
                ['security', 'find-certificate', '-a', '-c', self.CERT_NAME],
                capture_output=True,
                text=True,
                timeout=10
            )

            if result.returncode == 0 and result.stdout:
                return True, f"证书 '{self.CERT_NAME}' 已安装在 macOS 钥匙串中"

            return False, "证书未安装在 macOS 钥匙串中"

        except FileNotFoundError:
            return False, "security 命令不可用"
        except subprocess.TimeoutExpired:
            return False, "检测证书超时"
        except Exception as e:
            return False, f"检测失败: {str(e)}"

    def install_certificate(self) -> Tuple[bool, str]:
        """
        安装证书到系统信任存储

        Returns:
            (是否成功, 详细信息)
        """
        if not os.path.exists(self.cert_path):
            return False, f"证书文件不存在: {self.cert_path}"

        try:
            if self.system == "Windows":
                return self._install_windows_certificate()
            elif self.system == "Linux":
                return self._install_linux_certificate()
            elif self.system == "Darwin":  # macOS
                return self._install_macos_certificate()
            else:
                return False, f"不支持的操作系统: {self.system}"
        except Exception as e:
            return False, f"安装证书时出错: {str(e)}"

    def _install_windows_certificate(self) -> Tuple[bool, str]:
        """安装证书到 Windows 系统"""
        try:
            # 使用 certutil 安装证书到根存储
            result = _run_hidden_command(
                ['certutil', '-addstore', 'Root', self.cert_path],
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode == 0:
                return True, "证书已成功安装到 Windows 根证书存储"
            else:
                # 检查是否因为已存在而失败
                if "already in store" in result.stdout.lower() or "already in store" in result.stderr.lower():
                    return True, "证书已存在于系统中"
                else:
                    return False, f"安装失败: {result.stderr or result.stdout}"

        except FileNotFoundError:
            return False, "certutil 命令不可用（需要 Windows 系统）"
        except subprocess.TimeoutExpired:
            return False, "安装证书超时"
        except PermissionError:
            return False, "权限不足，需要管理员权限"
        except Exception as e:
            return False, f"安装失败: {str(e)}"

    def _install_linux_certificate(self) -> Tuple[bool, str]:
        """安装证书到 Linux 系统"""
        try:
            target_path = "/usr/local/share/ca-certificates/steam-cdn-ca.crt"

            # 复制证书文件
            _run_hidden_command(
                ['sudo', 'cp', self.cert_path, target_path],
                capture_output=True,
                timeout=30,
                check=True
            )

            # 更新证书
            _run_hidden_command(
                ['sudo', 'update-ca-certificates'],
                capture_output=True,
                timeout=30,
                check=True
            )

            return True, f"证书已成功安装到 Linux 系统: {target_path}"

        except subprocess.CalledProcessError as e:
            return False, f"安装失败: {e.stderr.decode() if e.stderr else str(e)}"
        except FileNotFoundError:
            return False, "需要 sudo 权限和 update-ca-certificates 命令"
        except Exception as e:
            return False, f"安装失败: {str(e)}"

    def _install_macos_certificate(self) -> Tuple[bool, str]:
        """安装证书到 macOS 系统"""
        try:
            # 使用 security 命令添加证书到系统钥匙串
            result = _run_hidden_command(
                ['sudo', 'security', 'add-trusted-cert', '-d', '-r', 'trustRoot',
                 '-k', '/Library/Keychains/System.keychain', self.cert_path],
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode == 0:
                return True, "证书已成功安装到 macOS 系统钥匙串"
            else:
                return False, f"安装失败: {result.stderr or result.stdout}"

        except FileNotFoundError:
            return False, "security 命令不可用（需要 macOS 系统）"
        except subprocess.TimeoutExpired:
            return False, "安装证书超时"
        except Exception as e:
            return False, f"安装失败: {str(e)}"

    def uninstall_certificate(self) -> Tuple[bool, str]:
        """
        从系统信任存储中卸载证书

        Returns:
            (是否成功, 详细信息)
        """
        try:
            if self.system == "Windows":
                return self._uninstall_windows_certificate()
            elif self.system == "Linux":
                return self._uninstall_linux_certificate()
            elif self.system == "Darwin":  # macOS
                return self._uninstall_macos_certificate()
            else:
                return False, f"不支持的操作系统: {self.system}"
        except Exception as e:
            return False, f"卸载证书时出错: {str(e)}"

    def _uninstall_windows_certificate(self) -> Tuple[bool, str]:
        """从 Windows 系统卸载证书"""
        try:
            # 使用 certutil 删除证书
            result = _run_hidden_command(
                ['certutil', '-delstore', 'Root', self.CERT_NAME],
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode == 0:
                return True, f"证书 '{self.CERT_NAME}' 已从 Windows 根证书存储中移除"
            else:
                return False, f"卸载失败: {result.stderr or result.stdout}"

        except Exception as e:
            return False, f"卸载失败: {str(e)}"

    def _uninstall_linux_certificate(self) -> Tuple[bool, str]:
        """从 Linux 系统卸载证书"""
        try:
            target_path = "/usr/local/share/ca-certificates/steam-cdn-ca.crt"

            if os.path.exists(target_path):
                _run_hidden_command(
                    ['sudo', 'rm', target_path],
                    capture_output=True,
                    timeout=30,
                    check=True
                )

                _run_hidden_command(
                    ['sudo', 'update-ca-certificates'],
                    capture_output=True,
                    timeout=30,
                    check=True
                )

                return True, "证书已从 Linux 系统中移除"
            else:
                return True, "证书未安装"

        except Exception as e:
            return False, f"卸载失败: {str(e)}"

    def _uninstall_macos_certificate(self) -> Tuple[bool, str]:
        """从 macOS 系统卸载证书"""
        try:
            # 在 macOS 上删除证书
            result = _run_hidden_command(
                ['sudo', 'security', 'delete-certificate', '-c', self.CERT_NAME],
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode == 0:
                return True, f"证书 '{self.CERT_NAME}' 已从 macOS 钥匙串中移除"
            else:
                return False, f"卸载失败: {result.stderr or result.stdout}"

        except Exception as e:
            return False, f"卸载失败: {str(e)}"

    def auto_install_if_needed(self) -> Tuple[bool, str]:
        """
        自动检测并安装证书（如果需要）

        Returns:
            (是否成功, 详细信息)
        """
        # 首先检测证书是否已安装
        is_installed, check_msg = self.is_certificate_installed()

        if is_installed:
            return True, f"证书检测通过: {check_msg}"

        # 证书未安装，尝试自动安装
        print(f"证书未安装: {check_msg}")
        print("正在尝试自动安装证书...")

        success, install_msg = self.install_certificate()

        if success:
            return True, f"证书已自动安装: {install_msg}"
        else:
            return False, f"证书自动安装失败: {install_msg}"
