"""
Toast 通知组件
轻量级通知，不打断用户操作
"""

from PySide6.QtWidgets import QLabel, QGraphicsOpacityEffect, QWidget
from PySide6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QColor


class Toast(QLabel):
    """Toast 通知组件"""

    # 通知类型对应的背景色
    TYPE_COLORS = {
        'info': QColor(80, 120, 200),      # 蓝色
        'success': QColor(80, 200, 120),   # 绿色
        'warning': QColor(255, 180, 80),   # 橙色
        'error': QColor(220, 80, 80)       # 红色
    }

    def __init__(self, parent=None):
        super().__init__(parent)

        # 不使用独立窗口，而是作为父组件的子组件
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)  # 鼠标穿透

        # 初始隐藏
        self.hide()

        # 样式
        self.setStyleSheet("""
            QLabel {
                background-color: rgba(50, 50, 50, 230);
                color: white;
                padding: 15px 25px;
                border-radius: 8px;
                font-size: 14px;
                font-weight: bold;
            }
        """)

        self.setAlignment(Qt.AlignCenter)

        # 透明度效果
        self.opacity_effect = QGraphicsOpacityEffect()
        self.setGraphicsEffect(self.opacity_effect)
        self.opacity_effect.setOpacity(0.0)

        # 淡入动画
        self.fade_in_animation = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.fade_in_animation.setDuration(200)
        self.fade_in_animation.setStartValue(0.0)
        self.fade_in_animation.setEndValue(1.0)
        self.fade_in_animation.setEasingCurve(QEasingCurve.InOutQuad)

        # 淡出动画
        self.fade_out_animation = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.fade_out_animation.setDuration(200)
        self.fade_out_animation.setStartValue(1.0)
        self.fade_out_animation.setEndValue(0.0)
        self.fade_out_animation.setEasingCurve(QEasingCurve.InOutQuad)
        self.fade_out_animation.finished.connect(self.hide)

        # 定时器
        self.timer = QTimer()
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.start_fade_out)

    def show_message(self, message: str, message_type: str = 'info', duration: int = 3000):
        """
        显示 Toast 消息

        Args:
            message: 消息内容
            message_type: 消息类型 ('info', 'success', 'warning', 'error')
            duration: 显示时长（毫秒）
        """
        # 停止之前的动画和定时器
        self.fade_in_animation.stop()
        self.fade_out_animation.stop()
        self.timer.stop()

        self.setText(message)

        # 设置颜色
        color = self.TYPE_COLORS.get(message_type, self.TYPE_COLORS['info'])
        self.setStyleSheet(f"""
            QLabel {{
                background-color: rgba({color.red()}, {color.green()}, {color.blue()}, 230);
                color: white;
                padding: 15px 25px;
                border-radius: 8px;
                font-size: 14px;
                font-weight: bold;
            }}
        """)

        # 调整大小
        self.adjustSize()
        self.setMinimumWidth(250)
        self.setMaximumWidth(600)

        # 计算位置（父组件中央偏上）
        if self.parent():
            parent_rect = self.parent().rect()
            x = (parent_rect.width() - self.width()) // 2
            y = 80  # 距离顶部 80px
            self.move(x, y)

            # 确保在最上层
            self.raise_()

        # 显示并开始淡入
        self.show()
        self.fade_in_animation.start()

        # 设置定时器，指定时间后淡出
        self.timer.start(duration)

    def start_fade_out(self):
        """开始淡出动画"""
        self.fade_out_animation.start()


class ToastManager:
    """Toast 管理器，用于在主窗口中显示 Toast"""

    def __init__(self, parent_widget: QWidget):
        """
        初始化 Toast 管理器

        Args:
            parent_widget: 父窗口组件
        """
        self.parent_widget = parent_widget
        self.toast = Toast(parent_widget)

    def show_info(self, message: str, duration: int = 3000):
        """显示信息类型 Toast"""
        self.toast.show_message(message, 'info', duration)

    def show_success(self, message: str, duration: int = 3000):
        """显示成功类型 Toast"""
        self.toast.show_message(message, 'success', duration)

    def show_warning(self, message: str, duration: int = 3000):
        """显示警告类型 Toast"""
        self.toast.show_message(message, 'warning', duration)

    def show_error(self, message: str, duration: int = 3000):
        """显示错误类型 Toast"""
        self.toast.show_message(message, 'error', duration)
