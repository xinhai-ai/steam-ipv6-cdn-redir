# PyInstaller 打包说明

## 环境准备

1. 安装 PyInstaller：
```bash
pip install pyinstaller
```

2. 确保所有依赖已安装：
```bash
pip install -r requirements.txt
```

## 打包步骤

### 方法 1：使用 .spec 文件打包（推荐）

```bash
pyinstaller steam_cdn_redir.spec
```

### 方法 2：使用命令行直接打包

```bash
pyinstaller --onefile ^
    --noconsole ^
    --name "SteamCDNRedir" ^
    --add-data "ca.crt;." ^
    --add-data "ca.key;." ^
    --add-data "ca.cnf;." ^
    --hidden-import PySide6.QtCore ^
    --hidden-import PySide6.QtGui ^
    --hidden-import PySide6.QtWidgets ^
    main.py
```

## 打包结果

- 单文件可执行程序：`dist/SteamCDNRedir.exe`
- 证书文件会被打包到 exe 内部
- `cdn_config.json` 会在首次运行时生成在 exe 同目录
- 启动时显示图形化检查窗口，无黑色命令行窗口

## 目录结构

打包后的文件结构：
```
SteamCDNRedir.exe          # 主程序
cdn_config.json            # 配置文件（首次运行后生成）
```

## 注意事项

1. **管理员权限**：程序需要管理员权限才能：
   - 修改 hosts 文件
   - 监听 80 和 443 端口
   - 自动安装 SSL 证书到系统

2. **防火墙**：首次运行时可能需要允许防火墙规则

3. **证书文件**：
   - 打包前确保 `ca.crt`, `ca.key`, `ca.cnf` 存在
   - 这些文件会被打包到 exe 内部的临时目录
   - 程序启动时会自动检测并安装 SSL 证书到系统

4. **自动证书安装**：
   - 首次运行时会自动检测证书是否已安装
   - 如果未安装，会尝试自动安装到系统根证书存储
   - 安装失败会提示用户，但允许继续运行（HTTPS 功能可能不可用）

5. **配置文件**：
   - `cdn_config.json` 会在 exe 同目录生成
   - 可以手动编辑此文件来修改配置

6. **日志**：如需查看控制台日志，可以使用 `--console` 参数重新打包

## 常见问题

### 1. 打包后程序无法启动
- 检查是否以管理员身份运行
- 检查杀毒软件是否拦截

### 2. 找不到证书文件
- 确保打包时证书文件在项目根目录
- 检查 .spec 文件中的 datas 配置

### 3. 配置文件丢失
- 配置文件会在 exe 同目录自动创建
- 不要在临时目录运行 exe

### 4. 体积过大
- 可以使用 UPX 压缩（已在 .spec 中启用）
- 可以排除不需要的模块

## 高级选项

### 添加图标
在 .spec 文件中修改：
```python
icon='icon.ico'
```

### 启用控制台窗口（用于调试）
在 .spec 文件中修改：
```python
console=True
```

### 禁用 UPX 压缩（加快打包速度）
在 .spec 文件中修改：
```python
upx=False
```
