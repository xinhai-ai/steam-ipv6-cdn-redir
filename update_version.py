#!/usr/bin/env python3
"""
版本更新脚本
在发布构建时运行此脚本来更新版本信息
使用方法：python update_version.py <version> [--commit <commit_hash>]
例如：python update_version.py 1.0.1 --commit abc1234
"""

import argparse
import sys
from datetime import datetime
import subprocess


def get_git_commit():
    """获取当前Git提交哈希"""
    try:
        result = subprocess.run(
            ['git', 'rev-parse', 'HEAD'],
            capture_output=True,
            text=True,
            check=True
        )
        return result.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"


def update_version_file(version: str, commit: str = None, build_date: str = None):
    """更新version.py文件"""
    if commit is None:
        commit = get_git_commit()

    if build_date is None:
        build_date = datetime.now().strftime("%Y-%m-%d")

    content = f'''"""
版本信息
此文件在构建时会被自动更新
"""

__version__ = "{version}"
__build_date__ = "{build_date}"
__git_commit__ = "{commit}"
'''

    with open('version.py', 'w', encoding='utf-8') as f:
        f.write(content)

    print(f"[OK] 版本信息已更新:")
    print(f"     版本号: {version}")
    print(f"     构建日期: {build_date}")
    print(f"     Git提交: {commit[:8] if commit != 'unknown' else commit}")
    return True

def main():
    parser = argparse.ArgumentParser(description='更新版本信息')
    parser.add_argument('version', help='版本号 (例如: 1.0.0)')
    parser.add_argument('--commit', help='Git提交哈希 (可选，默认从git获取)')
    parser.add_argument('--build-date', help='构建日期 (可选，默认当前日期)')

    args = parser.parse_args()

    # 验证版本号格式
    version_parts = args.version.split('.')
    if len(version_parts) != 3 or not all(part.isdigit() for part in version_parts):
        print("[ERROR] 错误：版本号格式应为 X.Y.Z (例如: 1.0.0)", file=sys.stderr)
        sys.exit(1)

    update_version_file(args.version, args.commit, args.build_date)
    sys.exit(0)

if __name__ == '__main__':
    main()
