"""
首次运行提示对话框
显示重要使用提示，需要读秒5秒后才能关闭
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from ui.theme_manager import get_theme_manager


class FirstRunDialog(QDialog):
    """首次运行提示对话框"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("重要提示 - 首次运行")
        self.setFixedSize(600, 400)
        self.setWindowFlags(Qt.Dialog | Qt.WindowTitleHint | Qt.CustomizeWindowHint)

        # 主题管理器
        self.theme = get_theme_manager()

        # 倒计时
        self.countdown = 5

        self.init_ui()
        self.start_countdown()

    def init_ui(self):
        """初始化 UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 顶部标题区域
        header = QFrame()
        header.setFixedHeight(80)
        header.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #FF9800, stop:1 #F57C00);
            }
        """)
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(20, 15, 20, 15)
        header_layout.setSpacing(5)

        title = QLabel("⚠️ 重要提示")
        title.setStyleSheet("color: white; font-size: 24px; font-weight: bold;")
        title.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(title)

        subtitle = QLabel("首次运行 - 请仔细阅读")
        subtitle.setStyleSheet("color: white; font-size: 13px;")
        subtitle.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(subtitle)

        layout.addWidget(header)

        # 内容区域
        content = QFrame()
        bg_color = self.theme.get_background_color('lighter')
        content.setStyleSheet(f"background-color: rgb({bg_color.red()}, {bg_color.green()}, {bg_color.blue()});")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(30, 30, 30, 30)
        content_layout.setSpacing(20)

        # 提示信息1
        tip1_frame = self.create_tip_frame(
            "🌐 IPv6 专用",
            "本程序仅支持 IPv6 网络转发",
            "IPv4 连接将无法使用，请确保您的网络环境支持 IPv6"
        )
        content_layout.addWidget(tip1_frame)

        # 提示信息2
        tip2_frame = self.create_tip_frame(
            "🎓 校园网/教育网用户",
            "可以尝试国际 CDN ",
            "如果国内 CDN（白山云、阿里云等）无法正常工作，\n建议尝试国际 CDN（Fastly、Google、Akamai 等），\n可能会获得更好的下载速度"
        )
        content_layout.addWidget(tip2_frame)

        content_layout.addStretch()

        # 底部按钮
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        self.ok_button = QPushButton(f"我已了解 ({self.countdown}s)")
        self.ok_button.setEnabled(False)
        self.ok_button.setMinimumWidth(180)
        self.ok_button.setFixedHeight(45)
        self.ok_button.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                padding: 10px 30px;
                border-radius: 6px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover:enabled {
                background-color: #45a049;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #666666;
            }
        """)
        self.ok_button.clicked.connect(self.accept)
        button_layout.addWidget(self.ok_button)

        button_layout.addStretch()
        content_layout.addLayout(button_layout)

        layout.addWidget(content)

    def create_tip_frame(self, icon_text: str, title: str, content: str) -> QFrame:
        """创建提示框"""
        frame = QFrame()
        # 警告框背景色
        if self.theme.is_dark_mode():
            tip_bg = "rgb(80, 70, 50)"  # 深色模式：深色警告背景
        else:
            tip_bg = "rgb(255, 249, 230)"  # 浅色模式：浅色警告背景
        frame.setStyleSheet(f"""
            QFrame {{
                background-color: {tip_bg};
                border-radius: 8px;
                padding: 15px;
            }}
        """)

        layout = QVBoxLayout(frame)
        layout.setSpacing(10)

        # 图标和标题
        header_layout = QHBoxLayout()

        icon_label = QLabel(icon_text)
        icon_label.setStyleSheet("font-size: 20px;")
        header_layout.addWidget(icon_label)

        title_label = QLabel(title)
        warning_color = self.theme.get_warning_color()
        title_label.setStyleSheet(f"font-weight: bold; font-size: 15px; color: rgb({warning_color.red()}, {warning_color.green()}, {warning_color.blue()});")
        header_layout.addWidget(title_label)

        header_layout.addStretch()
        layout.addLayout(header_layout)

        # 内容
        content_label = QLabel(content)
        text_color = self.theme.get_text_color('secondary')
        content_label.setStyleSheet(f"font-size: 12px; color: rgb({text_color.red()}, {text_color.green()}, {text_color.blue()}); line-height: 1.6;")
        content_label.setWordWrap(True)
        layout.addWidget(content_label)

        return frame

    def start_countdown(self):
        """开始倒计时"""
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_countdown)
        self.timer.start(1000)  # 每秒更新一次

    def update_countdown(self):
        """更新倒计时"""
        self.countdown -= 1

        if self.countdown > 0:
            self.ok_button.setText(f"我已了解 ({self.countdown}s)")
        else:
            self.ok_button.setText("我已了解")
            self.ok_button.setEnabled(True)
            self.timer.stop()
