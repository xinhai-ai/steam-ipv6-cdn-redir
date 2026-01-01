"""
IPv6 检测模块
使用 DoH (DNS over HTTPS) 查询检测 CDN 是否支持 IPv6
"""

from typing import Tuple, List, Dict, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from core.config_manager import CDNInfo
from network.doh_client import DoHClient


class IPv6Detector:
    """IPv6 支持检测器（使用 DoH）"""

    def __init__(self, doh_servers: Optional[List[str]] = None,
                 max_workers: int = 10, timeout: int = 5):
        """
        初始化 IPv6 检测器

        Args:
            doh_servers: DoH 服务器列表
            max_workers: 最大并发线程数
            timeout: DNS 查询超时时间（秒）
        """
        self.max_workers = max_workers
        self.doh_client = DoHClient(servers=doh_servers, timeout=timeout)

    def check_ipv6_support(self, domain: str) -> Tuple[bool, List[str]]:
        """
        检测域名是否支持 IPv6（使用 DoH）

        Args:
            domain: 域名

        Returns:
            (是否支持 IPv6, IPv6 地址列表)
        """
        try:
            has_ipv6, ipv6_addresses = self.doh_client.query_ipv6(domain)
            return (has_ipv6, ipv6_addresses)
        except Exception as e:
            print(f"检测 IPv6 失败 ({domain}): {e}")
            return (False, [])

    def batch_check_cdns(self, cdn_dict: Dict[str, CDNInfo]) -> Dict[str, Tuple[bool, List[str]]]:
        """
        批量检测 CDN 列表的 IPv6 支持

        Args:
            cdn_dict: CDN 字典 {domain: CDNInfo}

        Returns:
            检测结果 {domain: (是否支持, IPv6地址列表)}
        """
        results = {}

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # 提交所有任务
            future_to_domain = {
                executor.submit(self.check_ipv6_support, domain): domain
                for domain in cdn_dict.keys()
            }

            # 收集结果
            for future in as_completed(future_to_domain):
                domain = future_to_domain[future]
                try:
                    has_ipv6, addresses = future.result()
                    results[domain] = (has_ipv6, addresses)
                    print(f"[IPv6检测] {domain}: {'支持' if has_ipv6 else '不支持'}")
                except Exception as e:
                    print(f"检测 {domain} 时发生错误: {e}")
                    results[domain] = (False, [])

        return results

    def update_cdn_ipv6_status(self, cdn_dict: Dict[str, CDNInfo]) -> int:
        """
        检测并更新 CDN 的 IPv6 支持状态

        Args:
            cdn_dict: CDN 字典

        Returns:
            支持 IPv6 的 CDN 数量
        """
        results = self.batch_check_cdns(cdn_dict)
        ipv6_count = 0
        current_time = datetime.now().isoformat()

        for domain, (has_ipv6, addresses) in results.items():
            if domain in cdn_dict:
                cdn_dict[domain].ipv6_supported = has_ipv6
                cdn_dict[domain].ipv6_addresses = addresses
                cdn_dict[domain].last_ipv6_check = current_time
                if has_ipv6:
                    ipv6_count += 1

        return ipv6_count
