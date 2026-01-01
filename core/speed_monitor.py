"""
速度监控模块
监控实时上传和下载速度，支持高并发场景
"""

import time
import threading
from collections import deque
from typing import Tuple, Optional, Dict


class SpeedMonitor:
    """速度监控器（线程安全，支持高并发）"""

    def __init__(self, history_size: int = 60):
        """
        初始化速度监控器

        Args:
            history_size: 保留的历史记录数量（秒）
        """
        # 下载统计
        self.download_bytes = 0
        self.download_speed = 0.0  # KB/s
        self.total_downloaded = 0  # 累计下载量（字节）

        # 上传统计
        self.upload_bytes = 0
        self.upload_speed = 0.0  # KB/s
        self.total_uploaded = 0  # 累计上传量（字节）

        # 历史记录
        self.download_history = deque(maxlen=history_size)
        self.upload_history = deque(maxlen=history_size)

        # 线程锁
        self._lock = threading.Lock()
        self._last_update = time.time()

    def record_download(self, content_length: int):
        """
        记录下载数据量（线程安全）

        Args:
            content_length: 数据量（字节）
        """
        with self._lock:
            self.download_bytes += content_length
            self.total_downloaded += content_length

    def record_upload(self, content_length: int):
        """
        记录上传数据量（线程安全）

        Args:
            content_length: 数据量（字节）
        """
        with self._lock:
            self.upload_bytes += content_length
            self.total_uploaded += content_length

    def record_request(self, content_length: int):
        """
        记录一次请求的数据量（兼容旧接口，默认为下载）

        Args:
            content_length: 数据量（字节）
        """
        self.record_download(content_length)

    def calculate_speed(self) -> Tuple[float, float]:
        """
        计算当前速度（KB/s）
        应该每秒调用一次

        Returns:
            (下载速度, 上传速度) KB/s
        """
        with self._lock:
            now = time.time()
            elapsed = now - self._last_update

            if elapsed >= 1.0:
                # 计算下载速度（KB/s）
                download_speed = (self.download_bytes / elapsed) / 1024
                self.download_speed = download_speed

                # 计算上传速度（KB/s）
                upload_speed = (self.upload_bytes / elapsed) / 1024
                self.upload_speed = upload_speed

                # 记录历史
                self.download_history.append((now, download_speed))
                self.upload_history.append((now, upload_speed))

                # 重置计数器
                self.download_bytes = 0
                self.upload_bytes = 0
                self._last_update = now

        return self.download_speed, self.upload_speed

    def get_current_speed(self) -> Tuple[float, float]:
        """
        获取当前速度（KB/s）

        Returns:
            (下载速度, 上传速度) KB/s
        """
        return self.download_speed, self.upload_speed

    def get_speed_history(self) -> Dict[str, list]:
        """
        获取速度历史记录

        Returns:
            {'download': [(timestamp, speed), ...], 'upload': [(timestamp, speed), ...]}
        """
        return {
            'download': list(self.download_history),
            'upload': list(self.upload_history)
        }

    def get_total_downloaded(self) -> Tuple[float, str]:
        """
        获取累计下载量

        Returns:
            (数值, 单位) 例如: (5.2, 'MB')
        """
        with self._lock:
            total = self.total_downloaded

        if total < 1024:
            return (total, 'B')
        elif total < 1024 * 1024:
            return (total / 1024, 'KB')
        elif total < 1024 * 1024 * 1024:
            return (total / (1024 * 1024), 'MB')
        else:
            return (total / (1024 * 1024 * 1024), 'GB')

    def get_total_uploaded(self) -> Tuple[float, str]:
        """
        获取累计上传量

        Returns:
            (数值, 单位) 例如: (5.2, 'MB')
        """
        with self._lock:
            total = self.total_uploaded

        if total < 1024:
            return (total, 'B')
        elif total < 1024 * 1024:
            return (total / 1024, 'KB')
        elif total < 1024 * 1024 * 1024:
            return (total / (1024 * 1024), 'MB')
        else:
            return (total / (1024 * 1024 * 1024), 'GB')

    def get_total_traffic(self) -> Tuple[Tuple[float, str], Tuple[float, str]]:
        """
        获取总流量统计

        Returns:
            (下载量, 上传量)
        """
        return self.get_total_downloaded(), self.get_total_uploaded()

    def reset(self):
        """重置所有统计数据"""
        with self._lock:
            self.download_bytes = 0
            self.upload_bytes = 0
            self.download_speed = 0.0
            self.upload_speed = 0.0
            self.download_history.clear()
            self.upload_history.clear()
            self._last_update = time.time()
            self.total_downloaded = 0
            self.total_uploaded = 0

    def format_speed(self, speed_kbps: Optional[float] = None, direction: str = 'download') -> str:
        """
        格式化速度显示

        Args:
            speed_kbps: 速度（KB/s），None 则使用当前速度
            direction: 方向 'download' 或 'upload'

        Returns:
            格式化的速度字符串，例如 "5.2 MB/s"
        """
        if speed_kbps is None:
            if direction == 'download':
                speed_kbps = self.download_speed
            else:
                speed_kbps = self.upload_speed

        if speed_kbps < 1024:
            return f"{speed_kbps:.2f} KB/s"
        else:
            return f"{speed_kbps / 1024:.2f} MB/s"

    def format_combined_speed(self) -> str:
        """
        格式化组合速度显示

        Returns:
            格式化的速度字符串，例如 "↓ 5.2 MB/s ↑ 1.5 MB/s"
        """
        download_str = self.format_speed(direction='download')
        upload_str = self.format_speed(direction='upload')
        return f"↓ {download_str} ↑ {upload_str}"

