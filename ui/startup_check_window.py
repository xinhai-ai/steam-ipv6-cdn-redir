"""
启动检查窗口
显示程序启动时的预检状态
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QProgressBar, QTextEdit, QFrame
)
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont, QPixmap
from ui.theme_manager import get_theme_manager


class StartupCheckWindow(QDialog):
    """启动检查窗口"""

    # 检查完成信号
    check_completed = Signal(bool)  # True: 全部通过, False: 有错误但继续

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Steam CDN Redir - 启动检查")
        self.setFixedSize(650, 600)  # 恢复原始大小
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)

        # 主题管理器
        self.theme = get_theme_manager()

        # 检查结果
        self.admin_check = False
        self.ipv6_check = False
        self.cert_check = False
        self.has_errors = False

        self.init_ui()

    def init_ui(self):
        """初始化 UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 顶部标题区域
        header = QFrame()
        header.setFixedHeight(100)  # 固定高度
        header.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #2196F3, stop:1 #1976D2);
            }
        """)
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(20, 15, 20, 15)
        header_layout.setSpacing(5)

        title = QLabel("Steam CDN IPv6 重定向工具")
        title.setStyleSheet("color: white; font-size: 22px; font-weight: bold;")
        title.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(title)

        subtitle = QLabel("正在进行启动检查...")
        subtitle.setStyleSheet("color: white; font-size: 13px;")
        subtitle.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(subtitle)

        layout.addWidget(header)

        # 内容区域
        content = QFrame()
        bg_color = self.theme.get_background_color('lighter')
        content.setStyleSheet(f"background-color: rgb({bg_color.red()}, {bg_color.green()}, {bg_color.blue()});")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(20, 20, 20, 20)
        content_layout.setSpacing(12)

        # 检查项区域
        self.check_items_layout = QVBoxLayout()
        self.check_items_layout.setSpacing(8)

        # 管理员权限检查
        self.admin_item = self.create_check_item("管理员权限", "检测中...")
        self.check_items_layout.addWidget(self.admin_item)

        # IPv6 连接性检查
        self.ipv6_item = self.create_check_item("IPv6 连接性", "等待中...")
        self.check_items_layout.addWidget(self.ipv6_item)

        # SSL 证书检查
        self.cert_item = self.create_check_item("SSL 证书", "等待中...")
        self.check_items_layout.addWidget(self.cert_item)

        content_layout.addLayout(self.check_items_layout)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFixedHeight(28)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: 1px solid #ccc;
                border-radius: 4px;
                text-align: center;
                font-size: 12px;
                font-weight: bold;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #4CAF50, stop:1 #45a049);
                border-radius: 3px;
            }
        """)
        content_layout.addWidget(self.progress_bar)

        # 详细信息区域
        info_label = QLabel("详细信息:")
        text_color = self.theme.get_text_color()
        info_label.setStyleSheet(f"font-weight: bold; font-size: 12px; margin-top: 5px; color: rgb({text_color.red()}, {text_color.green()}, {text_color.blue()});")
        content_layout.addWidget(info_label)

        self.info_text = QTextEdit()
        self.info_text.setReadOnly(True)
        self.info_text.setMinimumHeight(120)
        self.info_text.setMaximumHeight(150)
        info_bg = self.theme.get_background_color('light')
        border_color = self.theme.get_border_color()
        self.info_text.setStyleSheet(f"""
            QTextEdit {{
                background-color: rgb({info_bg.red()}, {info_bg.green()}, {info_bg.blue()});
                color: rgb({text_color.red()}, {text_color.green()}, {text_color.blue()});
                border: 1px solid rgb({border_color.red()}, {border_color.green()}, {border_color.blue()});
                border-radius: 4px;
                padding: 8px;
                font-family: Consolas, 'Courier New', monospace;
                font-size: 10px;
                line-height: 1.4;
            }}
        """)
        content_layout.addWidget(self.info_text)

        # 底部按钮区域
        button_layout = QHBoxLayout()
        button_layout.setSpacing(10)
        button_layout.addStretch()

        self.continue_btn = QPushButton("继续启动")
        self.continue_btn.setEnabled(False)
        self.continue_btn.setMinimumWidth(120)
        self.continue_btn.setFixedHeight(40)
        self.continue_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                padding: 8px 24px;
                border-radius: 4px;
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #666666;
            }
        """)
        self.continue_btn.clicked.connect(self.on_continue)
        button_layout.addWidget(self.continue_btn)

        self.exit_btn = QPushButton("退出")
        self.exit_btn.setEnabled(False)
        self.exit_btn.setMinimumWidth(100)
        self.exit_btn.setFixedHeight(40)
        self.exit_btn.setStyleSheet("""
            QPushButton {
                background-color: #f44336;
                color: white;
                border: none;
                padding: 8px 24px;
                border-radius: 4px;
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #da190b;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #666666;
            }
        """)
        self.exit_btn.clicked.connect(self.reject)
        button_layout.addWidget(self.exit_btn)

        content_layout.addLayout(button_layout)

        layout.addWidget(content)

    def create_check_item(self, title: str, status: str) -> QFrame:
        """创建检查项"""
        frame = QFrame()
        frame.setMinimumHeight(50)
        item_bg = self.theme.get_background_color('light')
        frame.setStyleSheet(f"""
            QFrame {{
                background-color: rgb({item_bg.red()}, {item_bg.green()}, {item_bg.blue()});
            }}
        """)

        layout = QHBoxLayout(frame)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)

        # 状态图标
        icon_label = QLabel("⏳")
        icon_label.setStyleSheet("font-size: 24px;")
        icon_label.setFixedWidth(35)
        icon_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(icon_label)

        # 标题
        title_label = QLabel(title)
        text_color = self.theme.get_text_color()
        title_label.setStyleSheet(f"font-weight: bold; font-size: 14px; color: rgb({text_color.red()}, {text_color.green()}, {text_color.blue()});")
        title_label.setMinimumWidth(100)
        layout.addWidget(title_label)

        layout.addStretch()

        # 状态文本
        status_label = QLabel(status)
        secondary_color = self.theme.get_text_color('secondary')
        status_label.setStyleSheet(f"color: rgb({secondary_color.red()}, {secondary_color.green()}, {secondary_color.blue()}); font-size: 12px;")
        status_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        layout.addWidget(status_label)

        # 保存引用
        frame.icon_label = icon_label
        frame.status_label = status_label
        frame.title_label = title_label

        return frame

    def update_check_status(self, item: QFrame, status: str, success: bool = None, icon: str = None):
        """更新检查项状态"""
        item.status_label.setText(status)

        if icon:
            item.icon_label.setText(icon)
        elif success is not None:
            if success:
                item.icon_label.setText("✅")
                item.icon_label.setStyleSheet("font-size: 24px;")
                # 成功背景色
                if self.theme.is_dark_mode():
                    success_bg = "rgb(40, 80, 40)"  # 深色模式：深绿色
                else:
                    success_bg = "rgb(232, 245, 233)"  # 浅色模式：浅绿色
                text_color = self.theme.get_text_color()
                item.setStyleSheet(f"""
                    QFrame {{
                        background-color: {success_bg};
                    }}
                """)
                # 更新标题颜色
                item.title_label.setStyleSheet(f"font-weight: bold; font-size: 14px; color: rgb({text_color.red()}, {text_color.green()}, {text_color.blue()});")
            else:
                item.icon_label.setText("❌")
                item.icon_label.setStyleSheet("font-size: 24px;")
                # 失败背景色
                if self.theme.is_dark_mode():
                    error_bg = "rgb(80, 40, 40)"  # 深色模式：深红色
                else:
                    error_bg = "rgb(255, 235, 238)"  # 浅色模式：浅红色
                text_color = self.theme.get_text_color()
                item.setStyleSheet(f"""
                    QFrame {{
                        background-color: {error_bg};
                    }}
                """)
                # 更新标题颜色
                item.title_label.setStyleSheet(f"font-weight: bold; font-size: 14px; color: rgb({text_color.red()}, {text_color.green()}, {text_color.blue()});")

    def add_log(self, message: str, level: str = "INFO"):
        """添加日志"""
        from datetime import datetime

        prefix_map = {
            "INFO": "ℹ️ [信息]",
            "SUCCESS": "✅ [成功]",
            "WARNING": "⚠️ [警告]",
            "ERROR": "❌ [错误]"
        }

        prefix = prefix_map.get(level, "ℹ️ [信息]")
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_line = f"[{timestamp}] {prefix} {message}"

        self.info_text.append(log_line)
        # 自动滚动到底部
        self.info_text.verticalScrollBar().setValue(
            self.info_text.verticalScrollBar().maximum()
        )

    def set_progress(self, value: int):
        """设置进度"""
        self.progress_bar.setValue(value)

    def check_admin(self, is_admin: bool):
        """管理员权限检查结果"""
        self.admin_check = is_admin
        self.set_progress(33)

        if is_admin:
            self.update_check_status(self.admin_item, "已获取", True)
            self.add_log("程序正在以管理员权限运行", "SUCCESS")
        else:
            self.update_check_status(self.admin_item, "未获取（部分功能受限）", False)
            self.add_log("程序未以管理员权限运行，某些功能可能受限", "WARNING")
            self.has_errors = True

    def check_ipv6(self, available: bool, message: str):
        """IPv6 连接性检查结果"""
        self.ipv6_check = available
        self.set_progress(66)

        if available:
            self.update_check_status(self.ipv6_item, "连接正常", True)
            self.add_log(f"IPv6 连接检测通过: {message}", "SUCCESS")
        else:
            self.update_check_status(self.ipv6_item, "连接失败", False)
            self.add_log(f"IPv6 连接检测失败: {message}", "ERROR")
            self.has_errors = True

    def check_certificate(self, installed: bool, message: str):
        """SSL 证书检查结果"""
        self.cert_check = installed
        self.set_progress(100)

        if installed:
            self.update_check_status(self.cert_item, "已安装", True)
            self.add_log(f"SSL 证书已安装: {message}", "SUCCESS")
        else:
            self.update_check_status(self.cert_item, "未安装（HTTPS 功能不可用）", False)
            self.add_log(f"SSL 证书未安装: {message}", "WARNING")
            # 证书未安装不算致命错误，只是警告

    def all_checks_completed(self):
        """所有检查完成"""
        if not self.has_errors:
            self.add_log("所有检查通过，准备启动主程序...", "SUCCESS")
            self.continue_btn.setText("继续启动")
            self.continue_btn.setEnabled(True)

            # 2秒后自动关闭
            QTimer.singleShot(2000, self.on_continue)
        else:
            self.add_log("部分检查未通过，请查看上方详情", "WARNING")
            self.continue_btn.setText("仍然继续")
            self.continue_btn.setEnabled(True)
            self.exit_btn.setEnabled(True)

    def on_continue(self):
        """继续启动"""
        self.check_completed.emit(True)
        self.accept()
