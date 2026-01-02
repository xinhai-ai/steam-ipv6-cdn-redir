"""
配置管理模块
负责 JSON 配置文件的读写和 CDN 数据结构定义
"""

import json
import os
from dataclasses import dataclass, asdict, field
from datetime import datetime
from typing import List, Optional, Dict
from pathlib import Path
from utils.path_utils import get_config_path


@dataclass
class CDNInfo:
    """CDN 信息数据类"""
    domain: str
    name: str
    region: str  # CN, US, EU, etc.
    ipv6_supported: bool
    ipv6_addresses: List[str]
    last_ipv6_check: Optional[str]  # ISO format datetime string
    latency_ms: Optional[float]
    last_latency_check: Optional[str]  # ISO format datetime string
    enabled: bool = True

    def is_available(self) -> bool:
        """仅在支持 IPv6 且已启用时可用"""
        return self.ipv6_supported and self.enabled

    def get_latency_color(self) -> str:
        """根据延迟返回颜色代码"""
        if not self.latency_ms:
            return 'gray'
        if self.latency_ms < 100:
            return 'green'
        if self.latency_ms < 500:
            return 'yellow'
        return 'red'

    def to_dict(self) -> dict:
        """转换为字典"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> 'CDNInfo':
        """从字典创建实例"""
        return cls(**data)


@dataclass
class AppSettings:
    """应用设置数据类"""
    auto_start: bool = False
    check_ipv6_on_startup: bool = True
    ipv6_check_interval_hours: int = 24
    hosts_file_path: str = r"C:\Windows\System32\drivers\etc\hosts"
    hosts_backup_path: str = r"C:\Windows\System32\drivers\etc\hosts_backup"
    ssl_cert_path: str = "ca.crt"
    ssl_key_path: str = "ca.key"
    ssl_key_password: str = "1234"
    https_port: int = 443  # HTTPS 代理端口（HTTP 固定为 80）
    use_tls: bool = False  # 对上游CDN使用HTTPS（推荐开启，性能更好）
    doh_servers: List[str] = field(default_factory=lambda: [
        "https://dns.alidns.com/dns-query",  # 阿里云 DNS
        "https://dot.pub/dns-query"  # 腾讯 DNSPod
    ])
    doh_timeout: int = 5  # DoH 查询超时时间（秒）
    first_run: bool = True  # 是否首次运行

    def to_dict(self) -> dict:
        """转换为字典"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> 'AppSettings':
        """从字典创建实例"""
        # 确保 doh_servers 有默认值
        if 'doh_servers' not in data or not data['doh_servers']:
            data['doh_servers'] = [
                "https://dns.alidns.com/dns-query",
                "https://dot.pub/dns-query"
            ]
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


class ConfigManager:
    """配置管理器"""

    DEFAULT_CONFIG_FILE = "cdn_config.json"
    CONFIG_VERSION = "1.1"

    def __init__(self, config_file: Optional[str] = None):
        """
        初始化配置管理器

        Args:
            config_file: 配置文件路径，默认为 cdn_config.json
        """
        if config_file:
            self.config_file = config_file
        else:
            # 使用 exe 同目录作为配置文件位置
            self.config_file = get_config_path(self.DEFAULT_CONFIG_FILE)

        self.cdns: Dict[str, CDNInfo] = {}
        self.selected_cdns: List[str] = []  # 多选CDN列表
        self.settings = AppSettings()

        # 如果配置文件存在则加载，否则创建默认配置
        if os.path.exists(self.config_file):
            self.load()
        else:
            self._create_default_config()

    def _create_default_config(self):
        """创建默认配置"""
        # 从现有的 cdn_use.txt 迁移数据
        default_cdns = {
            "st.dl.eccdnx.com": CDNInfo(
                domain="st.dl.eccdnx.com",
                name="白山云",
                region="CN",
                ipv6_supported=False,
                ipv6_addresses=[],
                last_ipv6_check=None,
                latency_ms=None,
                last_latency_check=None,
                enabled=True
            ),
            "st.dl.bscstorage.net": CDNInfo(
                domain="st.dl.bscstorage.net",
                name="白山云2",
                region="CN",
                ipv6_supported=False,
                ipv6_addresses=[],
                last_ipv6_check=None,
                latency_ms=None,
                last_latency_check=None,
                enabled=True
            ),
            "st.dl.pinyuncloud.com": CDNInfo(
                domain="st.dl.pinyuncloud.com",
                name="白山云3",
                region="CN",
                ipv6_supported=False,
                ipv6_addresses=[],
                last_ipv6_check=None,
                latency_ms=None,
                last_latency_check=None,
                enabled=True
            ),
            "dl.steam.clngaa.com": CDNInfo(
                domain="dl.steam.clngaa.com",
                name="新流云(可能用不了)",
                region="CN",
                ipv6_supported=False,
                ipv6_addresses=[],
                last_ipv6_check=None,
                latency_ms=None,
                last_latency_check=None,
                enabled=True
            ),
            "xz.pphimalayanrt.com": CDNInfo(
                domain="xz.pphimalayanrt.com",
                name="阿里云(可能用不了)",
                region="CN",
                ipv6_supported=False,
                ipv6_addresses=[],
                last_ipv6_check=None,
                latency_ms=None,
                last_latency_check=None,
                enabled=True
            ),
            "lv.queniujq.cn": CDNInfo(
                domain="lv.queniujq.cn",
                name="阿里云2",
                region="CN",
                ipv6_supported=False,
                ipv6_addresses=[],
                last_ipv6_check=None,
                latency_ms=None,
                last_latency_check=None,
                enabled=True
            ),
            "alibaba.cdn.steampipe.steamcontent.com": CDNInfo(
                domain="alibaba.cdn.steampipe.steamcontent.com",
                name="阿里云3",
                region="CN",
                ipv6_supported=False,
                ipv6_addresses=[],
                last_ipv6_check=None,
                latency_ms=None,
                last_latency_check=None,
                enabled=True
            ),
            "fastly.cdn.steampipe.steamcontent.com": CDNInfo(
                domain="fastly.cdn.steampipe.steamcontent.com",
                name="Fastly 国际",
                region="INTL",
                ipv6_supported=False,
                ipv6_addresses=[],
                last_ipv6_check=None,
                latency_ms=None,
                last_latency_check=None,
                enabled=True
            ),
            "edge.steam-dns.top.comcast.net": CDNInfo(
                domain="edge.steam-dns.top.comcast.net",
                name="edgecast 国际",
                region="INTL",
                ipv6_supported=False,
                ipv6_addresses=[],
                last_ipv6_check=None,
                latency_ms=None,
                last_latency_check=None,
                enabled=True
            ),
            "steampipe-kr.akamaized.net": CDNInfo(
                domain="steampipe-kr.akamaized.net",
                name="Akamai CDN 国际",
                region="INTL",
                ipv6_supported=False,
                ipv6_addresses=[],
                last_ipv6_check=None,
                latency_ms=None,
                last_latency_check=None,
                enabled=True
            ),
            "steampipe-partner.akamaized.net": CDNInfo(
                domain="steampipe-partner.akamaized.net",
                name="Akamai CDN 2 国际",
                region="INTL",
                ipv6_supported=False,
                ipv6_addresses=[],
                last_ipv6_check=None,
                latency_ms=None,
                last_latency_check=None,
                enabled=True
            ),
            "steampipe.akamaized.net": CDNInfo(
                domain="steampipe.akamaized.net",
                name="Akamai CDN 3 国际",
                region="INTL",
                ipv6_supported=False,
                ipv6_addresses=[],
                last_ipv6_check=None,
                latency_ms=None,
                last_latency_check=None,
                enabled=True
            ),
            "google.cdn.steampipe.steamcontent.com": CDNInfo(
                domain="google.cdn.steampipe.steamcontent.com",
                name="Google CDN 国际",
                region="INTL",
                ipv6_supported=False,
                ipv6_addresses=[],
                last_ipv6_check=None,
                latency_ms=None,
                last_latency_check=None,
                enabled=True
            ),
            "google2.cdn.steampipe.steamcontent.com": CDNInfo(
                domain="google2.cdn.steampipe.steamcontent.com",
                name="Google CDN 2 国际",
                region="INTL",
                ipv6_supported=False,
                ipv6_addresses=[],
                last_ipv6_check=None,
                latency_ms=None,
                last_latency_check=None,
                enabled=True
            )
        }

        self.cdns = default_cdns
        self.selected_cdn = None
        self.settings = AppSettings()

        # 保存默认配置
        self.save()

    def load(self):
        """从 JSON 文件加载配置"""
        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # 加载 CDN 列表
            self.cdns = {}
            for cdn_data in data.get('cdns', []):
                cdn = CDNInfo.from_dict(cdn_data)
                self.cdns[cdn.domain] = cdn

            # 加载选中的CDN列表
            self.selected_cdns = data.get('selected_cdns', [])

            # 加载设置
            if 'settings' in data:
                self.settings = AppSettings.from_dict(data['settings'])
            else:
                self.settings = AppSettings()

            print(f"已加载配置文件: {self.config_file}")
        except Exception as e:
            print(f"加载配置文件失败: {e}")
            self._create_default_config()

    def save(self):
        """保存配置到 JSON 文件"""
        try:
            data = {
                "version": self.CONFIG_VERSION,
                "last_updated": datetime.now().isoformat(),
                "cdns": [cdn.to_dict() for cdn in self.cdns.values()],
                "selected_cdns": self.selected_cdns,  # 多选CDN列表
                "settings": self.settings.to_dict()
            }

            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

            print(f"已保存配置文件: {self.config_file}")
        except Exception as e:
            print(f"保存配置文件失败: {e}")

    def get_cdn(self, domain: str) -> Optional[CDNInfo]:
        """获取指定域名的 CDN 信息"""
        return self.cdns.get(domain)

    def get_all_cdns(self) -> Dict[str, CDNInfo]:
        """获取所有 CDN 信息"""
        return self.cdns

    def get_ipv6_supported_cdns(self) -> Dict[str, CDNInfo]:
        """获取所有支持 IPv6 的 CDN"""
        return {domain: cdn for domain, cdn in self.cdns.items()
                if cdn.ipv6_supported}

    def get_selected_cdn(self) -> Optional[CDNInfo]:
        """获取当前选择的 CDN（兼容旧代码，返回第一个）"""
        if self.selected_cdns:
            return self.get_cdn(self.selected_cdns[0])
        return None

    def get_selected_cdns(self) -> List[CDNInfo]:
        """获取所有选中的 CDN"""
        result = []
        for domain in self.selected_cdns:
            cdn = self.get_cdn(domain)
            if cdn:
                result.append(cdn)
        return result

    def select_cdn(self, domain: str) -> bool:
        """
        选择一个 CDN（兼容旧代码，清空其他选择）

        Args:
            domain: CDN 域名

        Returns:
            是否成功选择
        """
        if domain in self.cdns:
            self.selected_cdns = [domain]
            self.save()
            return True
        return False

    def select_cdns(self, domains: List[str]) -> bool:
        """选择多个 CDN"""
        valid_domains = [d for d in domains if d in self.cdns]
        if not valid_domains:
            return False

        self.selected_cdns = valid_domains
        self.save()
        return True

    def add_selected_cdn(self, domain: str) -> bool:
        """添加一个选中的 CDN"""
        if domain in self.cdns and domain not in self.selected_cdns:
            self.selected_cdns.append(domain)
            self.save()
            return True
        return False

    def remove_selected_cdn(self, domain: str) -> bool:
        """移除一个选中的 CDN"""
        if domain in self.selected_cdns:
            self.selected_cdns.remove(domain)
            self.save()
            return True
        return False

    def add_cdn(self, cdn: CDNInfo) -> bool:
        """
        添加新 CDN

        Args:
            cdn: CDN 信息

        Returns:
            是否成功添加
        """
        if cdn.domain not in self.cdns:
            self.cdns[cdn.domain] = cdn
            self.save()
            return True
        return False

    def update_cdn(self, domain: str, **kwargs) -> bool:
        """
        更新 CDN 信息

        Args:
            domain: CDN 域名
            **kwargs: 要更新的字段

        Returns:
            是否成功更新
        """
        if domain in self.cdns:
            cdn = self.cdns[domain]
            for key, value in kwargs.items():
                if hasattr(cdn, key):
                    setattr(cdn, key, value)
            self.save()
            return True
        return False

    def remove_cdn(self, domain: str) -> bool:
        """
        删除 CDN

        Args:
            domain: CDN 域名

        Returns:
            是否成功删除
        """
        if domain in self.cdns:
            del self.cdns[domain]
            if domain in self.selected_cdns:
                self.selected_cdns.remove(domain)
            self.save()
            return True
        return False

    def import_cdn_list(self, file_path: str) -> int:
        """
        从文件导入 CDN 列表

        支持格式：
        - TXT: 每行一个域名
        - CSV: 域名,名称,地区
        - JSON: 完整配置

        Args:
            file_path: 文件路径

        Returns:
            导入的 CDN 数量
        """
        imported_count = 0
        file_ext = Path(file_path).suffix.lower()

        try:
            if file_ext == '.txt':
                # TXT 格式：每行一个域名
                with open(file_path, 'r', encoding='utf-8') as f:
                    for line in f:
                        domain = line.strip()
                        if domain and not domain.startswith('#'):
                            if domain not in self.cdns:
                                cdn = CDNInfo(
                                    domain=domain,
                                    name=domain,
                                    region="Unknown",
                                    ipv6_supported=False,
                                    ipv6_addresses=[],
                                    last_ipv6_check=None,
                                    latency_ms=None,
                                    last_latency_check=None,
                                    enabled=True
                                )
                                self.cdns[domain] = cdn
                                imported_count += 1

            elif file_ext == '.csv':
                # CSV 格式：域名,名称,地区
                import csv
                with open(file_path, 'r', encoding='utf-8') as f:
                    reader = csv.reader(f)
                    for row in reader:
                        if len(row) >= 1:
                            domain = row[0].strip()
                            name = row[1].strip() if len(row) >= 2 else domain
                            region = row[2].strip() if len(row) >= 3 else "Unknown"

                            if domain and not domain.startswith('#'):
                                if domain not in self.cdns:
                                    cdn = CDNInfo(
                                        domain=domain,
                                        name=name,
                                        region=region,
                                        ipv6_supported=False,
                                        ipv6_addresses=[],
                                        last_ipv6_check=None,
                                        latency_ms=None,
                                        last_latency_check=None,
                                        enabled=True
                                    )
                                    self.cdns[domain] = cdn
                                    imported_count += 1

            elif file_ext == '.json':
                # JSON 格式：完整配置
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for cdn_data in data.get('cdns', []):
                        cdn = CDNInfo.from_dict(cdn_data)
                        if cdn.domain not in self.cdns:
                            self.cdns[cdn.domain] = cdn
                            imported_count += 1

            if imported_count > 0:
                self.save()

            return imported_count

        except Exception as e:
            print(f"导入 CDN 列表失败: {e}")
            return 0
