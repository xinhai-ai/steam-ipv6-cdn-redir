"""
主窗口
整合所有 UI 组件
"""

import threading

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QStatusBar, QMessageBox, QApplication, QMenuBar, QFrame
)
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QCloseEvent, QCursor

from core.cdn_manager import CDNManager
from core.service_controller import ServiceController
from ui.cdn_list_widget import CDNListWidget
from ui.log_widget import LogWidget
from ui.toast import ToastManager
from ui.settings_dialog import SettingsDialog
from utils.certificate_manager import CertificateManager


class MainWindow(QMainWindow):
    """主窗口"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Steam CDN IPv6 重定向工具")
        self.setGeometry(100, 100, 1200, 800)

        # 初始化核心组件
        self.cdn_manager = CDNManager()
        self.service_controller = ServiceController(self.cdn_manager)
        self.cert_manager = CertificateManager("ca.crt")

        # 初始化 Toast 管理器
        self.toast_manager = None  # 稍后在 UI 初始化后创建

        # 初始化 UI
        self.init_ui()

        # 创建 Toast 管理器（需要在 UI 初始化后）
        self.toast_manager = ToastManager(self)

        # 设置 Toast 管理器到子组件
        self.cdn_list_widget.set_toast_manager(self.toast_manager)

        # 定时器 - 更新速度显示
        self.speed_timer = QTimer()
        self.speed_timer.timeout.connect(self.update_speed_display)
        self.speed_timer.start(1000)  # 每秒更新

        # 定时器 - 更新证书状态（每30秒检查一次）
        self.cert_timer = QTimer()
        self.cert_timer.timeout.connect(self.update_cert_status)
        self.cert_timer.start(30000)  # 每30秒更新

        # 更新状态
        self.update_ui_state()
        self.update_cert_status()  # 初始化证书状态

    def init_ui(self):
        """初始化 UI"""
        # 创建菜单栏
        self.create_menu_bar()

        # 中心部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)

        # 顶部控制栏
        control_layout = QHBoxLayout()

        self.start_btn = QPushButton("启动服务")
        self.start_btn.clicked.connect(self.start_service)
        control_layout.addWidget(self.start_btn)

        self.stop_btn = QPushButton("停止服务")
        self.stop_btn.clicked.connect(self.stop_service)
        self.stop_btn.setEnabled(False)
        control_layout.addWidget(self.stop_btn)

        control_layout.addStretch()

        # 证书状态显示
        cert_frame = QFrame()
        cert_frame.setFrameShape(QFrame.StyledPanel)
        cert_frame.setStyleSheet("""
            QFrame {
                background-color: #f0f0f0;
                padding: 2px 8px;
            }
        """)
        cert_layout = QHBoxLayout(cert_frame)
        cert_layout.setContentsMargins(5, 2, 5, 2)

        cert_layout.addWidget(QLabel("证书:"))
        self.cert_status_label = QLabel("检测中...")
        self.cert_status_label.setStyleSheet("font-weight: bold;")
        cert_layout.addWidget(self.cert_status_label)

        # 添加点击事件，点击跳转到设置
        cert_frame.setCursor(QCursor(Qt.PointingHandCursor))
        cert_frame.mousePressEvent = lambda event: self.open_cert_settings()
        cert_frame.setToolTip("点击打开证书设置")

        control_layout.addWidget(cert_frame)
        control_layout.addSpacing(10)

        # 速度显示
        speed_layout = QHBoxLayout()
        speed_layout.addWidget(QLabel("当前速度:"))
        self.speed_label = QLabel("0 KB/s")
        self.speed_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        speed_layout.addWidget(self.speed_label)

        speed_layout.addSpacing(20)

        speed_layout.addWidget(QLabel("累计下载:"))
        self.total_download_label = QLabel("0 B")
        self.total_download_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        speed_layout.addWidget(self.total_download_label)

        control_layout.addLayout(speed_layout)

        main_layout.addLayout(control_layout)

        # CDN 列表
        self.cdn_list_widget = CDNListWidget(self.cdn_manager, self)
        main_layout.addWidget(self.cdn_list_widget, stretch=3)

        # 日志窗口
        self.log_widget = LogWidget()
        main_layout.addWidget(self.log_widget, stretch=2)

        # 状态栏
        self.statusBar().showMessage("就绪")

    def create_menu_bar(self):
        """创建菜单栏"""
        menu_bar = self.menuBar()

        # 文件菜单
        file_menu = menu_bar.addMenu("文件")

        # 设置
        settings_action = file_menu.addAction("设置")
        settings_action.setShortcut("Ctrl+,")
        settings_action.triggered.connect(self.open_settings)

        file_menu.addSeparator()

        # 退出
        exit_action = file_menu.addAction("退出")
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.quit_application)

        # 帮助菜单
        help_menu = menu_bar.addMenu("帮助")

        # 关于
        about_action = help_menu.addAction("关于")
        about_action.triggered.connect(self.show_about)

    def start_service(self):
        """启动服务"""
        # 获取选择的 CDN
        selected_cdn = self.cdn_manager.get_selected_cdn()
        if not selected_cdn:
            self.toast_manager.show_warning("请先选择一个 CDN！")
            return

        if not selected_cdn.ipv6_supported:
            self.toast_manager.show_error(f"选择的 CDN 不支持 IPv6！请刷新后选择其他 CDN。")
            return

        # 禁用启动按钮，防止重复点击（但不启用停止按钮，要等启动成功）
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.toast_manager.show_info("正在启动服务，请稍候...")
        self.statusBar().showMessage("正在启动服务...")

        # 在独立线程中启动服务，避免阻塞 UI
        def start_thread():
            success = self.service_controller.start()

            # 使用 QTimer 在主线程中更新 UI
            QTimer.singleShot(0, lambda: self._on_start_complete(success, selected_cdn))

        threading.Thread(target=start_thread, daemon=True).start()

    def _on_start_complete(self, success: bool, selected_cdn):
        """启动完成回调（在主线程中执行）"""
        print(f"[DEBUG] _on_start_complete called: success={success}")  # 调试日志

        if success:
            # 启动成功 - 直接设置按钮状态
            print(f"[DEBUG] Setting buttons: start=False, stop=True")  # 调试日志
            self.start_btn.setEnabled(False)
            self.stop_btn.setEnabled(True)
            self.statusBar().showMessage(f"服务运行中 - CDN: {selected_cdn.domain}")
            self.toast_manager.show_success(f"服务已启动：{selected_cdn.name}")
        else:
            # 启动失败 - 重新启用启动按钮
            print(f"[DEBUG] Setting buttons: start=True, stop=False")  # 调试日志
            self.start_btn.setEnabled(True)
            self.stop_btn.setEnabled(False)
            self.toast_manager.show_error("启动服务失败！请查看日志了解详情。")

    def stop_service(self):
        """停止服务"""
        if self.service_controller.stop():
            # 停止成功 - 直接设置按钮状态
            self.start_btn.setEnabled(True)
            self.stop_btn.setEnabled(False)
            self.statusBar().showMessage("服务已停止")
            self.toast_manager.show_info("服务已停止")
        else:
            self.toast_manager.show_error("停止服务失败！请查看日志了解详情。")

    def update_speed_display(self):
        """更新速度显示（定时器1秒调用）"""
        if self.service_controller.is_running:
            # 从 Go API 获取状态
            status = self.service_controller.get_status()

            # 更新速度显示
            self.speed_label.setText(status.get('combined_speed', '0 KB/s'))

            # 更新累计下载量
            self.total_download_label.setText(status.get('total_downloaded', '0 B'))

            # 更新CDN列表的速度显示
            cdn_stats = status.get('cdn_stats', {})
            if cdn_stats and hasattr(self, 'cdn_list_widget'):
                self.cdn_list_widget.update_cdn_speeds(cdn_stats)
        else:
            self.speed_label.setText("0 KB/s")
            self.total_download_label.setText("0 B")

    def update_ui_state(self):
        """更新 UI 状态"""
        is_running = self.service_controller.is_running

        self.start_btn.setEnabled(not is_running)
        self.stop_btn.setEnabled(is_running)

    def update_cert_status(self):
        """更新证书状态显示"""
        is_installed, message = self.cert_manager.is_certificate_installed()

        if is_installed:
            self.cert_status_label.setText("✅ 已安装")
            self.cert_status_label.setStyleSheet("font-weight: bold; color: #4CAF50;")
        else:
            self.cert_status_label.setText("❌ 未安装")
            self.cert_status_label.setStyleSheet("font-weight: bold; color: #F44336;")

    def quit_application(self):
        """退出应用程序"""
        if self.service_controller.is_running:
            reply = QMessageBox.question(
                self, '确认退出',
                '服务正在运行，是否停止并退出？',
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                self.service_controller.stop()
                QApplication.quit()
            else:
                return
        else:
            QApplication.quit()

    def open_settings(self):
        """打开设置对话框"""
        dialog = SettingsDialog(self.cdn_manager, 0, self)
        if dialog.exec():
            self.toast_manager.show_success("设置已保存")
            # 保存后刷新证书状态
            self.update_cert_status()

    def open_cert_settings(self):
        """打开证书设置页面"""
        # 打开设置对话框，并切换到证书选项卡（索引为3）
        dialog = SettingsDialog(self.cdn_manager, 3, self)
        if dialog.exec():
            self.toast_manager.show_success("设置已保存")
            # 保存后刷新证书状态
            self.update_cert_status()

    def show_about(self):
        """显示关于对话框"""
        QMessageBox.about(
            self,
            "关于",
            "<h3>Steam CDN IPv6 重定向工具</h3>"
            "<p>版本：1.0.0</p>"
            "<p>一个专为 IPv6 环境设计的 Steam CDN 重定向工具。</p>"
            "<p>适用于校园网 IPv6 免流等场景。</p>"
            "<hr>"
            "<p>© 2025 Steam CDN Redirector</p>"
            "<p>使用热情 ❤ 与 Golang 以及 PySide6 构建</p>"
        )

    def closeEvent(self, event: QCloseEvent):
        """窗口关闭事件"""
        # 直接退出程序
        self.quit_application()
        event.accept()

    def __del__(self):
        """析构函数"""
        if hasattr(self, 'service_controller') and self.service_controller.is_running:
            self.service_controller.stop()
