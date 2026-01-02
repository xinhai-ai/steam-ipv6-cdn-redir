"""
主题管理器
检测系统主题并提供自适应颜色
"""

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor, QPalette
from PySide6.QtCore import QObject, Signal


class ThemeManager(QObject):
    """主题管理器"""

    # 主题切换信号
    theme_changed = Signal(bool)  # True=深色, False=浅色

    def __init__(self):
        super().__init__()
        self._is_dark_mode = self.detect_dark_mode()

    @staticmethod
    def detect_dark_mode() -> bool:
        """检测是否为深色模式"""
        app = QApplication.instance()
        if app is None:
            return False

        palette = app.palette()
        # 检查窗口背景色的亮度来判断是否为深色模式
        bg_color = palette.color(QPalette.Window)
        # 使用感知亮度公式：(0.299*R + 0.587*G + 0.114*B)
        brightness = (0.299 * bg_color.red() +
                     0.587 * bg_color.green() +
                     0.114 * bg_color.blue())
        return brightness < 128  # 亮度小于128认为是深色模式

    def is_dark_mode(self) -> bool:
        """返回当前是否为深色模式"""
        return self._is_dark_mode

    def refresh(self):
        """刷新主题检测"""
        old_mode = self._is_dark_mode
        self._is_dark_mode = self.detect_dark_mode()
        if old_mode != self._is_dark_mode:
            self.theme_changed.emit(self._is_dark_mode)

    # ===== 颜色定义 =====

    def get_background_color(self, emphasis: str = 'normal') -> QColor:
        """
        获取背景色

        Args:
            emphasis: 'normal', 'light', 'lighter'
        """
        if self._is_dark_mode:
            if emphasis == 'light':
                return QColor(60, 60, 60)
            elif emphasis == 'lighter':
                return QColor(80, 80, 80)
            else:
                return QColor(40, 40, 40)
        else:
            if emphasis == 'light':
                return QColor(245, 245, 245)
            elif emphasis == 'lighter':
                return QColor(255, 255, 255)
            else:
                return QColor(240, 240, 240)

    def get_text_color(self, emphasis: str = 'normal') -> QColor:
        """
        获取文本颜色

        Args:
            emphasis: 'normal', 'secondary', 'disabled'
        """
        if self._is_dark_mode:
            if emphasis == 'secondary':
                return QColor(180, 180, 180)
            elif emphasis == 'disabled':
                return QColor(120, 120, 120)
            else:
                return QColor(240, 240, 240)
        else:
            if emphasis == 'secondary':
                return QColor(100, 100, 100)
            elif emphasis == 'disabled':
                return QColor(150, 150, 150)
            else:
                return QColor(0, 0, 0)

    def get_success_color(self) -> QColor:
        """获取成功状态颜色（绿色）"""
        if self._is_dark_mode:
            return QColor(100, 220, 120)  # 亮绿色
        else:
            return QColor(76, 175, 80)  # 深绿色

    def get_error_color(self) -> QColor:
        """获取错误状态颜色（红色）"""
        if self._is_dark_mode:
            return QColor(255, 120, 120)  # 亮红色
        else:
            return QColor(244, 67, 54)  # 深红色

    def get_warning_color(self) -> QColor:
        """获取警告状态颜色（橙色）"""
        if self._is_dark_mode:
            return QColor(255, 200, 100)  # 亮橙色
        else:
            return QColor(255, 107, 53)  # 深橙色

    def get_info_color(self) -> QColor:
        """获取信息状态颜色（蓝色）"""
        if self._is_dark_mode:
            return QColor(100, 180, 255)  # 亮蓝色
        else:
            return QColor(33, 150, 243)  # 深蓝色

    def get_selection_color(self) -> QColor:
        """获取选中项背景色"""
        if self._is_dark_mode:
            return QColor(80, 120, 180, 150)  # 半透明蓝色
        else:
            return QColor(230, 255, 230)  # 浅绿色

    def get_hover_color(self) -> QColor:
        """获取悬停背景色"""
        if self._is_dark_mode:
            return QColor(70, 70, 70)
        else:
            return QColor(220, 220, 220)

    def get_border_color(self) -> QColor:
        """获取边框颜色"""
        if self._is_dark_mode:
            return QColor(80, 80, 80)
        else:
            return QColor(200, 200, 200)

    # ===== CDN表格专用颜色 =====

    def get_cdn_selected_bg(self) -> QColor:
        """CDN已选中行背景色"""
        if self._is_dark_mode:
            return QColor(60, 80, 60)  # 深绿色调
        else:
            return QColor(230, 255, 230)  # 浅绿色

    def get_cdn_ipv6_supported_bg(self) -> QColor:
        """CDN支持IPv6背景色"""
        if self._is_dark_mode:
            return QColor(50, 100, 50)  # 深绿色
        else:
            return QColor(200, 255, 200)  # 亮绿色

    def get_cdn_ipv6_unsupported_bg(self) -> QColor:
        """CDN不支持IPv6背景色"""
        if self._is_dark_mode:
            return QColor(100, 50, 50)  # 深红色
        else:
            return QColor(255, 200, 200)  # 亮红色

    def get_cdn_latency_good_bg(self) -> QColor:
        """CDN延迟良好背景色（<100ms）"""
        if self._is_dark_mode:
            return QColor(50, 100, 50)
        else:
            return QColor(200, 255, 200)

    def get_cdn_latency_medium_bg(self) -> QColor:
        """CDN延迟中等背景色（100-500ms）"""
        if self._is_dark_mode:
            return QColor(100, 100, 50)
        else:
            return QColor(255, 255, 200)

    def get_cdn_latency_bad_bg(self) -> QColor:
        """CDN延迟较差背景色（>500ms）"""
        if self._is_dark_mode:
            return QColor(100, 50, 50)
        else:
            return QColor(255, 200, 200)

    # ===== 日志颜色 =====

    def get_log_color(self, level: str) -> QColor:
        """
        获取日志级别对应的颜色

        Args:
            level: 'INFO', 'SUCCESS', 'WARNING', 'ERROR', 'DEBUG'
        """
        if self._is_dark_mode:
            colors = {
                'INFO': QColor(200, 200, 200),     # 浅灰色
                'SUCCESS': QColor(100, 220, 120),  # 亮绿色
                'WARNING': QColor(255, 200, 100),  # 亮橙色
                'ERROR': QColor(255, 120, 120),    # 亮红色
                'DEBUG': QColor(150, 180, 255)     # 亮蓝色
            }
        else:
            colors = {
                'INFO': QColor(100, 100, 100),     # 深灰色
                'SUCCESS': QColor(60, 160, 80),    # 深绿色
                'WARNING': QColor(200, 130, 50),   # 深橙色
                'ERROR': QColor(200, 50, 50),      # 深红色
                'DEBUG': QColor(80, 100, 180)      # 深蓝色
            }
        return colors.get(level, colors['INFO'])

    # ===== 样式表生成器 =====

    def get_list_widget_stylesheet(self) -> str:
        """获取QListWidget样式表"""
        bg = self.get_background_color('lighter')
        text = self.get_text_color()
        selection = self.get_info_color()
        border = self.get_border_color()

        return f"""
            QListWidget {{
                border: 1px solid rgb({border.red()}, {border.green()}, {border.blue()});
                border-radius: 3px;
                background-color: rgb({bg.red()}, {bg.green()}, {bg.blue()});
                color: rgb({text.red()}, {text.green()}, {text.blue()});
            }}
            QListWidget::item {{
                padding: 5px;
            }}
            QListWidget::item:selected {{
                background-color: rgb({selection.red()}, {selection.green()}, {selection.blue()});
                color: white;
            }}
        """

    def get_text_edit_stylesheet(self) -> str:
        """获取QTextEdit样式表"""
        bg = self.get_background_color('light')
        text = self.get_text_color()

        return f"""
            QTextEdit {{
                background-color: rgb({bg.red()}, {bg.green()}, {bg.blue()});
                color: rgb({text.red()}, {text.green()}, {text.blue()});
                padding: 5px;
            }}
        """

    def get_label_stylesheet(self, emphasis: str = 'secondary') -> str:
        """获取QLabel样式表"""
        color = self.get_text_color(emphasis)
        return f"color: rgb({color.red()}, {color.green()}, {color.blue()});"

    def get_frame_stylesheet(self) -> str:
        """获取QFrame样式表"""
        bg = self.get_background_color('light')
        return f"""
            QFrame {{
                background-color: rgb({bg.red()}, {bg.green()}, {bg.blue()});
                padding: 2px 8px;
            }}
        """


# 全局主题管理器实例
_theme_manager = None


def get_theme_manager() -> ThemeManager:
    """获取全局主题管理器实例"""
    global _theme_manager
    if _theme_manager is None:
        _theme_manager = ThemeManager()
    return _theme_manager
