"""
CDN 列表组件
展示和管理 CDN 列表
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QHeaderView, QFileDialog, QMessageBox, QProgressDialog
)
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor
from core.cdn_manager import CDNManager
from ui.toast import ToastManager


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

        # CDN 表格
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels([
            "选择", "域名", "名称", "IPv6", "延迟(ms)"
        ])

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)

        layout.addWidget(self.table)

    def load_cdn_list(self):
        """加载 CDN 列表"""
        cdns = self.cdn_manager.get_all_cdns()
        selected_cdn = self.cdn_manager.get_selected_cdn()
        self.table.setRowCount(len(cdns))

        for row, (domain, cdn_info) in enumerate(cdns.items()):
            is_selected = selected_cdn and selected_cdn.domain == domain

            # 选择按钮
            select_btn = QPushButton("✓ 已选择" if is_selected else "选择")
            if is_selected:
                select_btn.setEnabled(False)
                select_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #4CAF50;
                        color: white;
                        font-weight: bold;
                        border: none;
                        padding: 5px 10px;
                        border-radius: 3px;
                    }
                """)
            else:
                select_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #2196F3;
                        color: white;
                        border: none;
                        padding: 5px 10px;
                        border-radius: 3px;
                    }
                    QPushButton:hover {
                        background-color: #1976D2;
                    }
                """)
            select_btn.clicked.connect(
                lambda checked, d=domain: self.select_cdn(d)
            )
            self.table.setCellWidget(row, 0, select_btn)

            # 域名
            domain_item = QTableWidgetItem(cdn_info.domain)
            domain_item.setFlags(domain_item.flags() & ~Qt.ItemIsEditable)
            if is_selected:
                domain_item.setBackground(QColor(230, 255, 230))  # 浅绿色背景
            self.table.setItem(row, 1, domain_item)

            # 名称
            name_item = QTableWidgetItem(cdn_info.name)
            name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
            if is_selected:
                name_item.setBackground(QColor(230, 255, 230))
            self.table.setItem(row, 2, name_item)

            # IPv6 支持
            status_text = ""
            if cdn_info.ipv6_supported:
                status_text = "✓ 支持"
            elif cdn_info.ipv6_supported is False and cdn_info.last_ipv6_check is None:
                status_text = "？ 未测试"
            else:
                status_text = "✗ 不支持"
            ipv6_text = status_text
            ipv6_item = QTableWidgetItem(ipv6_text)
            ipv6_item.setFlags(ipv6_item.flags() & ~Qt.ItemIsEditable)
            if is_selected:
                ipv6_item.setBackground(QColor(230, 255, 230))
            elif cdn_info.ipv6_supported:
                ipv6_item.setBackground(QColor(200, 255, 200))
            else:
                ipv6_item.setBackground(QColor(255, 200, 200))
            self.table.setItem(row, 3, ipv6_item)

            # 延迟
            if cdn_info.latency_ms is not None:
                latency_text = f"{cdn_info.latency_ms:.1f}"
                latency_item = QTableWidgetItem(latency_text)
                # 根据延迟设置颜色
                if is_selected:
                    latency_item.setBackground(QColor(230, 255, 230))
                elif cdn_info.latency_ms < 100:
                    latency_item.setBackground(QColor(200, 255, 200))
                elif cdn_info.latency_ms < 500:
                    latency_item.setBackground(QColor(255, 255, 200))
                else:
                    latency_item.setBackground(QColor(255, 200, 200))
            else:
                latency_item = QTableWidgetItem("N/A")
                if is_selected:
                    latency_item.setBackground(QColor(230, 255, 230))
            latency_item.setFlags(latency_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row, 4, latency_item)

    def select_cdn(self, domain: str):
        """选择 CDN"""
        cdn = self.cdn_manager.config_manager.get_cdn(domain)
        if not cdn:
            if self.toast_manager:
                self.toast_manager.show_error("CDN 不存在")
            return

        if not cdn.ipv6_supported:
            reply = QMessageBox.question(
                self, "警告",
                f"CDN {domain} 不支持 IPv6，是否仍要选择？",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.No:
                return

        # 检查服务是否正在运行
        is_service_running = False
        if self.parent_window and hasattr(self.parent_window, 'service_controller'):
            is_service_running = self.parent_window.service_controller.is_running

        if self.cdn_manager.select_cdn(domain):
            self.selected_cdn_domain = domain

            # 如果服务正在运行，使用热重载切换 CDN
            if is_service_running:
                reply = QMessageBox.question(
                    self,
                    "热重载 CDN",
                    f"已选择 CDN: {cdn.name}\n\n是否立即切换（无需重启服务）？",
                    QMessageBox.Yes | QMessageBox.No
                )

                if reply == QMessageBox.Yes:
                    # 使用热重载切换 CDN
                    if self.parent_window and hasattr(self.parent_window, 'service_controller'):
                        if self.parent_window.service_controller.switch_cdn(domain):
                            if self.toast_manager:
                                self.toast_manager.show_success(f"已切换到 CDN: {cdn.name}")
                        else:
                            if self.toast_manager:
                                self.toast_manager.show_error("切换 CDN 失败，请查看日志")
                else:
                    if self.toast_manager:
                        self.toast_manager.show_warning("已选择 CDN，请手动重启服务以生效")
            else:
                if self.toast_manager:
                    self.toast_manager.show_success(f"已选择 CDN: {cdn.name}")

            self.load_cdn_list()
        else:
            if self.toast_manager:
                self.toast_manager.show_error("选择 CDN 失败")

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

    def get_selected_cdn_domain(self) -> str:
        """获取选择的 CDN 域名"""
        return self.selected_cdn_domain or ""
