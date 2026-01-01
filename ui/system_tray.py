"""
系统托盘组件
"""

from PySide6.QtWidgets import QSystemTrayIcon, QMenu
from PySide6.QtGui import QIcon, QAction
from PySide6.QtCore import Signal


class SystemTray(QSystemTrayIcon):
    """系统托盘"""

    # 信号
    show_window_signal = Signal()
    start_service_signal = Signal()
    stop_service_signal = Signal()
    quit_app_signal = Signal()

    def __init__(self, parent=None):
        # 使用默认图标（在实际使用时应该提供自定义图标）
        super().__init__(parent)
        self.setToolTip("Steam CDN IPv6 重定向工具")

        self.create_menu()
        self.activated.connect(self.on_activated)

    def create_menu(self):
        """创建托盘菜单"""
        menu = QMenu()

        # 显示主窗口
        show_action = QAction("显示主窗口", self)
        show_action.triggered.connect(self.show_window_signal.emit)
        menu.addAction(show_action)

        menu.addSeparator()

        # 启动服务
        self.start_action = QAction("启动服务", self)
        self.start_action.triggered.connect(self.start_service_signal.emit)
        menu.addAction(self.start_action)

        # 停止服务
        self.stop_action = QAction("停止服务", self)
        self.stop_action.triggered.connect(self.stop_service_signal.emit)
        self.stop_action.setEnabled(False)
        menu.addAction(self.stop_action)

        menu.addSeparator()

        # 退出
        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self.quit_app_signal.emit)
        menu.addAction(quit_action)

        self.setContextMenu(menu)

    def on_activated(self, reason):
        """托盘图标激活事件"""
        if reason == QSystemTrayIcon.DoubleClick:
            self.show_window_signal.emit()

    def update_service_status(self, is_running: bool):
        """
        更新服务状态

        Args:
            is_running: 服务是否正在运行
        """
        self.start_action.setEnabled(not is_running)
        self.stop_action.setEnabled(is_running)

        if is_running:
            self.setToolTip("Steam CDN IPv6 重定向工具 - 运行中")
        else:
            self.setToolTip("Steam CDN IPv6 重定向工具 - 已停止")
