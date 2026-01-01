"""
CDN 管理器
统一管理所有 CDN 相关操作
"""

from typing import Dict, Optional
from core.config_manager import ConfigManager, CDNInfo
from core.ipv6_detector import IPv6Detector
from core.latency_tester import LatencyTester


class CDNManager:
    """CDN 管理器"""

    def __init__(self, config_file: Optional[str] = None):
        """
        初始化 CDN 管理器

        Args:
            config_file: 配置文件路径
        """
        self.config_manager = ConfigManager(config_file)

        # 使用配置中的 DoH 服务器初始化 IPv6Detector
        settings = self.config_manager.settings
        self.ipv6_detector = IPv6Detector(
            doh_servers=settings.doh_servers,
            timeout=settings.doh_timeout
        )
        self.latency_tester = LatencyTester()

    def get_all_cdns(self) -> Dict[str, CDNInfo]:
        """获取所有 CDN"""
        return self.config_manager.get_all_cdns()

    def get_ipv6_supported_cdns(self) -> Dict[str, CDNInfo]:
        """获取所有支持 IPv6 的 CDN"""
        return self.config_manager.get_ipv6_supported_cdns()

    def get_selected_cdn(self) -> Optional[CDNInfo]:
        """获取当前选择的 CDN"""
        return self.config_manager.get_selected_cdn()

    def select_cdn(self, domain: str) -> bool:
        """
        选择一个 CDN

        Args:
            domain: CDN 域名

        Returns:
            是否成功选择
        """
        return self.config_manager.select_cdn(domain)

    def add_cdn(self, cdn: CDNInfo) -> bool:
        """
        添加新 CDN

        Args:
            cdn: CDN 信息

        Returns:
            是否成功添加
        """
        return self.config_manager.add_cdn(cdn)

    def remove_cdn(self, domain: str) -> bool:
        """
        删除 CDN

        Args:
            domain: CDN 域名

        Returns:
            是否成功删除
        """
        return self.config_manager.remove_cdn(domain)

    def refresh_ipv6_status(self) -> int:
        """
        刷新所有 CDN 的 IPv6 支持状态

        Returns:
            支持 IPv6 的 CDN 数量
        """
        cdns = self.get_all_cdns()
        ipv6_count = self.ipv6_detector.update_cdn_ipv6_status(cdns)
        self.config_manager.save()
        return ipv6_count

    def test_all_latency(self) -> int:
        """
        测试所有 CDN 的延迟

        Returns:
            成功测试的 CDN 数量
        """
        cdns = self.get_all_cdns()
        success_count = self.latency_tester.update_cdn_latency(cdns)
        self.config_manager.save()
        return success_count

    def test_single_cdn_latency(self, domain: str) -> Optional[float]:
        """
        测试单个 CDN 的延迟

        Args:
            domain: CDN 域名

        Returns:
            延迟（毫秒），失败返回 None
        """
        cdn = self.config_manager.get_cdn(domain)
        if not cdn:
            return None

        latency = self.latency_tester.test_cdn_latency(cdn)
        if latency is not None:
            self.config_manager.update_cdn(
                domain,
                latency_ms=latency,
                last_latency_check=datetime.now().isoformat()
            )
        return latency

    def import_cdn_list(self, file_path: str) -> int:
        """
        从文件导入 CDN 列表

        Args:
            file_path: 文件路径

        Returns:
            导入的 CDN 数量
        """
        return self.config_manager.import_cdn_list(file_path)

    def get_settings(self):
        """获取应用设置"""
        return self.config_manager.settings

    def update_settings(self, **kwargs):
        """
        更新应用设置

        Args:
            **kwargs: 要更新的设置字段
        """
        for key, value in kwargs.items():
            if hasattr(self.config_manager.settings, key):
                setattr(self.config_manager.settings, key, value)
        self.config_manager.save()

    def save(self):
        """保存配置"""
        self.config_manager.save()


# 为了兼容导入，添加 datetime
from datetime import datetime
