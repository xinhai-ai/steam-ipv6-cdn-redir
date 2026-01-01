"""
测试代理服务器端口监听
"""
import socket
import sys


def test_port(host, port):
    """测试端口是否在监听"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(2)
        result = sock.connect_ex((host, port))
        sock.close()

        if result == 0:
            print(f"✅ 端口 {port} 正在监听")
            return True
        else:
            print(f"❌ 端口 {port} 未监听")
            return False
    except Exception as e:
        print(f"❌ 测试端口 {port} 失败: {e}")
        return False


if __name__ == "__main__":
    print("=" * 50)
    print("测试代理服务器端口监听")
    print("=" * 50)
    print()

    host = "127.0.0.1"
    ports = [80, 443, 8765]  # HTTP, HTTPS, API

    all_ok = True
    for port in ports:
        if not test_port(host, port):
            all_ok = False

    print()
    if all_ok:
        print("✅ 所有端口都在监听")
        sys.exit(0)
    else:
        print("❌ 部分端口未监听")
        sys.exit(1)
