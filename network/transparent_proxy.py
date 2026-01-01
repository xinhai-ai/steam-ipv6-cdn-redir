"""
日志队列模块
提供日志队列和日志发送函数，供其他模块使用
"""

import queue
from datetime import datetime


# 全局日志队列，用于向 UI 传递日志
log_queue = queue.Queue()


def log_to_ui(message: str, level: str = 'INFO'):
    """
    向 UI 发送日志

    Args:
        message: 日志消息
        level: 日志级别
    """
    log_queue.put({
        'timestamp': datetime.now(),
        'level': level,
        'message': message
    })
