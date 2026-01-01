"""
Hosts 文件管理模块
封装 hosts 文件的备份、修改和恢复操作
"""

import shutil
import os
import stat
import time
import ctypes
from typing import Optional


def is_admin():
    """检查是否以管理员权限运行"""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False


class HostsManager:
    """Hosts 文件管理器"""

    # Steam CDN 域名列表
    STEAM_CDN_LOCALES = {
        "lax", "iad", "fra", "atl", "sto", "hkg", "gru", "ord",
        "man", "sea", "lhr", "tyo", "mad", "par", "syd", "scl",
        "ams", "waw", "sgp", "vie", "jnb", "seo"
    }

    INTERNAL_DOMAINS = [
        "cdn-ws.content.steamchina.com",
        "cdn.mileweb.cs.steampowered.com.8686c.com",
        "dl.steam.clngaa.com",
        "steampipe.steamcontent.tnkjmec.com",
        "cdn-qc.content.steamchina.com",
        "cdn-ali.content.steamchina.com",
        "xz.pphimalayanrt.com",
        "st.dl.eccdnx.com",
        "st.dl.bscstorage.net"
    ]

    INTERNATIONAL_DOMAINS = [
        "google.cdn.steampipe.steamcontent.com",
        "google2.cdn.steampipe.steamcontent.com",
        "edge.steam-dns.top.comcast.net",
        "steam.eca.qtlglb.com",
        "steam.naeu.qtlglb.com",
        "steam.ru.qtlglb.com",
        "steampipe-kr.akamaized.net",
        "steampipe-partner.akamaized.net",
        "steampipe.akamaized.net",
        "f3b7q2p3.ssl.hwcdn.net",
        "telus.cdn.steampipe.steamcontent.com",
        "steam.cdn.on.net",
        "steam.cdn.orcon.net.nz",
        "steam.cdn.slingshot.co.nz",
        "steam.cdn.webra.ru",
        "alibaba.cdn.steampipe.steamcontent.com"
    ]

    def __init__(self,
                 hosts_file_path: str = r"C:\Windows\System32\drivers\etc\hosts",
                 backup_file_path: str = r"C:\Windows\System32\drivers\etc\hosts_backup"):
        """
        初始化 Hosts 管理器

        Args:
            hosts_file_path: hosts 文件路径
            backup_file_path: 备份文件路径
        """
        self.hosts_file_path = hosts_file_path
        self.backup_file_path = backup_file_path

    def _remove_readonly(self, file_path: str):
        """
        移除文件的只读属性

        Args:
            file_path: 文件路径
        """
        try:
            if os.path.exists(file_path):
                os.chmod(file_path, stat.S_IWRITE | stat.S_IREAD)
        except Exception as e:
            print(f"移除只读属性失败: {e}")

    def _safe_write_file(self, target_path: str, content: str) -> bool:
        """
        安全地写入文件内容（处理权限问题）

        Args:
            target_path: 目标文件路径
            content: 要写入的内容

        Returns:
            是否成功写入
        """
        try:
            # 清理可能存在的临时文件
            temp_path = target_path + ".tmp"
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except:
                    pass

            # 移除目标文件的只读属性
            self._remove_readonly(target_path)

            # 尝试关闭可能占用文件的句柄（强制）
            import subprocess
            try:
                # 在 Windows 上使用 handle.exe 或直接尝试写入
                pass
            except:
                pass

            # 直接写入文件（不使用临时文件）
            with open(target_path, "w", encoding="utf-8") as f:
                f.write(content)

            # 刷新文件缓冲区
            os.sync() if hasattr(os, 'sync') else None

            return True

        except PermissionError as e:
            print(f"权限错误: {e}")
            print("可能的原因:")
            print("1. 杀毒软件或安全软件阻止了文件修改")
            print("2. hosts 文件被其他程序占用")
            print("3. 需要管理员权限")
            return False
        except Exception as e:
            print(f"安全写入文件失败: {e}")
            return False

    def backup(self) -> bool:
        """
        备份 hosts 文件

        Returns:
            是否成功备份
        """
        try:
            shutil.copyfile(self.hosts_file_path, self.backup_file_path)
            print(f"已备份 hosts 文件到: {self.backup_file_path}")
            return True
        except Exception as e:
            print(f"备份 hosts 文件失败: {e}")
            return False

    def restore(self) -> bool:
        """
        从备份恢复 hosts 文件

        Returns:
            是否成功恢复
        """
        try:
            if not os.path.exists(self.backup_file_path):
                print(f"备份文件不存在: {self.backup_file_path}")
                return False

            # 读取备份文件内容
            with open(self.backup_file_path, "r", encoding="utf-8") as f:
                backup_content = f.read()

            # 使用安全写入方式恢复
            if self._safe_write_file(self.hosts_file_path, backup_content):
                print(f"已从备份恢复 hosts 文件")
                return True
            else:
                return False

        except Exception as e:
            print(f"恢复 hosts 文件失败: {e}")
            return False

    def _generate_steam_cdn_domains(self) -> list:
        """
        生成所有 Steam CDN 域名

        Returns:
            域名列表
        """
        result = []
        for i in range(31):
            for locale in self.STEAM_CDN_LOCALES:
                for j in range(41):
                    result.append(f"cache{i}-{locale}{j}.steamcontent.com")
        return result

    def _comment_out_domain(self, domain: str, content: str) -> str:
        """
        注释掉包含指定域名的行

        Args:
            domain: 要注释的域名
            content: 文件内容

        Returns:
            修改后的内容
        """
        lines = content.split("\n")
        modified_lines = []
        for line in lines:
            if domain in line and not line.strip().startswith("#"):
                modified_lines.append("# " + line)
            else:
                modified_lines.append(line)
        return "\n".join(modified_lines)

    def modify(self) -> bool:
        """
        修改 hosts 文件，将所有 Steam CDN 域名指向 127.0.0.1
        包括所有国内 CDN（不排除任何域名）

        Returns:
            是否成功修改
        """
        # 检查管理员权限
        if not is_admin():
            print("错误: 需要管理员权限才能修改 hosts 文件")
            print("请右键点击程序，选择'以管理员身份运行'")
            return False

        try:
            # 先备份
            if not self.backup():
                return False

            # 读取当前内容
            with open(self.hosts_file_path, "r", encoding="utf-8") as f:
                current_content = f.read()

            # 生成所有要重定向的域名
            all_domains = []

            # 生成 Steam CDN 域名
            steam_cdn_domains = self._generate_steam_cdn_domains()
            for domain in steam_cdn_domains:
                all_domains.append(f"127.0.0.1 {domain}")

            # 添加国际域名
            for domain in self.INTERNATIONAL_DOMAINS:
                all_domains.append(f"127.0.0.1 {domain}")

            # 添加所有国内域名（不排除任何域名）
            for domain in self.INTERNAL_DOMAINS:
                all_domains.append(f"127.0.0.1 {domain}")

            # 合并所有内容
            new_entries = "\n".join(all_domains) + "\n"
            full_content = current_content + "\n# Steam CDN Redirect - Auto Generated\n" + new_entries

            # 使用安全写入方式
            if self._safe_write_file(self.hosts_file_path, full_content):
                print("hosts 文件修改成功")
                return True
            else:
                print("错误: 无法写入 hosts 文件")
                print("提示: 请检查是否有杀毒软件或安全软件阻止了文件修改")
                # 写入失败，恢复备份
                self.restore()
                return False

        except Exception as e:
            print(f"修改 hosts 文件失败: {e}")
            print("提示: 请确保以管理员身份运行程序")
            # 尝试恢复备份
            self.restore()
            return False

    def read(self) -> Optional[str]:
        """
        读取 hosts 文件内容

        Returns:
            文件内容，失败返回 None
        """
        try:
            with open(self.hosts_file_path, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            print(f"读取 hosts 文件失败: {e}")
            return None

    def clean_steam_entries(self) -> bool:
        """
        清理 hosts 文件中的 Steam CDN 相关条目

        Returns:
            是否成功清理
        """
        try:
            # 先备份
            if not self.backup():
                return False

            # 读取当前内容
            with open(self.hosts_file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()

            # 过滤掉 Steam CDN 相关行
            filtered_lines = []
            skip_section = False

            for line in lines:
                stripped = line.strip()

                # 检测到自动生成标记
                if "Steam CDN Redirect - Auto Generated" in line:
                    skip_section = True
                    continue

                # 如果在自动生成部分，跳过所有相关行
                if skip_section:
                    # 检查是否是 Steam CDN 相关域名
                    is_steam_cdn = (
                        "steamcontent.com" in stripped or
                        "steampipe" in stripped or
                        "steamchina.com" in stripped or
                        any(domain in stripped for domain in self.INTERNAL_DOMAINS)
                    )
                    if is_steam_cdn:
                        continue
                    else:
                        # 遇到非 Steam CDN 行，结束跳过
                        skip_section = False

                filtered_lines.append(line)

            # 使用安全写入方式
            filtered_content = "".join(filtered_lines)
            if self._safe_write_file(self.hosts_file_path, filtered_content):
                print("已清理 hosts 文件中的 Steam CDN 条目")
                return True
            else:
                self.restore()
                return False

        except Exception as e:
            print(f"清理 hosts 文件失败: {e}")
            self.restore()
            return False
