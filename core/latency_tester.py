"""
延迟测试模块
测试 CDN 的网络延迟
"""

import time
import requests
from typing import Dict, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from core.config_manager import CDNInfo


class LatencyTester:
    """延迟测试器"""

    def __init__(self, max_workers: int = 10, timeout: int = 5):
        """
        初始化延迟测试器

        Args:
            max_workers: 最大并发线程数
            timeout: HTTP 请求超时时间（秒）
        """
        self.max_workers = max_workers
        self.timeout = timeout

    def test_cdn_latency(self, cdn_info: CDNInfo) -> Optional[float]:
        """
        测试 CDN 延迟（毫秒）

        Args:
            cdn_info: CDN 信息

        Returns:
            延迟（毫秒），失败返回 None
        """
        if not cdn_info.ipv6_supported or not cdn_info.ipv6_addresses:
            return None

        # 使用第一个 IPv6 地址
        ipv6_address = cdn_info.ipv6_addresses[0]

        # 构造 URL，使用 IPv6 地址格式
        url = f"http://[{ipv6_address}]/"

        start = time.time()
        try:
            response = requests.head(
                url,
                timeout=self.timeout,
                headers={'Host': cdn_info.domain},
                allow_redirects=False
            )
            latency = (time.time() - start) * 1000  # 转换为毫秒
            return round(latency, 2)
        except requests.exceptions.Timeout:
            print(f"延迟测试超时: {cdn_info.domain}")
            return None
        except Exception as e:
            print(f"延迟测试失败 ({cdn_info.domain}): {e}")
            return None

    def test_all_cdns(self, cdn_dict: Dict[str, CDNInfo]) -> Dict[str, Optional[float]]:
        """
        并发测试所有 CDN 的延迟

        Args:
            cdn_dict: CDN 字典

        Returns:
            测试结果 {domain: latency_ms}
        """
        results = {}

        # 只测试支持 IPv6 的 CDN
        ipv6_cdns = {domain: cdn for domain, cdn in cdn_dict.items()
                     if cdn.ipv6_supported}

        if not ipv6_cdns:
            print("没有支持 IPv6 的 CDN 需要测试")
            return results

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # 提交所有任务
            future_to_domain = {
                executor.submit(self.test_cdn_latency, cdn): domain
                for domain, cdn in ipv6_cdns.items()
            }

            # 收集结果
            for future in as_completed(future_to_domain):
                domain = future_to_domain[future]
                try:
                    latency = future.result()
                    results[domain] = latency
                    if latency:
                        print(f"[延迟测试] {domain}: {latency:.2f} ms")
                    else:
                        print(f"[延迟测试] {domain}: 测试失败")
                except Exception as e:
                    print(f"测试 {domain} 时发生错误: {e}")
                    results[domain] = None

        return results

    def update_cdn_latency(self, cdn_dict: Dict[str, CDNInfo]) -> int:
        """
        测试并更新 CDN 的延迟

        Args:
            cdn_dict: CDN 字典

        Returns:
            成功测试的 CDN 数量
        """
        results = self.test_all_cdns(cdn_dict)
        success_count = 0
        current_time = datetime.now().isoformat()

        for domain, latency in results.items():
            if domain in cdn_dict:
                cdn_dict[domain].latency_ms = latency
                cdn_dict[domain].last_latency_check = current_time
                if latency is not None:
                    success_count += 1

        return success_count
