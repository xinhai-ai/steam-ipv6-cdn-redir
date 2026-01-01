"""
Go 代理 API 客户端
封装与 Go 代理服务器的 HTTP API 通信
"""

import base64
import json
import logging
import threading
import time
from typing import Optional, Callable, Dict, Any

import requests
from requests.exceptions import RequestException
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.backends import default_backend


logger = logging.getLogger(__name__)


class GoProxyClient:
    """Go 代理服务器 API 客户端"""

    def __init__(self, api_base_url: str = "http://127.0.0.1:8765"):
        """
        初始化 API 客户端

        Args:
            api_base_url: API 基础 URL
        """
        self.api_base_url = api_base_url
        self.log_stream_thread: Optional[threading.Thread] = None
        self.log_stream_stop_flag = threading.Event()

    def health_check(self, timeout: float = 2.0) -> bool:
        """
        健康检查

        Args:
            timeout: 超时时间（秒）

        Returns:
            是否健康
        """
        try:
            response = requests.get(
                f"{self.api_base_url}/api/health",
                timeout=timeout
            )
            return response.status_code == 200
        except RequestException:
            return False

    def send_config(self, config: Dict[str, Any]) -> bool:
        """
        发送配置到 Go 代理

        Args:
            config: 配置字典，必须包含：
                - cdn_domain: CDN 域名
                - ipv6_addresses: IPv6 地址列表
                - http_port: HTTP 端口
                - https_port: HTTPS 端口
                - ssl_cert_path: SSL 证书路径（将自动转换为 Base64）
                - ssl_key_path: SSL 密钥路径（将自动转换为 Base64）
                - ssl_password: SSL 密钥密码（可选）
                - max_connections: 最大连接数
                - max_host_connections: 每主机最大连接数
                - total_timeout: 总超时时间
                - connect_timeout: 连接超时时间
                - log_level: 日志级别

        Returns:
            是否成功发送
        """
        try:
            # 复制配置，避免修改原始配置
            go_config = config.copy()

            # 读取证书文件并转换为 Base64
            if 'ssl_cert_path' in config and config['ssl_cert_path']:
                try:
                    with open(config['ssl_cert_path'], 'rb') as f:
                        cert_data = f.read()
                        go_config['ssl_cert_data'] = base64.b64encode(cert_data).decode('utf-8')
                except Exception as e:
                    logger.warning(f"无法读取 SSL 证书: {e}")
                    go_config['ssl_cert_data'] = ""

            # 读取密钥文件并转换为 Base64
            if 'ssl_key_path' in config and config['ssl_key_path']:
                try:
                    with open(config['ssl_key_path'], 'rb') as f:
                        key_data = f.read()

                    # 如果提供了密码，尝试解密私钥
                    ssl_password = config.get('ssl_password', '')
                    if ssl_password:
                        try:
                            # 使用 cryptography 库加载并解密私钥
                            from cryptography.hazmat.primitives.serialization import load_pem_private_key

                            logger.info("正在解密私钥...")
                            private_key = load_pem_private_key(
                                key_data,
                                password=ssl_password.encode('utf-8'),
                                backend=default_backend()
                            )

                            # 重新序列化为未加密的 PEM 格式
                            key_data = private_key.private_bytes(
                                encoding=serialization.Encoding.PEM,
                                format=serialization.PrivateFormat.TraditionalOpenSSL,
                                encryption_algorithm=serialization.NoEncryption()
                            )
                            logger.info("私钥解密成功")
                        except Exception as decrypt_error:
                            logger.warning(f"解密私钥失败: {decrypt_error}，尝试直接使用原始密钥")

                    go_config['ssl_key_data'] = base64.b64encode(key_data).decode('utf-8')
                except Exception as e:
                    logger.warning(f"无法读取 SSL 密钥: {e}")
                    go_config['ssl_key_data'] = ""

            # 移除路径字段（Go 不需要）
            go_config.pop('ssl_cert_path', None)
            go_config.pop('ssl_key_path', None)

            # 发送配置
            response = requests.post(
                f"{self.api_base_url}/api/config",
                json=go_config,
                timeout=10
            )

            if response.status_code == 200:
                return True
            else:
                logger.error(f"发送配置失败: HTTP {response.status_code}")
                logger.error(f"响应内容: {response.text}")
                return False

        except RequestException as e:
            logger.error(f"发送配置失败: {e}")
            return False

    def get_status(self) -> Optional[Dict[str, Any]]:
        """
        获取代理状态

        Returns:
            状态字典，包含：
                - is_running: 是否运行中
                - download_speed: 下载速度（KB/s）
                - upload_speed: 上传速度（KB/s）
                - total_downloaded: 总下载量（bytes）
                - total_uploaded: 总上传量（bytes）
            失败时返回 None
        """
        try:
            response = requests.get(
                f"{self.api_base_url}/api/status",
                timeout=2
            )

            if response.status_code == 200:
                return response.json()
            else:
                return None

        except RequestException as e:
            logger.error(f"获取状态失败: {e}")
            return None

    def reload(self) -> bool:
        """
        重载配置

        Returns:
            是否成功重载
        """
        try:
            response = requests.post(
                f"{self.api_base_url}/api/reload",
                timeout=10
            )
            return response.status_code == 200

        except RequestException as e:
            logger.error(f"重载配置失败: {e}")
            return False

    def stop(self) -> bool:
        """
        停止代理服务器

        Returns:
            是否成功停止
        """
        try:
            response = requests.post(
                f"{self.api_base_url}/api/stop",
                timeout=10
            )
            return response.status_code == 200

        except RequestException as e:
            logger.error(f"停止代理失败: {e}")
            return False

    def start_log_stream(self, callback: Callable[[Dict[str, Any]], None]):
        """
        启动日志流订阅（SSE）

        Args:
            callback: 日志回调函数，接收日志条目字典
        """
        if self.log_stream_thread and self.log_stream_thread.is_alive():
            logger.warning("日志流已在运行")
            return

        self.log_stream_stop_flag.clear()

        self.log_stream_thread = threading.Thread(
            target=self._log_stream_worker,
            args=(callback,),
            daemon=True
        )
        self.log_stream_thread.start()

    def stop_log_stream(self):
        """停止日志流订阅"""
        if self.log_stream_thread and self.log_stream_thread.is_alive():
            self.log_stream_stop_flag.set()
            self.log_stream_thread.join(timeout=5)

    def _log_stream_worker(self, callback: Callable[[Dict[str, Any]], None]):
        """
        日志流工作线程（SSE 客户端）

        Args:
            callback: 日志回调函数
        """
        while not self.log_stream_stop_flag.is_set():
            try:
                # 使用 requests 的流式请求
                response = requests.get(
                    f"{self.api_base_url}/api/logs/stream",
                    stream=True,
                    timeout=60
                )

                if response.status_code != 200:
                    logger.error(f"日志流连接失败: {response.status_code}")
                    time.sleep(5)
                    continue

                # 明确指定使用 UTF-8 编码
                response.encoding = 'utf-8'

                # 逐行读取 SSE 数据
                for line in response.iter_lines(decode_unicode=True):
                    if self.log_stream_stop_flag.is_set():
                        break

                    if not line:
                        continue

                    # SSE 格式：data: {...}
                    if line.startswith('data: '):
                        try:
                            json_str = line[6:]  # 跳过 "data: "
                            log_data = json.loads(json_str)
                            callback(log_data)
                        except json.JSONDecodeError as e:
                            # 忽略无法解析的日志行（可能是心跳或格式错误）
                            # logger.debug(f"跳过无法解析的日志: {line[:100]}")
                            continue
                        except Exception as e:
                            logger.error(f"处理日志数据失败: {e}")
                            continue

            except RequestException as e:
                if not self.log_stream_stop_flag.is_set():
                    logger.error(f"日志流连接错误: {e}")
                    time.sleep(5)  # 等待后重连
            except Exception as e:
                logger.error(f"日志流工作线程错误: {e}")
                time.sleep(5)

        logger.info("日志流工作线程已停止")
