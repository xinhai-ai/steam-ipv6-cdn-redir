#!/usr/bin/env python3
"""
Steam CDN Redirector - Build Package Script
打包脚本：自动构建 Go 代理和 Python 主程序，并创建发布包
"""

import os
import sys
import shutil
import subprocess
import re
from pathlib import Path


def print_header(title):
    """打印标题"""
    print("=" * 60)
    print(f"  {title}")
    print("=" * 60)
    print()


def print_step(step_num, total_steps, message):
    """打印步骤信息"""
    print(f"[{step_num}/{total_steps}] {message}...")


def print_success(message):
    """打印成功信息"""
    print(f"[OK] {message}")


def print_error(message):
    """打印错误信息"""
    print(f"[ERROR] {message}", file=sys.stderr)


def check_command(command):
    """检查命令是否可用"""
    try:
        subprocess.run(
            [command, '--version'] if command != 'go' else ['go', 'version'],
            capture_output=True,
            check=True
        )
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def get_version():
    """获取版本号（交互式）"""
    while True:
        version = input("Enter version number (format: X.Y.Z, e.g. 1.0.1): ").strip()

        # 验证版本号格式
        if re.match(r'^\d+\.\d+\.\d+$', version):
            print()
            print(f"Version: {version}")
            print()
            return version
        else:
            print_error("Invalid version format. Should be X.Y.Z (e.g. 1.0.1)")
            print()


def update_version(version):
    """更新版本信息"""
    print_step(0, 5, "Updating version information")

    result = subprocess.run(
        [sys.executable, 'update_version.py', version],
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        print_error("Failed to update version information")
        print(result.stderr)
        return False

    # 显示 update_version.py 的输出
    if result.stdout:
        print(result.stdout.strip())

    print_success(f"Version updated to {version}")
    print()
    return True


def compile_go_proxy():
    """编译 Go 代理程序"""
    print_step(1, 5, "Compiling Go proxy server")

    # 进入 steam-proxy 目录
    steam_proxy_dir = Path('steam-proxy')
    if not steam_proxy_dir.exists():
        print_error("steam-proxy directory not found")
        return False

    # 编译 Go 程序
    result = subprocess.run(
        ['go', 'build', '-tags=release', '-ldflags=-s -w',
         '-o', 'steam-proxy.exe', './cmd/steam-proxy'],
        cwd=steam_proxy_dir,
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        print_error("Failed to compile Go program")
        print(result.stderr)
        return False

    print_success("Go program compiled successfully")

    # 复制到根目录
    shutil.copy2(
        steam_proxy_dir / 'steam-proxy.exe',
        'steam-proxy.exe'
    )
    print_success("Go executable copied to root directory")
    print()
    return True


def clean_previous_build():
    """清理之前的构建"""
    print_step(2, 5, "Cleaning previous build")

    # 删除旧的可执行文件
    dist_exe = Path('dist/SteamCDNRedir.exe')
    if dist_exe.exists():
        dist_exe.unlink()

    # 删除 build 目录
    build_dir = Path('build')
    if build_dir.exists():
        shutil.rmtree(build_dir)

    print_success("Cleaned")
    print()
    return True


def package_with_pyinstaller():
    """使用 PyInstaller 打包"""
    print_step(3, 5, "Packaging with PyInstaller")

    # 检查 PyInstaller 是否安装
    try:
        import PyInstaller
    except ImportError:
        print("[WARNING] PyInstaller not found, installing...")
        subprocess.run(
            [sys.executable, '-m', 'pip', 'install', 'pyinstaller'],
            check=True
        )

    # 运行 PyInstaller with real-time output filtering
    process = subprocess.Popen(
        [sys.executable, '-m', 'PyInstaller', 'steam_ipv6_cdn_redir.spec', '--noconfirm'],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding='utf-8',
        errors='ignore'
    )

    # Keywords to filter important lines
    keywords = ['Analyzing', 'Building', 'Copying', 'completed successfully', 'WARNING', 'ERROR']

    # Display filtered output
    for line in process.stdout:
        line = line.strip()
        if any(keyword in line for keyword in keywords):
            print(f"  {line}")

    process.wait()

    if process.returncode != 0:
        print_error("Failed to package with PyInstaller")
        return False

    # 检查可执行文件是否生成
    dist_exe = Path('dist/SteamIPv6CDNRedir.exe')
    if not dist_exe.exists():
        print_error("SteamIPv6CDNRedir.exe not found in dist folder")
        return False

    print_success("Python application packaged successfully")
    print()
    return True


def create_release_package(version):
    """创建发布包"""
    print_step(4, 5, "Creating release package")

    release_dir = Path(f'dist/Steam-IPv6-CDN-Redir-v{version}')

    # 删除旧的发布包目录
    if release_dir.exists():
        shutil.rmtree(release_dir)

    # 创建发布包目录
    release_dir.mkdir(parents=True, exist_ok=True)

    # 复制文件
    files_to_copy = {
        'dist/SteamIPv6CDNRedir.exe': 'Steam-IPv6-CDN-Redir.exe',
        'steam-proxy.exe': 'steam-proxy.exe',
        'ca.crt': 'ca.crt',
        'ca.key': 'ca.key',
    }

    # 可选文件
    optional_files = {
        'README.md': 'README.md',
        'LICENSE': 'LICENSE',
    }

    # 复制必需文件
    for src, dst in files_to_copy.items():
        src_path = Path(src)
        if src_path.exists():
            shutil.copy2(src_path, release_dir / dst)
        else:
            print_error(f"Required file not found: {src}")
            return False, None

    # 复制可选文件
    for src, dst in optional_files.items():
        src_path = Path(src)
        if src_path.exists():
            shutil.copy2(src_path, release_dir / dst)

    print_success(f"Release package created: {release_dir}")
    print()
    return True, release_dir


def get_file_size(file_path):
    """获取文件大小（人类可读格式）"""
    size = Path(file_path).stat().st_size
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} TB"


def display_results(version, release_dir):
    """显示构建结果"""
    print()
    print_header("Build Complete!")

    print(f"Version: {version}")
    print()

    # 显示文件大小
    main_exe = Path('dist/SteamIPv6CDNRedir.exe')
    proxy_exe = Path('steam-proxy.exe')

    if main_exe.exists():
        print(f"Main program: Steam-IPv6-CDN-Redir.exe ({get_file_size(main_exe)})")

    if proxy_exe.exists():
        print(f"Go proxy: steam-proxy.exe ({get_file_size(proxy_exe)})")

    print()
    print(f"Release package created: {release_dir}\\")
    print()

    # 下一步提示
    print("Next steps:")
    print(f"1. Test run: {release_dir}\\Steam-IPv6-CDN-Redir.exe")
    print(f"2. Compress release package as Steam-IPv6-CDN-Redir-v{version}.zip")
    print(f"3. Create Git tag: git tag -a v{version} -m \"Release v{version}\"")
    print(f"4. Push tag: git push origin v{version}")
    print()
    print("Note: Administrator privileges required")
    print("=" * 60)
    print()


def main():
    """主函数"""
    print_header("Steam IPv6 CDN Redirector - Build Package")

    # 1. 检查环境
    if not check_command('go'):
        print_error("Go is not installed or not in PATH")
        print("Please install Go from: https://go.dev/dl/")
        sys.exit(1)

    if not check_command('python'):
        print_error("Python is not installed or not in PATH")
        sys.exit(1)

    # 2. 获取版本号
    version = get_version()

    # 3. 更新版本信息
    if not update_version(version):
        sys.exit(1)

    # 4. 编译 Go 代理
    if not compile_go_proxy():
        sys.exit(1)

    # 5. 清理之前的构建
    if not clean_previous_build():
        sys.exit(1)

    # 6. 打包 Python 应用
    if not package_with_pyinstaller():
        sys.exit(1)

    # 7. 创建发布包
    success, release_dir = create_release_package(version)
    if not success:
        sys.exit(1)

    # 8. 显示结果
    display_results(version, release_dir)

    print("Build completed successfully!")


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print()
        print_error("Build cancelled by user")
        sys.exit(1)
    except Exception as e:
        print()
        print_error(f"Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
