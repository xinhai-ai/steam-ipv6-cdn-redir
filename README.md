# Steam IPv6 CDN Redirector

**Steam IPv6 CDN 重定向工具** - 通过重定向 Steam 下载流量到境内 IPv6 CDN 节点，大幅提升 Steam 游戏下载速度

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows-lightgrey.svg)]()
[![Python](https://img.shields.io/badge/python-3.8+-blue.svg)]()
[![Go](https://img.shields.io/badge/go-1.21+-00ADD8.svg)]()

---

## 📋 目录

- [功能特性](#-功能特性)
- [系统要求](#-系统要求)
- [快速开始](#-快速开始)
- [使用说明](#-使用说明)
- [技术架构](#-技术架构)
- [开发指南](#-开发指南)
- [常见问题](#-常见问题)
- [致谢](#-致谢)
- [许可证](#-许可证)

---

## ✨ 功能特性

### 核心功能
- 🚀 **多 CDN 支持** - 支持多个境内 CDN 节点（新流云、白山云、完美世界等）
- ⚡ **智能负载均衡** - 自动在多个 CDN 间分配流量（开发中）
- 📊 **实时速度监控** - 实时显示下载/上传速度和流量统计
- 🔍 **自动 IPv6 检测** - 自动检测 CDN 节点的 IPv6 支持情况
- 📈 **延迟测试** - 自动测试 CDN 节点延迟，智能选择最优节点

### 用户体验
- 🎨 **现代化 GUI** - 基于 Qt6 的图形化界面，支持深色模式
- 🔄 **热重载配置** - 无需重启即可切换 CDN 节点
- 📝 **实时日志** - 详细的操作日志和请求记录
- 🔒 **证书管理** - 内置 SSL 证书生成和管理工具
- ⚙️ **灵活配置** - 丰富的配置选项，满足不同使用场景

### 技术特性
- 🏗️ **双端架构** - Qt 前端 + Go 高性能代理后端
- 🔐 **HTTPS 支持** - 完整的 HTTPS 代理和证书验证
- 🌐 **DoH 支持** - DNS over HTTPS 查询 IPv6 地址
- 🎯 **精准重定向** - 仅重定向 Steam CDN 流量，不影响其他服务
- 💾 **低资源占用** - Go 后端高效处理，内存占用小

---

## 💻 系统要求

### 运行环境（用户）
- **操作系统**: Windows 10/11 (x64)
- **权限**: 管理员权限（修改 hosts 文件和监听 80/443 端口需要）
- **网络**: 支持 IPv6 连接（大部分 CDN 使用 IPv6）

### 开发环境（开发者）
- **Python**: 3.8 或更高版本
- **Go**: 1.21 或更高版本
- **Node.js**: 可选（仅用于某些功能）

---

## 🚀 快速开始

### 方式一：使用预编译版本（推荐）

1. **下载最新版本**
   - 从 [Releases](https://github.com/xinhai-ai/steam-ipv6-cdn-redir/releases) 页面下载最新版本
   - 解压到任意目录

2. **安装 SSL 证书**
   - 双击 `ca.crt` 文件
   - 选择"安装证书" → "本地计算机" → "将所有的证书都放入下列存储"
   - 浏览并选择 **"受信任的根证书颁发机构"**
   - 完成安装

3. **运行程序**
   - **右键** `Steam-IPv6-CDN-Redir.exe` → **以管理员身份运行**
   - 首次运行会进行系统检查和环境配置

4. **选择 CDN**
   - 在 CDN 列表中选择一个或多个延迟较低的节点
   - 点击"启动服务"按钮

5. **开始下载**
   - 打开 Steam 客户端，开始下载游戏
   - 在日志窗口可以看到重定向记录

### 方式二：从源码运行

```bash
# 1. 克隆仓库
git clone https://github.com/xinhai-ai/steam-ipv6-cdn-redir.git
cd steam-ipv6-cdn-redir

# 2. 安装 Python 依赖
pip install -r requirements.txt

# 3. 编译 Go 代理（可选，已包含预编译版本）
cd steam-proxy
go build -o steam-proxy.exe ./cmd/steam-proxy
cd ..

# 4. 以管理员身份运行
python main.py
```

---

## 📖 使用说明

### 界面说明

#### 主界面
- **顶部状态栏**: 显示当前速度、累计流量
- **CDN 列表**: 显示可用的 CDN 节点及其状态
  - ✓ 支持: IPv6 可用
  - ✗ 不支持: IPv6 不可用
  - ？ 未测试: 尚未检测
- **控制按钮**: 启动/停止服务、测试延迟、刷新列表
- **日志窗口**: 实时显示代理请求和系统日志

#### CDN 列表功能
- **延迟测试**: 点击"测试延迟"按钮，自动测试所有 CDN 节点
- **IPv6 检测**: 点击"刷新列表"，自动检测 IPv6 支持
- **选择 CDN**: 点击"选择"按钮切换使用的 CDN
- **颜色标识**:
  - 🟢 绿色: 选中的 CDN
  - 🟡 黄色: 延迟较高（>500ms）
  - 🔴 红色: IPv6 不可用或延迟很高

### 设置选项

点击"设置"按钮可配置：
- **HTTPS 端口**: 默认 443（需要管理员权限）
- **SSL 证书路径**: 自定义证书文件位置
- **日志级别**: 调整日志详细程度
- **主题**: 切换浅色/深色模式（自动检测系统主题）

### 高级功能

#### 自定义 SSL 证书

如果不信任默认证书，可以自行生成：

```bash
# 使用项目提供的配置文件
openssl req -new -x509 -days 3650 -keyout ca.key -out ca.crt -config ca.cnf

# 替换证书文件
# 将生成的 ca.crt 和 ca.key 替换到程序目录
# 重新安装 ca.crt 到系统证书存储
```

#### 热重载 CDN

服务运行期间，可以直接切换 CDN 节点，无需停止服务：
1. 在 CDN 列表中选择新的节点
2. 程序自动应用新配置
3. 新的下载请求将使用新节点

---

## 🏗️ 技术架构

### 架构概览

```
┌─────────────────────────────────────────────────────────┐
│                Steam IPv6 CDN Redirector                 │
├─────────────────────────┬───────────────────────────────┤
│   Qt GUI Frontend       │   Go Proxy Backend            │
│   (Python + PySide6)    │   (Go + net/http)             │
├─────────────────────────┼───────────────────────────────┤
│ - 主界面 (MainWindow)    │ - HTTP/HTTPS Proxy Server     │
│ - CDN 列表管理          │ - CDN Load Balancer           │
│ - 配置管理              │ - Speed Monitor               │
│ - 日志显示              │ - Request Logger              │
│ - 主题管理              │ - IPv6 Connection Pool        │
└─────────────────────────┴───────────────────────────────┘
           │                          │
           └──────────┬───────────────┘
                      │ IPC (HTTP API)
                      ▼
         ┌─────────────────────────┐
         │   System Integration    │
         ├─────────────────────────┤
         │ - Hosts File Manager    │
         │ - Certificate Manager   │
         │ - Admin Privilege       │
         └─────────────────────────┘
                      │
                      ▼
              ┌───────────────┐
              │  Steam Client │
              └───────────────┘
```

### 核心组件

#### Python 前端
- **main.py**: 程序入口，初始化 Qt 应用
- **ui/main_window.py**: 主界面窗口
- **ui/cdn_list_widget.py**: CDN 列表管理
- **core/service_controller.py**: 服务控制器
- **core/config_manager.py**: 配置管理
- **core/cdn_manager.py**: CDN 信息管理
- **network/hosts_manager.py**: Hosts 文件管理
- **utils/certificate_manager.py**: 证书管理

#### Go 后端
- **cmd/steam-proxy**: 代理服务器入口
- **internal/proxy**: 代理核心逻辑
- **internal/config**: 配置管理
- **internal/monitor**: 速度监控
- **internal/logger**: 日志系统
- **internal/api**: HTTP API 服务

### 工作流程

1. **启动阶段**
   - 检查管理员权限
   - 验证 IPv6 支持
   - 检测 SSL 证书
   - 启动 Go 代理服务器

2. **配置阶段**
   - 加载 CDN 列表
   - 检测 IPv6 地址（DoH）
   - 测试节点延迟
   - 生成代理配置

3. **运行阶段**
   - 修改 hosts 文件指向本地代理
   - Go 代理监听 80/443 端口
   - 拦截 Steam CDN 请求
   - 重定向到选定的 IPv6 CDN 节点
   - 实时统计流量和速度

4. **停止阶段**
   - 恢复 hosts 文件
   - 关闭 Go 代理服务
   - 清理临时文件

---

## 🛠️ 开发指南

### 项目结构

```
steam-ipv6-cdn-redir/
├── main.py                 # 程序入口
├── version.py              # 版本信息
├── requirements.txt        # Python 依赖
├── package.py              # 打包脚本
├── update_version.py       # 版本更新脚本
├── steam_cdn_redir.spec    # PyInstaller 配置
├── ca.crt / ca.key         # SSL 证书
│
├── core/                   # 核心逻辑
│   ├── cdn_manager.py      # CDN 管理
│   ├── config_manager.py   # 配置管理
│   ├── service_controller.py  # 服务控制
│   ├── go_proxy_client.py  # Go 代理客户端
│   ├── ipv6_detector.py    # IPv6 检测
│   └── latency_tester.py   # 延迟测试
│
├── ui/                     # 用户界面
│   ├── main_window.py      # 主窗口
│   ├── cdn_list_widget.py  # CDN 列表
│   ├── settings_dialog.py  # 设置对话框
│   ├── log_widget.py       # 日志组件
│   ├── theme_manager.py    # 主题管理
│   └── toast.py            # 提示消息
│
├── network/                # 网络功能
│   ├── hosts_manager.py    # Hosts 管理
│   ├── doh_client.py       # DoH 客户端
│   └── transparent_proxy.py # 透明代理
│
├── utils/                  # 工具函数
│   ├── admin_utils.py      # 管理员权限
│   ├── certificate_manager.py  # 证书管理
│   ├── ipv6_checker.py     # IPv6 检查
│   └── path_utils.py       # 路径工具
│
└── steam-proxy/            # Go 代理后端
    ├── cmd/steam-proxy/    # 入口程序
    └── internal/           # 内部包
        ├── proxy/          # 代理逻辑
        ├── config/         # 配置
        ├── monitor/        # 监控
        ├── logger/         # 日志
        └── api/            # API 服务
```

### 构建发布版本

```bash
# 运行打包脚本
python package.py

# 脚本会自动：
# 1. 提示输入版本号 (X.Y.Z)
# 2. 更新版本信息
# 3. 编译 Go 代理
# 4. 打包 Python 应用
# 5. 创建发布包目录
```

生成的发布包位于 `dist/Steam-IPv6-CDN-Redir-vX.Y.Z/`

### 开发调试

#### Python 前端调试
```bash
# 直接运行（需要管理员权限）
python main.py
```

#### Go 后端调试
```bash
cd steam-proxy

# 调试版本（包含 pprof）
go build -tags=debug -o steam-proxy-debug.exe ./cmd/steam-proxy

# 发布版本
go build -tags=release -ldflags="-s -w" -o steam-proxy.exe ./cmd/steam-proxy
```

### 代码规范

- **Python**: 遵循 PEP 8 规范
- **Go**: 遵循 Go 官方代码规范
- **注释**: 关键函数必须有文档字符串
- **错误处理**: 所有异常必须妥善处理

---

## ❓ 常见问题

### 1. 启动时提示"需要管理员权限"

**原因**: 程序需要修改 hosts 文件和监听 80/443 端口

**解决**: 右键程序图标，选择"以管理员身份运行"

### 2. 提示"不支持 IPv6"

**原因**: 系统或网络不支持 IPv6

**解决**:
- 联系网络服务提供商开通 IPv6
- 检查路由器 IPv6 配置
- Windows: 控制面板 → 网络 → IPv6 协议是否启用

### 3. SSL 证书警告

**原因**: 未正确安装 SSL 证书

**解决**:
1. 确保证书安装到"受信任的根证书颁发机构"
2. 重新安装证书
3. 或生成自己的证书并安装

### 4. 下载速度没有提升

**可能原因**:
- 选择的 CDN 节点不是最优
- 网络本身带宽限制
- Steam 服务器限速

**解决**:
1. 点击"测试延迟"选择最优节点
2. 尝试切换不同的 CDN
3. 检查网络带宽是否充足

### 5. 程序崩溃或无响应

**解决**:
1. 查看日志文件（如果有）
2. 确保所有依赖已正确安装
3. 尝试重新安装程序
4. 提交 Issue 并附带错误信息

### 6. 退出后无法上网

**原因**: 程序未正常退出，hosts 文件未恢复

**解决**:
```
1. 打开 C:\Windows\System32\drivers\etc\hosts
2. 删除所有包含 "steam" 的行
3. 或删除 hosts.bak 的 .bak 后缀名替换原文件
```

---

## 🙏 致谢

本项目的实现参考和使用了以下开源项目：
- **GUI 框架**: [Qt for Python (PySide6)](https://doc.qt.io/qtforpython/)
- **Go 语言**: [The Go Programming Language](https://golang.org/)
- **灵感来源**  [FrankeyLing/steam-cdn-redir](https://github.com/FrankeyLing/steam-cdn-redir)

感谢所有为本项目提供建议和帮助的用户！

---

## 📜 许可证

本项目采用 MIT 许可证 - 详见 [LICENSE](LICENSE) 文件

---

## 📮 联系方式

- **问题反馈**: [GitHub Issues](https://github.com/xinhai-ai/steam-ipv6-cdn-redir/issues)
- **功能建议**: [GitHub Discussions](https://github.com/xinhai-ai/steam-ipv6-cdn-redir/discussions)
- **项目主页**: [https://github.com/xinhai-ai/steam-ipv6-cdn-redir](https://github.com/xinhai-ai/steam-ipv6-cdn-redir)

---

<p align="center">
  <b>如果这个项目对你有帮助，请给个 ⭐ Star 支持一下！</b>
</p>

<p align="center">
  Made with ❤️ by xinhai-ai
</p>
