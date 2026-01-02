"""
服务控制器
统一管理服务的启动和停止流程（使用 Go 代理）
"""

import os
import subprocess
import time
from typing import Optional
from datetime import datetime

from core.cdn_manager import CDNManager
from core.go_proxy_client import GoProxyClient
from network.hosts_manager import HostsManager
from network.transparent_proxy import log_to_ui
from utils.path_utils import get_resource_path


class ServiceController:
    """服务控制器（使用 Go 代理）"""

    def __init__(self, cdn_manager: CDNManager):
        """
        初始化服务控制器

        Args:
            cdn_manager: CDN 管理器实例
        """
        self.cdn_manager = cdn_manager

        # 获取设置
        settings = cdn_manager.get_settings()

        # 初始化 hosts 管理器
        self.hosts_manager = HostsManager(
            hosts_file_path=settings.hosts_file_path,
            backup_file_path=settings.hosts_backup_path
        )

        # Go 代理客户端
        self.go_client = GoProxyClient()

        # Go 进程
        self.go_process: Optional[subprocess.Popen] = None

        # 状态标志
        self.is_running = False
        self.current_cdn_domain: Optional[str] = None

    def start(self, cdn_domain: Optional[str] = None) -> bool:
        """
        启动服务

        Args:
            cdn_domain: 指定 CDN 域名，None 则使用配置中选择的 CDN

        Returns:
            是否成功启动
        """
        if self.is_running:
            log_to_ui("服务已在运行", 'WARNING')
            return False

        try:
            # 1. 确定要使用的 CDN列表
            if cdn_domain:
                target_cdn = self.cdn_manager.config_manager.get_cdn(cdn_domain)
                if target_cdn:
                    selected_cdns = [target_cdn]
                else:
                    selected_cdns = []
            else:
                selected_cdns = self.cdn_manager.config_manager.get_selected_cdns()

            if not selected_cdns:
                log_to_ui("未选择任何 CDN", 'ERROR')
                return False

            # 检查所有CDN是否可用
            unavailable = [cdn for cdn in selected_cdns if not cdn.is_available()]
            if unavailable:
                log_to_ui(f"警告: 以下 CDN 不支持 IPv6 或未启用: {', '.join([c.domain for c in unavailable])}", 'WARNING')

            self.current_cdn_domains = [cdn.domain for cdn in selected_cdns]
            log_to_ui(f"准备启动服务，使用 {len(selected_cdns)} 个 CDN", 'INFO')
            for cdn in selected_cdns[:3]:  # 最多显示3个
                log_to_ui(f"  - {cdn.name} ({cdn.domain})", 'INFO')
            if len(selected_cdns) > 3:
                log_to_ui(f"  ...等{len(selected_cdns)}个CDN", 'INFO')

            # 2. 修改 hosts 文件（所有 CDN 都添加到 hosts）
            log_to_ui("正在修改 hosts 文件...", 'INFO')
            if not self.hosts_manager.modify():
                log_to_ui("修改 hosts 文件失败", 'ERROR')
                return False
            log_to_ui("hosts 文件修改完成", 'INFO')

            # 3. 启动 Go 代理进程
            log_to_ui("正在启动 Go 代理服务器...", 'INFO')

            # 获取 Go 可执行文件路径（打包后从临时目录读取）
            go_exe_path = get_resource_path("steam-proxy.exe")

            if not os.path.exists(go_exe_path):
                log_to_ui(f"错误: Go 代理程序不存在: {go_exe_path}", 'ERROR')
                self.hosts_manager.restore()
                return False

            # 启动 Go 进程（隐藏窗口）
            self.go_process = subprocess.Popen(
                [go_exe_path],
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )

            log_to_ui("Go 代理进程已启动", 'INFO')

            # 4. 等待 API 就绪（轮询健康检查）
            log_to_ui("等待 API 服务器就绪...", 'INFO')
            max_wait = 10  # 最多等待 10 秒
            waited = 0
            while waited < max_wait:
                if self.go_client.health_check():
                    break
                time.sleep(0.5)
                waited += 0.5

            if waited >= max_wait:
                log_to_ui("API 服务器启动超时", 'ERROR')
                self._cleanup_go_process()
                self.hosts_manager.restore()
                return False

            log_to_ui("API 服务器已就绪", 'INFO')

            # 5. 发送配置到 Go 代理
            log_to_ui("正在发送配置到 Go 代理...", 'INFO')

            settings = self.cdn_manager.get_settings()

            # 获取证书文件的实际路径（打包后从临时目录读取）
            ssl_cert_path = get_resource_path(settings.ssl_cert_path)
            ssl_key_path = get_resource_path(settings.ssl_key_path)

            # 构建 Go 配置（多CDN）
            cdns_config = []
            for cdn in selected_cdns:
                cdns_config.append({
                    'domain': cdn.domain,
                    'ipv6_addresses': cdn.ipv6_addresses
                })

            go_config = {
                'cdns': cdns_config,  # 多CDN配置
                'http_port': 80,
                'https_port': settings.https_port,
                'ssl_cert_path': ssl_cert_path if os.path.exists(ssl_cert_path) else "",
                'ssl_key_path': ssl_key_path if os.path.exists(ssl_key_path) else "",
                'ssl_password': settings.ssl_key_password or "",
                'max_connections': 1000,
                'max_host_connections': 200,
                'total_timeout': 600,
                'connect_timeout': 10,
                'log_level': 'INFO',
                'use_tls': settings.use_tls  # 是否对上游CDN使用HTTPS
            }

            if not self.go_client.send_config(go_config):
                log_to_ui("发送配置失败", 'ERROR')
                self._cleanup_go_process()
                self.hosts_manager.restore()
                return False

            log_to_ui("配置已发送", 'INFO')

            # 等待代理服务器启动
            log_to_ui("等待代理服务器启动...", 'INFO')
            time.sleep(1)  # 给服务器一些启动时间

            # 验证代理服务器是否真的启动了
            status = self.go_client.get_status()
            if status and status.get('is_running'):
                log_to_ui("代理服务器已确认运行", 'SUCCESS')
            else:
                log_to_ui("警告: 代理服务器状态未确认", 'WARNING')

            # 6. 订阅日志流
            log_to_ui("正在订阅日志流...", 'INFO')
            self.go_client.start_log_stream(self._on_log_received)

            self.is_running = True
            log_to_ui("服务启动成功！", 'SUCCESS')
            log_to_ui("所有 Steam CDN 请求将通过 IPv6 转发到目标 CDN", 'INFO')
            return True

        except Exception as e:
            log_to_ui(f"启动服务失败: {e}", 'ERROR')
            # 清理已启动的组件
            self.stop()
            return False

    def stop(self) -> bool:
        """
        停止服务

        Returns:
            是否成功停止
        """
        if not self.is_running and self.go_process is None:
            log_to_ui("服务未运行", 'WARNING')
            return False

        try:
            log_to_ui("正在停止服务...", 'INFO')

            # 1. 停止日志流
            log_to_ui("正在停止日志流...", 'INFO')
            self.go_client.stop_log_stream()

            # 2. 通过 API 停止代理（如果 API 可用）
            if self.go_client.health_check(timeout=1):
                log_to_ui("正在通过 API 停止代理...", 'INFO')
                self.go_client.stop()
                time.sleep(0.5)

            # 3. 终止 Go 进程
            self._cleanup_go_process()

            # 4. 恢复 hosts 文件
            log_to_ui("正在恢复 hosts 文件...", 'INFO')
            if not self.hosts_manager.restore():
                log_to_ui("恢复 hosts 文件失败", 'WARNING')

            self.is_running = False
            self.current_cdn_domain = None

            log_to_ui("服务已停止", 'INFO')
            return True

        except Exception as e:
            log_to_ui(f"停止服务失败: {e}", 'ERROR')
            return False

    def restart(self, cdn_domain: Optional[str] = None) -> bool:
        """
        重启服务

        Args:
            cdn_domain: 指定 CDN 域名

        Returns:
            是否成功重启
        """
        log_to_ui("正在重启服务...", 'INFO')
        self.stop()
        time.sleep(1)  # 等待清理完成
        return self.start(cdn_domain)

    def switch_cdn(self, cdn_domain: str) -> bool:
        """
        切换 CDN（热重载，不停止服务）- 兼容旧代码

        Args:
            cdn_domain: 新的 CDN 域名

        Returns:
            是否成功切换
        """
        if not self.is_running:
            log_to_ui("服务未运行，无法切换 CDN", 'WARNING')
            return False

        # 选择单个CDN并热重载
        self.cdn_manager.config_manager.select_cdn(cdn_domain)
        return self.reload_cdns()

    def reload_cdns(self) -> bool:
        """
        热重载CDN列表（不停止服务）

        Returns:
            是否成功重载
        """
        if not self.is_running:
            log_to_ui("服务未运行，无法重载 CDN", 'WARNING')
            return False

        try:
            # 1. 获取当前选中的所有CDN
            selected_cdns = self.cdn_manager.config_manager.get_selected_cdns()
            if not selected_cdns:
                log_to_ui("未选择任何 CDN", 'ERROR')
                return False

            log_to_ui(f"正在热重载 {len(selected_cdns)} 个 CDN...", 'INFO')
            for cdn in selected_cdns[:3]:
                log_to_ui(f"  - {cdn.name} ({cdn.domain})", 'INFO')
            if len(selected_cdns) > 3:
                log_to_ui(f"  ...等{len(selected_cdns)}个CDN", 'INFO')

            # 2. 构建新配置（多CDN）
            settings = self.cdn_manager.get_settings()
            ssl_cert_path = get_resource_path(settings.ssl_cert_path)
            ssl_key_path = get_resource_path(settings.ssl_key_path)

            cdns_config = []
            for cdn in selected_cdns:
                cdns_config.append({
                    'domain': cdn.domain,
                    'ipv6_addresses': cdn.ipv6_addresses
                })

            go_config = {
                'cdns': cdns_config,  # 多CDN配置
                'http_port': 80,
                'https_port': settings.https_port,
                'ssl_cert_path': ssl_cert_path if os.path.exists(ssl_cert_path) else "",
                'ssl_key_path': ssl_key_path if os.path.exists(ssl_key_path) else "",
                'ssl_password': settings.ssl_key_password or "",
                'max_connections': 1000,
                'max_host_connections': 200,
                'total_timeout': 600,
                'connect_timeout': 10,
                'log_level': 'INFO',
                'use_tls': settings.use_tls  # 是否对上游CDN使用HTTPS
            }

            # 3. 发送新配置（Go 会自动重载）
            log_to_ui("正在发送新配置...", 'INFO')
            if not self.go_client.send_config(go_config):
                log_to_ui("发送配置失败", 'ERROR')
                return False

            # 4. 更新当前 CDN
            self.current_cdn_domains = [cdn.domain for cdn in selected_cdns]

            log_to_ui(f"CDN 重载成功", 'SUCCESS')
            log_to_ui("代理服务器已热重载，无需重启", 'INFO')
            return True

        except Exception as e:
            log_to_ui(f"重载 CDN 失败: {e}", 'ERROR')
            return False

    def get_status(self) -> dict:
        """
        获取服务状态

        Returns:
            状态字典
        """
        if not self.is_running:
            return {
                'is_running': False,
                'current_cdns': [],
                'proxy_running': False,
                'download_speed': '0.00 KB/s',
                'upload_speed': '0.00 KB/s',
                'combined_speed': '↓ 0.00 KB/s ↑ 0.00 KB/s',
                'total_downloaded': '0 B',
                'total_uploaded': '0 B',
                'cdn_stats': {}
            }

        # 从 Go API 获取状态
        go_status = self.go_client.get_status()

        if go_status:
            # 格式化速度和流量
            download_speed = self._format_speed(go_status.get('download_speed', 0))
            upload_speed = self._format_speed(go_status.get('upload_speed', 0))
            total_downloaded = self._format_bytes(go_status.get('total_downloaded', 0))
            total_uploaded = self._format_bytes(go_status.get('total_uploaded', 0))

            # 处理分CDN统计
            cdn_stats = {}
            for domain, stats in go_status.get('cdn_stats', {}).items():
                cdn_stats[domain] = {
                    'download_speed': stats['download_speed'],
                    'upload_speed': stats['upload_speed'],
                    'total_downloaded': stats['total_downloaded'],
                    'total_uploaded': stats['total_uploaded'],
                    'request_count': stats['request_count']
                }

            return {
                'is_running': True,
                'current_cdns': self.current_cdn_domains,
                'proxy_running': go_status.get('is_running', False),
                'download_speed': download_speed,
                'upload_speed': upload_speed,
                'combined_speed': f"↓ {download_speed} ↑ {upload_speed}",
                'total_downloaded': total_downloaded,
                'total_uploaded': total_uploaded,
                'cdn_stats': cdn_stats
            }
        else:
            # API 不可用，返回默认值
            return {
                'is_running': True,
                'current_cdns': self.current_cdn_domains,
                'proxy_running': False,
                'download_speed': '0.00 KB/s',
                'upload_speed': '0.00 KB/s',
                'combined_speed': '↓ 0.00 KB/s ↑ 0.00 KB/s',
                'total_downloaded': '0 B',
                'total_uploaded': '0 B',
                'cdn_stats': {}
            }

    def _on_log_received(self, log_entry: dict):
        """
        日志回调 - 推送到 UI

        Args:
            log_entry: 日志条目，包含 timestamp, level, message
        """
        from network.transparent_proxy import log_queue

        # 转换时间戳格式（Go 使用 ISO 格式）
        try:
            timestamp_str = log_entry.get('timestamp', '')
            # 解析 ISO 格式时间戳
            from datetime import datetime
            timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
        except:
            timestamp = datetime.now()

        # 推送到 UI 日志队列
        log_queue.put({
            'timestamp': timestamp,
            'level': log_entry.get('level', 'INFO'),
            'message': log_entry.get('message', '')
        })

    def _cleanup_go_process(self):
        """清理 Go 进程"""
        if self.go_process:
            log_to_ui("正在终止 Go 代理进程...", 'INFO')

            try:
                # 尝试优雅退出
                self.go_process.terminate()
                self.go_process.wait(timeout=5)
                log_to_ui("Go 代理进程已终止", 'INFO')
            except subprocess.TimeoutExpired:
                # 强制杀死
                log_to_ui("Go 代理进程未响应，强制终止", 'WARNING')
                self.go_process.kill()
                self.go_process.wait()
            except Exception as e:
                log_to_ui(f"终止 Go 进程失败: {e}", 'ERROR')

            self.go_process = None

    @staticmethod
    def _format_speed(speed_kbps: float) -> str:
        """
        格式化速度显示

        Args:
            speed_kbps: 速度（KB/s）

        Returns:
            格式化的速度字符串
        """
        if speed_kbps < 1024:
            return f"{speed_kbps:.2f} KB/s"

        mbps = speed_kbps / 1024.0
        if mbps < 1024:
            return f"{mbps:.2f} MB/s"

        gbps = mbps / 1024.0
        return f"{gbps:.2f} GB/s"

    @staticmethod
    def _format_bytes(total_bytes: int) -> str:
        """
        格式化字节数显示

        Args:
            total_bytes: 字节数

        Returns:
            格式化的字节数字符串
        """
        if total_bytes < 1024:
            return f"{total_bytes} B"

        kb = total_bytes / 1024.0
        if kb < 1024:
            return f"{kb:.2f} KB"

        mb = kb / 1024.0
        if mb < 1024:
            return f"{mb:.2f} MB"

        gb = mb / 1024.0
        if gb < 1024:
            return f"{gb:.2f} GB"

        tb = gb / 1024.0
        return f"{tb:.2f} TB"

    def __del__(self):
        """析构函数，确保清理"""
        if self.is_running:
            self.stop()
