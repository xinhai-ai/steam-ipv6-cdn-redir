"""
CDN 列表组件
展示和管理 CDN 列表
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QHeaderView, QFileDialog, QMessageBox, QProgressDialog, QCheckBox
)
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor
from core.cdn_manager import CDNManager
from ui.toast import ToastManager
from ui.theme_manager import get_theme_manager


class WorkerThread(QThread):
    """工作线程基类"""
    progress = Signal(int)
    finished_signal = Signal(dict)
    error = Signal(str)


class IPv6DetectThread(WorkerThread):
    """IPv6 检测线程"""

    def __init__(self, cdn_manager):
        super().__init__()
        self.cdn_manager = cdn_manager

    def run(self):
        try:
            ipv6_count = self.cdn_manager.refresh_ipv6_status()
            self.finished_signal.emit({'ipv6_count': ipv6_count})
        except Exception as e:
            self.error.emit(str(e))


class LatencyTestThread(WorkerThread):
    """延迟测试线程"""

    def __init__(self, cdn_manager):
        super().__init__()
        self.cdn_manager = cdn_manager

    def run(self):
        try:
            success_count = self.cdn_manager.test_all_latency()
            self.finished_signal.emit({'success_count': success_count})
        except Exception as e:
            self.error.emit(str(e))


class CDNListWidget(QWidget):
    """CDN 列表组件"""

    def __init__(self, cdn_manager: CDNManager, parent_window=None, parent=None):
        super().__init__(parent)
        self.cdn_manager = cdn_manager
        self.parent_window = parent_window
        self.toast_manager = None  # 延迟设置
        self.selected_cdn_domain = None
        self._is_loading = False  # 防止递归加载标志
        self.theme = get_theme_manager()
        self.init_ui()
        self.load_cdn_list()

    def set_toast_manager(self, toast_manager: ToastManager):
        """设置 Toast 管理器"""
        self.toast_manager = toast_manager

    def init_ui(self):
        """初始化 UI"""
        layout = QVBoxLayout(self)

        # 顶部按钮栏
        button_layout = QHBoxLayout()

        self.refresh_ipv6_btn = QPushButton("刷新 IPv6")
        self.refresh_ipv6_btn.clicked.connect(self.refresh_ipv6)
        button_layout.addWidget(self.refresh_ipv6_btn)

        self.test_latency_btn = QPushButton("测速")
        self.test_latency_btn.clicked.connect(self.test_latency)
        button_layout.addWidget(self.test_latency_btn)

        self.import_btn = QPushButton("导入 CDN 列表")
        self.import_btn.clicked.connect(self.import_cdn_list)
        button_layout.addWidget(self.import_btn)

        button_layout.addStretch()

        layout.addLayout(button_layout)

        # CDN 表格（7列）
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "选择", "域名", "名称", "IPv6", "延迟(ms)", "速度", "流量"
        ])

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)  # 速度
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)  # 流量

        layout.addWidget(self.table)

    def load_cdn_list(self):
        """加载 CDN 列表（多选模式）"""
        # 标记正在加载，避免触发信号
        self._is_loading = True

        cdns = self.cdn_manager.get_all_cdns()
        selected_cdns = self.cdn_manager.config_manager.get_selected_cdns()
        selected_domains = {cdn.domain for cdn in selected_cdns}

        self.table.setRowCount(len(cdns))

        for row, (domain, cdn_info) in enumerate(cdns.items()):
            is_selected = domain in selected_domains

            # 复选框（替代按钮）
            checkbox = QCheckBox()
            checkbox.setStyleSheet("QCheckBox { margin-left: 10px; }")

            # 阻塞信号，设置初始状态
            checkbox.blockSignals(True)
            checkbox.setChecked(is_selected)
            checkbox.blockSignals(False)

            # 使用 toggled 信号代替 stateChanged，更加清晰可靠
            # toggled(bool checked) - checked=True 表示选中，False 表示未选中
            checkbox.toggled.connect(
                lambda checked, d=domain: self.toggle_cdn_selection(d, checked)
            )

            # 创建一个容器widget来居中复选框
            checkbox_widget = QWidget()
            checkbox_layout = QHBoxLayout(checkbox_widget)
            checkbox_layout.addWidget(checkbox)
            checkbox_layout.setAlignment(Qt.AlignCenter)
            checkbox_layout.setContentsMargins(0, 0, 0, 0)

            self.table.setCellWidget(row, 0, checkbox_widget)

            # 域名
            domain_item = QTableWidgetItem(cdn_info.domain)
            domain_item.setFlags(domain_item.flags() & ~Qt.ItemIsEditable)
            if is_selected:
                domain_item.setBackground(self.theme.get_cdn_selected_bg())
                domain_item.setForeground(self.theme.get_text_color())
            self.table.setItem(row, 1, domain_item)

            # 名称
            name_item = QTableWidgetItem(cdn_info.name)
            name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
            if is_selected:
                name_item.setBackground(self.theme.get_cdn_selected_bg())
                name_item.setForeground(self.theme.get_text_color())
            self.table.setItem(row, 2, name_item)

            # IPv6 支持
            status_text = ""
            if cdn_info.ipv6_supported:
                status_text = "✓ 支持"
            elif cdn_info.ipv6_supported is False and cdn_info.last_ipv6_check is None:
                status_text = "？ 未测试"
            else:
                status_text = "✗ 不支持"
            ipv6_item = QTableWidgetItem(status_text)
            ipv6_item.setFlags(ipv6_item.flags() & ~Qt.ItemIsEditable)
            if is_selected:
                ipv6_item.setBackground(self.theme.get_cdn_selected_bg())
                ipv6_item.setForeground(self.theme.get_text_color())
            elif cdn_info.ipv6_supported:
                ipv6_item.setBackground(self.theme.get_cdn_ipv6_supported_bg())
                ipv6_item.setForeground(self.theme.get_text_color())
            else:
                ipv6_item.setBackground(self.theme.get_cdn_ipv6_unsupported_bg())
                ipv6_item.setForeground(self.theme.get_text_color())
            self.table.setItem(row, 3, ipv6_item)

            # 延迟
            if cdn_info.latency_ms is not None:
                latency_text = f"{cdn_info.latency_ms:.1f}"
                latency_item = QTableWidgetItem(latency_text)
                if is_selected:
                    latency_item.setBackground(self.theme.get_cdn_selected_bg())
                    latency_item.setForeground(self.theme.get_text_color())
                elif cdn_info.latency_ms < 100:
                    latency_item.setBackground(self.theme.get_cdn_latency_good_bg())
                    latency_item.setForeground(self.theme.get_text_color())
                elif cdn_info.latency_ms < 500:
                    latency_item.setBackground(self.theme.get_cdn_latency_medium_bg())
                    latency_item.setForeground(self.theme.get_text_color())
                else:
                    latency_item.setBackground(self.theme.get_cdn_latency_bad_bg())
                    latency_item.setForeground(self.theme.get_text_color())
            else:
                latency_item = QTableWidgetItem("N/A")
                if is_selected:
                    latency_item.setBackground(self.theme.get_cdn_selected_bg())
                    latency_item.setForeground(self.theme.get_text_color())
            latency_item.setFlags(latency_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row, 4, latency_item)

            # 实时速度（初始为0）
            speed_item = QTableWidgetItem("0 KB/s")
            speed_item.setFlags(speed_item.flags() & ~Qt.ItemIsEditable)
            if is_selected:
                speed_item.setBackground(self.theme.get_cdn_selected_bg())
                speed_item.setForeground(self.theme.get_text_color())
            self.table.setItem(row, 5, speed_item)

            # 累计流量（初始为0）
            traffic_item = QTableWidgetItem("0 B")
            traffic_item.setFlags(traffic_item.flags() & ~Qt.ItemIsEditable)
            if is_selected:
                traffic_item.setBackground(self.theme.get_cdn_selected_bg())
                traffic_item.setForeground(self.theme.get_text_color())
            self.table.setItem(row, 6, traffic_item)

        # 加载完成，清除标志
        self._is_loading = False

    def toggle_cdn_selection(self, domain: str, checked: bool):
        """切换CDN选择（复选框）

        Args:
            domain: CDN域名
            checked: True=选中，False=未选中
        """
        # 阻止重新加载期间的递归调用
        if hasattr(self, '_is_loading') and self._is_loading:
            return

        if checked:
            # 用户勾选了复选框，添加到选中列表
            if self.cdn_manager.config_manager.add_selected_cdn(domain):
                if self.toast_manager:
                    cdn = self.cdn_manager.config_manager.get_cdn(domain)
                    self.toast_manager.show_success(f"已添加 CDN: {cdn.name}")
            else:
                if self.toast_manager:
                    self.toast_manager.show_error("添加 CDN 失败")
        else:
            # 用户取消勾选了复选框，从选中列表移除
            if self.cdn_manager.config_manager.remove_selected_cdn(domain):
                if self.toast_manager:
                    cdn = self.cdn_manager.config_manager.get_cdn(domain)
                    self.toast_manager.show_success(f"已移除 CDN: {cdn.name}")
            else:
                if self.toast_manager:
                    self.toast_manager.show_error("移除 CDN 失败")

        # 如果服务运行中，热重载
        if self.parent_window and hasattr(self.parent_window, 'service_controller'):
            if self.parent_window.service_controller.is_running:
                self.parent_window.service_controller.reload_cdns()

        # 重新加载列表以更新 UI
        self.load_cdn_list()

    def refresh_ipv6(self):
        """刷新 IPv6 状态"""
        self.progress = QProgressDialog("正在检测 IPv6 支持...", "取消", 0, 100, self)
        self.progress.setWindowModality(Qt.WindowModal)
        self.progress.setValue(0)

        self.ipv6_thread = IPv6DetectThread(self.cdn_manager)
        self.ipv6_thread.finished_signal.connect(self.on_ipv6_detect_finished)
        self.ipv6_thread.error.connect(self.on_thread_error)
        self.ipv6_thread.start()

    def on_ipv6_detect_finished(self, result):
        """IPv6 检测完成"""
        self.progress.setValue(100)
        self.progress.close()
        ipv6_count = result.get('ipv6_count', 0)
        if self.toast_manager:
            self.toast_manager.show_success(f"检测完成！找到 {ipv6_count} 个支持 IPv6 的 CDN")
        self.load_cdn_list()

    def test_latency(self):
        """测试延迟"""
        self.progress = QProgressDialog("正在测试延迟...", "取消", 0, 100, self)
        self.progress.setWindowModality(Qt.WindowModal)
        self.progress.setValue(0)

        self.latency_thread = LatencyTestThread(self.cdn_manager)
        self.latency_thread.finished_signal.connect(self.on_latency_test_finished)
        self.latency_thread.error.connect(self.on_thread_error)
        self.latency_thread.start()

    def on_latency_test_finished(self, result):
        """延迟测试完成"""
        self.progress.setValue(100)
        self.progress.close()
        success_count = result.get('success_count', 0)
        if self.toast_manager:
            self.toast_manager.show_success(f"测速完成！成功测试 {success_count} 个 CDN")
        self.load_cdn_list()

    def on_thread_error(self, error_msg):
        """线程错误处理"""
        if hasattr(self, 'progress'):
            self.progress.close()
        if self.toast_manager:
            self.toast_manager.show_error(f"操作失败: {error_msg}")

    def import_cdn_list(self):
        """导入 CDN 列表"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "导入 CDN 列表",
            "",
            "All Supported Files (*.txt *.csv *.json);;Text Files (*.txt);;CSV Files (*.csv);;JSON Files (*.json)"
        )

        if file_path:
            imported_count = self.cdn_manager.import_cdn_list(file_path)
            if imported_count > 0:
                if self.toast_manager:
                    self.toast_manager.show_success(f"已导入 {imported_count} 个 CDN")
                self.load_cdn_list()
                # 自动刷新 IPv6 状态
                self.refresh_ipv6()
            else:
                if self.toast_manager:
                    self.toast_manager.show_warning("未导入任何 CDN")

    def update_cdn_speeds(self, cdn_stats: dict):
        """更新CDN速度显示（从Go后端获取）"""
        for row in range(self.table.rowCount()):
            domain_item = self.table.item(row, 1)
            if not domain_item:
                continue

            domain = domain_item.text()

            if domain in cdn_stats:
                stats = cdn_stats[domain]

                # 更新速度列
                speed_item = self.table.item(row, 5)
                if speed_item:
                    speed_kbps = stats.get('download_speed', 0)
                    if speed_kbps < 1024:
                        speed_text = f"{speed_kbps:.2f} KB/s"
                    else:
                        speed_text = f"{speed_kbps/1024:.2f} MB/s"
                    speed_item.setText(speed_text)

                # 更新流量列
                traffic_item = self.table.item(row, 6)
                if traffic_item:
                    total_bytes = stats.get('total_downloaded', 0)
                    traffic_item.setText(self._format_bytes(total_bytes))

    def _format_bytes(self, bytes_val: int) -> str:
        """格式化字节数"""
        if bytes_val < 1024:
            return f"{bytes_val} B"
        elif bytes_val < 1024 * 1024:
            return f"{bytes_val / 1024:.2f} KB"
        elif bytes_val < 1024 * 1024 * 1024:
            return f"{bytes_val / (1024 * 1024):.2f} MB"
        else:
            return f"{bytes_val / (1024 * 1024 * 1024):.2f} GB"

    def get_selected_cdn_domain(self) -> str:
        """获取选择的 CDN 域名"""
        return self.selected_cdn_domain or ""
