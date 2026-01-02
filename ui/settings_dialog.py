"""
设置对话框
允许用户修改应用程序设置
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QPushButton, QLineEdit, QSpinBox, QCheckBox,
    QFileDialog, QGroupBox, QTabWidget, QWidget, QLabel, QTextEdit,
    QListWidget, QListWidgetItem, QInputDialog, QMessageBox
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from core.cdn_manager import CDNManager
from ui.theme_manager import get_theme_manager
from utils.certificate_manager import CertificateManager


class SettingsDialog(QDialog):
    """设置对话框"""

    def __init__(self, cdn_manager: CDNManager, initial_tab: int = 0, parent=None):
        super().__init__(parent)
        self.cdn_manager = cdn_manager
        self.settings = cdn_manager.get_settings()
        self.cert_manager = CertificateManager("ca.crt")
        self.theme = get_theme_manager()

        self.setWindowTitle("设置")
        self.setMinimumWidth(600)
        self.setMinimumHeight(500)

        self.init_ui()
        self.load_settings()
        self.update_cert_status()  # 更新证书状态

        # 设置初始选项卡
        if 0 <= initial_tab < self.tab_widget.count():
            self.tab_widget.setCurrentIndex(initial_tab)

    def init_ui(self):
        """初始化 UI"""
        layout = QVBoxLayout(self)

        # 使用选项卡组织设置
        self.tab_widget = QTabWidget()

        # 常规设置选项卡
        general_tab = self.create_general_tab()
        self.tab_widget.addTab(general_tab, "常规")

        # 路径设置选项卡
        paths_tab = self.create_paths_tab()
        self.tab_widget.addTab(paths_tab, "路径")

        # 网络设置选项卡
        network_tab = self.create_network_tab()
        self.tab_widget.addTab(network_tab, "网络")

        # 证书管理选项卡
        cert_tab = self.create_cert_tab()
        self.tab_widget.addTab(cert_tab, "证书")

        layout.addWidget(self.tab_widget)

        # 底部按钮
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        self.save_btn = QPushButton("保存")
        self.save_btn.clicked.connect(self.save_settings)
        button_layout.addWidget(self.save_btn)

        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(self.cancel_btn)

        layout.addLayout(button_layout)

    def create_general_tab(self) -> QWidget:
        """创建常规设置选项卡"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 启动选项组
        startup_group = QGroupBox("启动选项")
        startup_layout = QVBoxLayout()

        self.auto_start_check = QCheckBox("开机自动启动")
        startup_layout.addWidget(self.auto_start_check)

        self.check_ipv6_on_startup_check = QCheckBox("启动时自动检测 IPv6")
        startup_layout.addWidget(self.check_ipv6_on_startup_check)

        startup_group.setLayout(startup_layout)
        layout.addWidget(startup_group)

        # IPv6 检测选项组
        ipv6_group = QGroupBox("IPv6 检测")
        ipv6_layout = QFormLayout()

        self.ipv6_check_interval_spin = QSpinBox()
        self.ipv6_check_interval_spin.setMinimum(1)
        self.ipv6_check_interval_spin.setMaximum(168)  # 最多一周
        self.ipv6_check_interval_spin.setSuffix(" 小时")
        ipv6_layout.addRow("自动检测间隔:", self.ipv6_check_interval_spin)

        ipv6_group.setLayout(ipv6_layout)
        layout.addWidget(ipv6_group)

        layout.addStretch()
        return widget

    def create_paths_tab(self) -> QWidget:
        """创建路径设置选项卡"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # Hosts 文件设置组
        hosts_group = QGroupBox("Hosts 文件")
        hosts_layout = QFormLayout()

        # Hosts 文件路径
        hosts_path_layout = QHBoxLayout()
        self.hosts_file_path_edit = QLineEdit()
        hosts_path_layout.addWidget(self.hosts_file_path_edit)
        hosts_browse_btn = QPushButton("浏览...")
        hosts_browse_btn.clicked.connect(self.browse_hosts_file)
        hosts_path_layout.addWidget(hosts_browse_btn)
        hosts_layout.addRow("Hosts 文件路径:", hosts_path_layout)

        # Hosts 备份路径
        hosts_backup_layout = QHBoxLayout()
        self.hosts_backup_path_edit = QLineEdit()
        hosts_backup_layout.addWidget(self.hosts_backup_path_edit)
        hosts_backup_browse_btn = QPushButton("浏览...")
        hosts_backup_browse_btn.clicked.connect(self.browse_hosts_backup)
        hosts_backup_layout.addWidget(hosts_backup_browse_btn)
        hosts_layout.addRow("Hosts 备份路径:", hosts_backup_layout)

        hosts_group.setLayout(hosts_layout)
        layout.addWidget(hosts_group)

        # SSL 证书设置组
        ssl_group = QGroupBox("SSL 证书")
        ssl_layout = QFormLayout()

        # SSL 证书路径
        ssl_cert_layout = QHBoxLayout()
        self.ssl_cert_path_edit = QLineEdit()
        ssl_cert_layout.addWidget(self.ssl_cert_path_edit)
        ssl_cert_browse_btn = QPushButton("浏览...")
        ssl_cert_browse_btn.clicked.connect(self.browse_ssl_cert)
        ssl_cert_layout.addWidget(ssl_cert_browse_btn)
        ssl_layout.addRow("证书路径:", ssl_cert_layout)

        # SSL 密钥路径
        ssl_key_layout = QHBoxLayout()
        self.ssl_key_path_edit = QLineEdit()
        ssl_key_layout.addWidget(self.ssl_key_path_edit)
        ssl_key_browse_btn = QPushButton("浏览...")
        ssl_key_browse_btn.clicked.connect(self.browse_ssl_key)
        ssl_key_layout.addWidget(ssl_key_browse_btn)
        ssl_layout.addRow("密钥路径:", ssl_key_layout)

        # SSL 密钥密码
        self.ssl_key_password_edit = QLineEdit()
        self.ssl_key_password_edit.setEchoMode(QLineEdit.Password)
        ssl_layout.addRow("密钥密码:", self.ssl_key_password_edit)

        ssl_group.setLayout(ssl_layout)
        layout.addWidget(ssl_group)

        layout.addStretch()
        return widget

    def create_network_tab(self) -> QWidget:
        """创建网络设置选项卡"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 代理服务器设置组
        proxy_group = QGroupBox("透明代理服务器")
        proxy_layout = QFormLayout()

        self.https_port_spin = QSpinBox()
        self.https_port_spin.setMinimum(1)
        self.https_port_spin.setMaximum(65535)
        proxy_layout.addRow("HTTPS 端口:", self.https_port_spin)

        # 添加说明
        http_label = QLabel("HTTP 端口固定为 80")
        http_label.setStyleSheet(self.theme.get_label_stylesheet('secondary') + " font-size: 10pt;")
        proxy_layout.addRow("", http_label)

        proxy_group.setLayout(proxy_layout)
        layout.addWidget(proxy_group)

        # DoH 服务器设置组
        doh_group = QGroupBox("DNS over HTTPS (DoH)")
        doh_layout = QVBoxLayout()

        # DoH 超时设置
        timeout_layout = QHBoxLayout()
        timeout_layout.addWidget(QLabel("查询超时:"))
        self.doh_timeout_spin = QSpinBox()
        self.doh_timeout_spin.setMinimum(1)
        self.doh_timeout_spin.setMaximum(30)
        self.doh_timeout_spin.setSuffix(" 秒")
        self.doh_timeout_spin.setValue(5)
        timeout_layout.addWidget(self.doh_timeout_spin)
        timeout_layout.addStretch()
        doh_layout.addLayout(timeout_layout)

        # DoH 服务器列表
        server_label = QLabel("DoH 服务器列表:")
        server_label.setStyleSheet("font-weight: bold; margin-top: 10px;")
        doh_layout.addWidget(server_label)

        self.doh_servers_list = QListWidget()
        self.doh_servers_list.setMaximumHeight(120)
        self.doh_servers_list.setStyleSheet(self.theme.get_list_widget_stylesheet())
        doh_layout.addWidget(self.doh_servers_list)

        # DoH 服务器操作按钮
        doh_btn_layout = QHBoxLayout()

        add_doh_btn = QPushButton("➕ 添加")
        add_doh_btn.clicked.connect(self.add_doh_server)
        doh_btn_layout.addWidget(add_doh_btn)

        edit_doh_btn = QPushButton("✏️ 编辑")
        edit_doh_btn.clicked.connect(self.edit_doh_server)
        doh_btn_layout.addWidget(edit_doh_btn)

        remove_doh_btn = QPushButton("➖ 删除")
        remove_doh_btn.clicked.connect(self.remove_doh_server)
        doh_btn_layout.addWidget(remove_doh_btn)

        reset_doh_btn = QPushButton("🔄 恢复默认")
        reset_doh_btn.clicked.connect(self.reset_doh_servers)
        doh_btn_layout.addWidget(reset_doh_btn)

        doh_btn_layout.addStretch()
        doh_layout.addLayout(doh_btn_layout)

        # DoH 说明
        doh_info = QLabel(
            "DoH 用于安全地解析 CDN 的 IPv6 地址。\n"
            "默认服务器：阿里云 DNS、腾讯 DNSPod"
        )
        doh_info.setStyleSheet(self.theme.get_label_stylesheet('secondary') + " font-size: 10pt; margin-top: 5px;")
        doh_info.setWordWrap(True)
        doh_layout.addWidget(doh_info)

        doh_group.setLayout(doh_layout)
        layout.addWidget(doh_group)

        # 提示信息
        hint_label = QLabel(
            "⚠️ 注意：修改网络设置后需要重启服务才能生效。\n"
            "监听 80 和 443 端口需要管理员权限。"
        )
        hint_label.setWordWrap(True)
        warning_color = self.theme.get_warning_color()
        hint_label.setStyleSheet(f"color: rgb({warning_color.red()}, {warning_color.green()}, {warning_color.blue()}); padding: 10px;")
        layout.addWidget(hint_label)

        layout.addStretch()
        return widget

    def create_cert_tab(self) -> QWidget:
        """创建证书管理选项卡"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 证书状态组
        status_group = QGroupBox("证书状态")
        status_layout = QVBoxLayout()

        # 状态标签
        self.cert_status_label = QLabel("检测中...")
        self.cert_status_label.setStyleSheet("font-weight: bold; font-size: 12pt; padding: 10px;")
        status_layout.addWidget(self.cert_status_label)

        # 详细信息
        self.cert_info_text = QTextEdit()
        self.cert_info_text.setReadOnly(True)
        self.cert_info_text.setMaximumHeight(100)
        self.cert_info_text.setStyleSheet(self.theme.get_text_edit_stylesheet())
        status_layout.addWidget(self.cert_info_text)

        status_group.setLayout(status_layout)
        layout.addWidget(status_group)

        # 操作按钮组
        action_group = QGroupBox("证书操作")
        action_layout = QVBoxLayout()

        # 刷新状态按钮
        refresh_btn = QPushButton("🔄 刷新状态")
        refresh_btn.clicked.connect(self.update_cert_status)
        action_layout.addWidget(refresh_btn)

        # 安装证书按钮
        self.install_cert_btn = QPushButton("📥 安装证书到系统")
        self.install_cert_btn.clicked.connect(self.install_certificate)
        action_layout.addWidget(self.install_cert_btn)

        # 卸载证书按钮
        self.uninstall_cert_btn = QPushButton("🗑️ 从系统卸载证书")
        self.uninstall_cert_btn.clicked.connect(self.uninstall_certificate)
        action_layout.addWidget(self.uninstall_cert_btn)

        action_group.setLayout(action_layout)
        layout.addWidget(action_group)

        # 说明信息
        info_group = QGroupBox("关于证书")
        info_layout = QVBoxLayout()

        info_text = QLabel(
            "证书名称：Steam-CDN-Redir\n"
            "证书用途：HTTPS 透明代理需要信任的自签名 CA 证书\n\n"
            "说明：\n"
            "• 安装证书后，HTTPS 代理功能才能正常工作\n"
            "• 证书仅在本地有效，不会影响其他网站的安全性\n"
            "• 需要管理员权限才能安装/卸载证书\n"
            "• 卸载程序时建议同时卸载证书"
        )
        info_text.setWordWrap(True)
        info_text.setStyleSheet(self.theme.get_label_stylesheet('secondary') + " padding: 10px;")
        info_layout.addWidget(info_text)

        info_group.setLayout(info_layout)
        layout.addWidget(info_group)

        layout.addStretch()
        return widget

    def update_cert_status(self):
        """更新证书状态"""
        is_installed, message = self.cert_manager.is_certificate_installed()

        if is_installed:
            self.cert_status_label.setText("✅ 证书已安装")
            success_color = self.theme.get_success_color()
            self.cert_status_label.setStyleSheet(
                f"font-weight: bold; font-size: 12pt; padding: 10px; color: rgb({success_color.red()}, {success_color.green()}, {success_color.blue()});"
            )
            self.install_cert_btn.setEnabled(False)
            self.uninstall_cert_btn.setEnabled(True)
        else:
            self.cert_status_label.setText("❌ 证书未安装")
            error_color = self.theme.get_error_color()
            self.cert_status_label.setStyleSheet(
                f"font-weight: bold; font-size: 12pt; padding: 10px; color: rgb({error_color.red()}, {error_color.green()}, {error_color.blue()});"
            )
            self.install_cert_btn.setEnabled(True)
            self.uninstall_cert_btn.setEnabled(False)

        self.cert_info_text.setPlainText(message)

    def install_certificate(self):
        """安装证书"""
        from PySide6.QtWidgets import QMessageBox

        reply = QMessageBox.question(
            self,
            "确认安装",
            "即将安装 SSL 证书到系统根证书存储。\n\n"
            "这需要管理员权限。\n\n"
            "是否继续？",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.No:
            return

        success, message = self.cert_manager.install_certificate()

        if success:
            QMessageBox.information(
                self,
                "安装成功",
                f"证书已成功安装！\n\n{message}"
            )
        else:
            QMessageBox.warning(
                self,
                "安装失败",
                f"证书安装失败：\n\n{message}\n\n"
                f"请确保以管理员身份运行程序，或手动安装证书。"
            )

        # 刷新状态
        self.update_cert_status()

    def uninstall_certificate(self):
        """卸载证书"""
        from PySide6.QtWidgets import QMessageBox

        reply = QMessageBox.question(
            self,
            "确认卸载",
            "即将从系统根证书存储中卸载 SSL 证书。\n\n"
            "卸载后 HTTPS 代理功能将无法使用。\n\n"
            "是否继续？",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.No:
            return

        success, message = self.cert_manager.uninstall_certificate()

        if success:
            QMessageBox.information(
                self,
                "卸载成功",
                f"证书已成功卸载！\n\n{message}"
            )
        else:
            QMessageBox.warning(
                self,
                "卸载失败",
                f"证书卸载失败：\n\n{message}"
            )

        # 刷新状态
        self.update_cert_status()

    def load_settings(self):
        """加载当前设置到 UI"""
        # 常规设置
        self.auto_start_check.setChecked(self.settings.auto_start)
        self.check_ipv6_on_startup_check.setChecked(self.settings.check_ipv6_on_startup)
        self.ipv6_check_interval_spin.setValue(self.settings.ipv6_check_interval_hours)

        # 路径设置
        self.hosts_file_path_edit.setText(self.settings.hosts_file_path)
        self.hosts_backup_path_edit.setText(self.settings.hosts_backup_path)
        self.ssl_cert_path_edit.setText(self.settings.ssl_cert_path)
        self.ssl_key_path_edit.setText(self.settings.ssl_key_path)
        self.ssl_key_password_edit.setText(self.settings.ssl_key_password)

        # 网络设置
        self.https_port_spin.setValue(self.settings.https_port)
        self.doh_timeout_spin.setValue(self.settings.doh_timeout)

        # DoH 服务器列表
        self.doh_servers_list.clear()
        for server in self.settings.doh_servers:
            self.doh_servers_list.addItem(server)

    def save_settings(self):
        """保存设置"""
        # 收集 DoH 服务器列表
        doh_servers = []
        for i in range(self.doh_servers_list.count()):
            doh_servers.append(self.doh_servers_list.item(i).text())

        # 更新设置对象
        self.cdn_manager.update_settings(
            # 常规设置
            auto_start=self.auto_start_check.isChecked(),
            check_ipv6_on_startup=self.check_ipv6_on_startup_check.isChecked(),
            ipv6_check_interval_hours=self.ipv6_check_interval_spin.value(),
            # 路径设置
            hosts_file_path=self.hosts_file_path_edit.text(),
            hosts_backup_path=self.hosts_backup_path_edit.text(),
            ssl_cert_path=self.ssl_cert_path_edit.text(),
            ssl_key_path=self.ssl_key_path_edit.text(),
            ssl_key_password=self.ssl_key_password_edit.text(),
            # 网络设置
            https_port=self.https_port_spin.value(),
            doh_servers=doh_servers,
            doh_timeout=self.doh_timeout_spin.value()
        )

        self.accept()

    def browse_hosts_file(self):
        """浏览 Hosts 文件"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择 Hosts 文件",
            r"C:\Windows\System32\drivers\etc",
            "所有文件 (*)"
        )
        if file_path:
            self.hosts_file_path_edit.setText(file_path)

    def browse_hosts_backup(self):
        """浏览 Hosts 备份文件"""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "选择 Hosts 备份路径",
            r"C:\Windows\System32\drivers\etc\hosts_backup",
            "所有文件 (*)"
        )
        if file_path:
            self.hosts_backup_path_edit.setText(file_path)

    def browse_ssl_cert(self):
        """浏览 SSL 证书"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择 SSL 证书文件",
            "",
            "证书文件 (*.crt *.pem);;所有文件 (*)"
        )
        if file_path:
            self.ssl_cert_path_edit.setText(file_path)

    def browse_ssl_key(self):
        """浏览 SSL 密钥"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择 SSL 密钥文件",
            "",
            "密钥文件 (*.key *.pem);;所有文件 (*)"
        )
        if file_path:
            self.ssl_key_path_edit.setText(file_path)

    def add_doh_server(self):
        """添加 DoH 服务器"""
        server_url, ok = QInputDialog.getText(
            self,
            "添加 DoH 服务器",
            "请输入 DoH 服务器 URL:\n(例如: https://dns.example.com/dns-query)"
        )

        if ok and server_url:
            server_url = server_url.strip()
            # 基本验证：检查是否是 HTTPS URL
            if not server_url.startswith("https://"):
                QMessageBox.warning(
                    self,
                    "无效的 URL",
                    "DoH 服务器必须使用 HTTPS 协议！\n请输入以 https:// 开头的 URL。"
                )
                return

            # 检查是否已存在
            for i in range(self.doh_servers_list.count()):
                if self.doh_servers_list.item(i).text() == server_url:
                    QMessageBox.information(
                        self,
                        "服务器已存在",
                        "该 DoH 服务器已在列表中！"
                    )
                    return

            # 添加到列表
            self.doh_servers_list.addItem(server_url)

    def edit_doh_server(self):
        """编辑 DoH 服务器"""
        current_item = self.doh_servers_list.currentItem()
        if not current_item:
            QMessageBox.information(
                self,
                "未选择服务器",
                "请先选择要编辑的 DoH 服务器！"
            )
            return

        current_url = current_item.text()
        new_url, ok = QInputDialog.getText(
            self,
            "编辑 DoH 服务器",
            "请输入新的 DoH 服务器 URL:",
            text=current_url
        )

        if ok and new_url:
            new_url = new_url.strip()
            # 基本验证：检查是否是 HTTPS URL
            if not new_url.startswith("https://"):
                QMessageBox.warning(
                    self,
                    "无效的 URL",
                    "DoH 服务器必须使用 HTTPS 协议！\n请输入以 https:// 开头的 URL。"
                )
                return

            # 更新项目文本
            current_item.setText(new_url)

    def remove_doh_server(self):
        """删除 DoH 服务器"""
        current_row = self.doh_servers_list.currentRow()
        if current_row < 0:
            QMessageBox.information(
                self,
                "未选择服务器",
                "请先选择要删除的 DoH 服务器！"
            )
            return

        # 至少保留一个服务器
        if self.doh_servers_list.count() <= 1:
            QMessageBox.warning(
                self,
                "无法删除",
                "至少需要保留一个 DoH 服务器！\n如果要更换服务器，请先添加新的服务器。"
            )
            return

        # 确认删除
        server_url = self.doh_servers_list.item(current_row).text()
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定要删除以下 DoH 服务器吗？\n\n{server_url}",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            self.doh_servers_list.takeItem(current_row)

    def reset_doh_servers(self):
        """重置 DoH 服务器为默认值"""
        reply = QMessageBox.question(
            self,
            "确认重置",
            "确定要恢复默认的 DoH 服务器列表吗？\n\n"
            "这将清除所有自定义服务器，并恢复为：\n"
            "• 阿里云 DNS\n"
            "• 腾讯 DNSPod",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            # 清空列表
            self.doh_servers_list.clear()

            # 添加默认服务器
            default_servers = [
                "https://dns.alidns.com/dns-query",
                "https://dot.pub/dns-query"
            ]
            for server in default_servers:
                self.doh_servers_list.addItem(server)
