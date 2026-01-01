"""
日志窗口组件
显示实时日志信息
"""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QPlainTextEdit, QPushButton, QHBoxLayout
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from network.transparent_proxy import log_queue


class LogWidget(QWidget):
    """日志窗口组件"""

    # 日志级别颜色映射
    LEVEL_COLORS = {
        'INFO': QColor(200, 200, 200),  # 灰色
        'SUCCESS': QColor(100, 200, 100),  # 绿色
        'WARNING': QColor(255, 200, 100),  # 橙色
        'ERROR': QColor(255, 100, 100),  # 红色
        'DEBUG': QColor(150, 150, 200)  # 蓝色
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

        # 定时器，用于检查日志队列
        self.log_timer = QTimer()
        self.log_timer.timeout.connect(self.process_log_queue)
        self.log_timer.start(100)  # 每 100ms 检查一次

    def init_ui(self):
        """初始化 UI"""
        layout = QVBoxLayout(self)

        # 日志文本框
        self.text_edit = QPlainTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setMaximumBlockCount(1000)  # 最多保留 1000 行
        layout.addWidget(self.text_edit)

        # 底部按钮栏
        button_layout = QHBoxLayout()

        self.clear_btn = QPushButton("清空日志")
        self.clear_btn.clicked.connect(self.clear_logs)
        button_layout.addWidget(self.clear_btn)

        self.save_btn = QPushButton("保存日志")
        self.save_btn.clicked.connect(self.save_logs)
        button_layout.addWidget(self.save_btn)

        button_layout.addStretch()

        layout.addLayout(button_layout)

    def process_log_queue(self):
        """处理日志队列"""
        while not log_queue.empty():
            log_entry = log_queue.get()
            self.append_log(log_entry)

    def append_log(self, log_entry: dict):
        """
        添加日志（显示CDN域名）

        Args:
            log_entry: 日志条目 {'timestamp': datetime, 'level': str, 'message': str, 'cdn_domain': str (optional)}
        """
        timestamp = log_entry.get('timestamp')
        level = log_entry.get('level', 'INFO')
        message = log_entry.get('message', '')
        cdn_domain = log_entry.get('cdn_domain', '')

        # 格式化时间
        if timestamp:
            time_str = timestamp.strftime('%H:%M:%S')
        else:
            time_str = '??:??:??'

        # 构造日志文本：[时间] [CDN] [级别] 消息 或 [时间] [级别] 消息
        if cdn_domain:
            log_text = f"[{time_str}] [{cdn_domain}] [{level}] {message}"
        else:
            log_text = f"[{time_str}] [{level}] {message}"

        # 设置颜色
        cursor = self.text_edit.textCursor()
        cursor.movePosition(QTextCursor.End)

        text_format = QTextCharFormat()
        text_format.setForeground(self.LEVEL_COLORS.get(level, QColor(255, 255, 255)))

        cursor.insertText(log_text + '\n', text_format)

        # 自动滚动到底部
        self.text_edit.setTextCursor(cursor)
        self.text_edit.ensureCursorVisible()

    def clear_logs(self):
        """清空日志"""
        self.text_edit.clear()

    def save_logs(self):
        """保存日志到文件"""
        from PySide6.QtWidgets import QFileDialog
        from datetime import datetime

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "保存日志文件",
            f"steam_cdn_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            "Text Files (*.txt);;All Files (*)"
        )

        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(self.text_edit.toPlainText())
                self.append_log({
                    'timestamp': datetime.now(),
                    'level': 'SUCCESS',
                    'message': f'日志已保存到: {file_path}'
                })
            except Exception as e:
                self.append_log({
                    'timestamp': datetime.now(),
                    'level': 'ERROR',
                    'message': f'保存日志失败: {e}'
                })
