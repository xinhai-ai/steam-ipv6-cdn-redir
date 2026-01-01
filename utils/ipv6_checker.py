"""
IPv6 连接性检测工具
检测本地网络是否支持 IPv6
"""

import socket
import requests
from typing import Tuple


class IPv6Checker:
    """IPv6 连接性检测器"""

    # 检测服务器
    TEST_URL = "https://6.ipw.cn"
    TEST_TIMEOUT = 10  # 超时时间（秒）

    @staticmethod
    def check_ipv6_connectivity() -> Tuple[bool, str]:
        """
        检测本地网络是否支持 IPv6

        Returns:
            (是否支持, 详细信息)
        """
        try:
            # 方法1: 尝试通过 IPv6 访问测试网站
            response = requests.get(
                IPv6Checker.TEST_URL,
                timeout=IPv6Checker.TEST_TIMEOUT
            )

            if response.status_code == 200:
                return True, "IPv6 连接正常"
            else:
                return False, f"IPv6 测试网站返回状态码: {response.status_code}"

        except requests.exceptions.ConnectionError as e:
            return False, f"无法连接到 IPv6 测试网站: {str(e)}"

        except requests.exceptions.Timeout:
            return False, "IPv6 连接超时"

        except requests.exceptions.RequestException as e:
            return False, f"IPv6 连接测试失败: {str(e)}"

        except Exception as e:
            return False, f"未知错误: {str(e)}"

    @staticmethod
    def check_ipv6_socket() -> bool:
        """
        检测系统是否支持 IPv6 套接字

        Returns:
            是否支持 IPv6 套接字
        """
        try:
            # 尝试创建 IPv6 套接字
            sock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
            sock.close()
            return True
        except (OSError, socket.error):
            return False

    @staticmethod
    def get_ipv6_status() -> dict:
        """
        获取完整的 IPv6 状态信息

        Returns:
            状态字典
        """
        socket_support = IPv6Checker.check_ipv6_socket()
        connectivity, message = IPv6Checker.check_ipv6_connectivity()

        return {
            'socket_support': socket_support,
            'connectivity': connectivity,
            'message': message,
            'available': socket_support and connectivity
        }
