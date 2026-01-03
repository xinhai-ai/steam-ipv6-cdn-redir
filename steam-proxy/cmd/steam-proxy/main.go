package main

import (
	"flag"
	"fmt"
	"os"
	"os/signal"
	"runtime"
	"syscall"
	"time"

	"github.com/steam-ipv6-cdn-redir/steam-proxy/internal/api"
	"github.com/steam-ipv6-cdn-redir/steam-proxy/internal/config"
	"github.com/steam-ipv6-cdn-redir/steam-proxy/internal/logger"
	"github.com/steam-ipv6-cdn-redir/steam-proxy/internal/monitor"
	"github.com/steam-ipv6-cdn-redir/steam-proxy/internal/proxy"
)

func main() {
	// 命令行参数
	debugMode := flag.Bool("debug", false, "调试模式：使用 chunk.bin 响应所有请求")
	debugFile := flag.String("file", "chunk.bin", "调试模式下使用的文件")
	debugPort := flag.Int("port", 80, "调试模式监听端口")
	flag.Parse()

	// 如果是调试模式，启动简化服务器
	if *debugMode {
		if !debugModeEnabled {
			fmt.Println("❌ 错误: 此版本不包含调试功能")
			fmt.Println("提示: 请使用开发版本编译：go build -tags=debug")
			os.Exit(1)
		}
		runDebugServer(*debugFile, *debugPort)
		return
	}

	// 正常模式：需要API配置
	runNormalServer()
}

// runNormalServer 正常模式：通过API接收配置
func runNormalServer() {
	// 0. 设置使用所有 CPU 核心（Go 1.5+ 默认已开启，显式设置确保性能）
	numCPU := runtime.NumCPU()
	runtime.GOMAXPROCS(numCPU)

	// 1. 初始化日志系统
	log := logger.NewLogger(1000)
	log.Info("=== Steam CDN 代理服务器 ===")
	log.Info(fmt.Sprintf("使用 %d 个 CPU 核心", numCPU))
	log.Info("正在启动...")

	// 2. 初始化速度监控器
	mon := monitor.NewSpeedMonitor()
	log.Info("速度监控器已初始化")

	// 3. 初始化默认配置
	cfg := config.DefaultConfig()
	log.Info("使用默认配置")

	// 4. 创建代理服务器（但不立即启动，等待通过 API 接收配置）
	proxyServer := proxy.NewProxyServer(cfg, mon, log)
	log.Info("代理服务器已创建")

	// 5. 创建并启动 API 服务器
	apiServer := api.NewAPIServer(proxyServer, mon, log, cfg)
	if err := apiServer.Start(); err != nil {
		log.Error(fmt.Sprintf("启动 API 服务器失败: %v", err))
		os.Exit(1)
	}

	// 6. 启动速度监控定时器（每秒计算一次速度）
	ticker := time.NewTicker(1 * time.Second)
	monitorStop := make(chan struct{})

	go func() {
		for {
			select {
			case <-ticker.C:
				mon.Calculate()
			case <-monitorStop:
				return
			}
		}
	}()

	log.Success("所有服务已启动，等待配置...")
	log.Info("按 Ctrl+C 退出")

	// 7. 等待退出信号
	sigChan := make(chan os.Signal, 1)
	signal.Notify(sigChan, os.Interrupt, syscall.SIGTERM)
	<-sigChan

	log.Info("收到退出信号，正在关闭服务...")

	// 8. 优雅关闭
	close(monitorStop)
	ticker.Stop()

	if proxyServer.IsRunning() {
		if err := proxyServer.Stop(); err != nil {
			log.Error(fmt.Sprintf("停止代理服务器失败: %v", err))
		}
	}

	if err := apiServer.Stop(); err != nil {
		log.Error(fmt.Sprintf("停止 API 服务器失败: %v", err))
	}

	mon.Stop()
	log.Info("服务已退出")
}
