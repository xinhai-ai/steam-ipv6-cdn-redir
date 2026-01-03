"""
Steam CDN IPv6 重定向工具 - GUI 启动入口
"""

import sys
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from utils.admin_utils import is_admin, run_as_admin
from utils.ipv6_checker import IPv6Checker
from utils.certificate_manager import CertificateManager
from core.config_manager import ConfigManager
from ui.startup_check_window import StartupCheckWindow
from ui.first_run_dialog import FirstRunDialog
from ui.main_window import MainWindow


def perform_checks(check_window: StartupCheckWindow):
    """执行启动检查"""

    # 1. 检查管理员权限
    check_window.add_log("正在检查管理员权限...")
    admin_status = is_admin()
    check_window.check_admin(admin_status)

    if not admin_status:
        check_window.add_log("警告: 需要管理员权限来修改 hosts 文件和监听特权端口", "WARNING")

    # 2. 检查 IPv6 连接性
    check_window.add_log("正在检查 IPv6 连接性...")
    ipv6_status = IPv6Checker.get_ipv6_status()
    check_window.check_ipv6(ipv6_status['available'], ipv6_status['message'])

    # 3. 检查 SSL 证书
    check_window.add_log("正在检查 SSL 证书状态...")
    cert_manager = CertificateManager("ca.crt")
    cert_installed, cert_message = cert_manager.is_certificate_installed()
    check_window.check_certificate(cert_installed, cert_message)

    # 完成所有检查
    check_window.all_checks_completed()


def main():
    """主函数"""
    # 创建应用程序实例
    app = QApplication(sys.argv)
    app.setApplicationName("Steam IPv6 CDN 重定向工具")
    app.setOrganizationName("SteamIPv6CDNRedir")

    # 加载配置以检查是否首次运行
    config = ConfigManager()
    is_first_run = config.settings.first_run

    # 创建并显示启动检查窗口
    check_window = StartupCheckWindow()
    check_window.show()

    # 使用定时器延迟执行检查，让窗口先显示
    QTimer.singleShot(100, lambda: perform_checks(check_window))

    # 等待检查窗口结果
    result = check_window.exec()

    if result == QMessageBox.Accepted:
        # 如果是首次运行，显示首次运行提示对话框
        if is_first_run:
            first_run_dialog = FirstRunDialog()
            dialog_result = first_run_dialog.exec()

            # 用户关闭首次运行对话框后，标记为已完成
            config.settings.first_run = False
            config.save()

            # 如果用户在首次运行对话框中取消，则退出
            if dialog_result != QMessageBox.Accepted:
                sys.exit(0)

        # 检查通过或用户选择继续，创建主窗口
        window = MainWindow()
        window.show()

        # 运行应用程序
        sys.exit(app.exec())
    else:
        # 用户选择退出
        sys.exit(0)


if __name__ == "__main__":
    main()
