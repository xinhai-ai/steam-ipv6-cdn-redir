"""
DNS over HTTPS (DoH) 客户端
使用 HTTPS 进行安全的 DNS 解析
"""

import requests
import base64
import struct
from typing import List, Optional, Tuple
import logging


class DoHClient:
    """DNS over HTTPS 客户端"""

    # 默认 DoH 服务器列表
    DEFAULT_SERVERS = [
        "https://dns.alidns.com/dns-query",  # 阿里云 DNS
        "https://dot.pub/dns-query"  # 腾讯 DNSPod
    ]

    # DNS 查询类型
    DNS_TYPE_A = 1  # IPv4 地址
    DNS_TYPE_AAAA = 28  # IPv6 地址

    def __init__(self, servers: Optional[List[str]] = None, timeout: int = 5):
        """
        初始化 DoH 客户端

        Args:
            servers: DoH 服务器列表，默认使用阿里云和腾讯 DNS
            timeout: 查询超时时间（秒）
        """
        self.servers = servers or self.DEFAULT_SERVERS
        self.timeout = timeout
        self.logger = logging.getLogger(__name__)

    def _build_dns_query(self, domain: str, qtype: int) -> bytes:
        """
        构建 DNS 查询消息（wire format）

        Args:
            domain: 域名
            qtype: 查询类型（1=A, 28=AAAA）

        Returns:
            DNS 查询消息的字节流
        """
        # 事务 ID（随机）
        transaction_id = b'\x00\x01'

        # 标志：标准查询
        flags = b'\x01\x00'

        # 问题计数、回答计数、授权计数、附加计数
        questions = b'\x00\x01'
        answers = b'\x00\x00'
        authority = b'\x00\x00'
        additional = b'\x00\x00'

        # 构建域名部分
        domain_parts = domain.split('.')
        qname = b''
        for part in domain_parts:
            qname += struct.pack('B', len(part)) + part.encode('ascii')
        qname += b'\x00'  # 结束符

        # 查询类型和类
        qtype_bytes = struct.pack('!H', qtype)
        qclass = b'\x00\x01'  # IN (Internet)

        # 组合所有部分
        query = (transaction_id + flags + questions + answers + authority +
                 additional + qname + qtype_bytes + qclass)

        return query

    def _parse_dns_response(self, response: bytes, qtype: int) -> List[str]:
        """
        解析 DNS 响应消息

        Args:
            response: DNS 响应的字节流
            qtype: 查询类型

        Returns:
            解析出的 IP 地址列表
        """
        try:
            # 跳过头部（12字节）
            offset = 12

            # 跳过查询部分
            while offset < len(response) and response[offset] != 0:
                length = response[offset]
                offset += length + 1
            offset += 5  # 跳过结束符、类型和类

            addresses = []

            # 解析回答部分
            while offset < len(response):
                # 检查是否是指针
                if (response[offset] & 0xC0) == 0xC0:
                    offset += 2  # 跳过指针
                else:
                    # 跳过域名
                    while offset < len(response) and response[offset] != 0:
                        length = response[offset]
                        offset += length + 1
                    offset += 1

                if offset + 10 > len(response):
                    break

                # 读取类型、类、TTL、数据长度
                rtype = struct.unpack('!H', response[offset:offset + 2])[0]
                offset += 2
                rclass = struct.unpack('!H', response[offset:offset + 2])[0]
                offset += 2
                ttl = struct.unpack('!I', response[offset:offset + 4])[0]
                offset += 4
                rdlength = struct.unpack('!H', response[offset:offset + 2])[0]
                offset += 2

                if offset + rdlength > len(response):
                    break

                # 解析数据
                if rtype == qtype:
                    if qtype == self.DNS_TYPE_A and rdlength == 4:
                        # IPv4 地址
                        ip = '.'.join(str(b) for b in response[offset:offset + 4])
                        addresses.append(ip)
                    elif qtype == self.DNS_TYPE_AAAA and rdlength == 16:
                        # IPv6 地址
                        ip_parts = []
                        for i in range(0, 16, 2):
                            part = struct.unpack('!H', response[offset + i:offset + i + 2])[0]
                            ip_parts.append(f'{part:x}')
                        ip = ':'.join(ip_parts)
                        addresses.append(ip)

                offset += rdlength

            return addresses

        except Exception as e:
            self.logger.error(f"解析 DNS 响应失败: {e}")
            return []

    def query(self, domain: str, qtype: int = DNS_TYPE_AAAA) -> List[str]:
        """
        通过 DoH 查询域名

        Args:
            domain: 要查询的域名
            qtype: 查询类型（默认 AAAA）

        Returns:
            IP 地址列表
        """
        # 构建 DNS 查询
        dns_query = self._build_dns_query(domain, qtype)
        dns_query_b64 = base64.urlsafe_b64encode(dns_query).decode('utf-8').rstrip('=')

        # 尝试所有 DoH 服务器
        for server in self.servers:
            try:
                # 使用 GET 方法（RFC 8484）
                response = requests.get(
                    server,
                    params={'dns': dns_query_b64},
                    headers={'Accept': 'application/dns-message'},
                    timeout=self.timeout
                )

                if response.status_code == 200:
                    addresses = self._parse_dns_response(response.content, qtype)
                    if addresses:
                        self.logger.info(f"通过 DoH 解析 {domain} ({qtype}): {addresses}")
                        return addresses

            except requests.exceptions.RequestException as e:
                self.logger.warning(f"DoH 服务器 {server} 查询失败: {e}")
                continue

        self.logger.error(f"所有 DoH 服务器查询失败: {domain}")
        return []

    def query_ipv6(self, domain: str) -> Tuple[bool, List[str]]:
        """
        查询域名的 IPv6 地址（AAAA 记录）

        Args:
            domain: 要查询的域名

        Returns:
            (是否成功, IPv6 地址列表)
        """
        addresses = self.query(domain, self.DNS_TYPE_AAAA)
        return (len(addresses) > 0, addresses)

    def query_ipv4(self, domain: str) -> Tuple[bool, List[str]]:
        """
        查询域名的 IPv4 地址（A 记录）

        Args:
            domain: 要查询的域名

        Returns:
            (是否成功, IPv4 地址列表)
        """
        addresses = self.query(domain, self.DNS_TYPE_A)
        return (len(addresses) > 0, addresses)

    def add_server(self, server_url: str):
        """
        添加 DoH 服务器

        Args:
            server_url: DoH 服务器 URL
        """
        if server_url not in self.servers:
            self.servers.append(server_url)

    def remove_server(self, server_url: str):
        """
        移除 DoH 服务器

        Args:
            server_url: DoH 服务器 URL
        """
        if server_url in self.servers:
            self.servers.remove(server_url)

    def set_servers(self, servers: List[str]):
        """
        设置 DoH 服务器列表

        Args:
            servers: DoH 服务器列表
        """
        self.servers = servers
