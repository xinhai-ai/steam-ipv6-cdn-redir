// go:build debug
// +build debug

package main

import (
	"context"
	"fmt"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"sync/atomic"
	"syscall"
	"time"
)

// runDebugServer 调试模式：直接返回文件内容，测试纯转发性能
// 仅在编译时指定 -tags=debug 时包含此函数
func runDebugServer(fileName string, port int) {
	fmt.Println("=== Steam CDN 代理服务器 - 调试模式 ===")
	fmt.Printf("监听端口: %d\n", port)
	fmt.Printf("响应文件: %s\n", fileName)

	// 获取可执行文件所在目录
	exePath, err := os.Executable()
	if err != nil {
		fmt.Printf("错误: 无法获取可执行文件路径: %v\n", err)
		os.Exit(1)
	}
	exeDir := filepath.Dir(exePath)
	filePath := filepath.Join(exeDir, fileName)

	// 检查文件是否存在
	fileInfo, err := os.Stat(filePath)
	if err != nil {
		fmt.Printf("错误: 文件不存在: %s\n", filePath)
		fmt.Printf("请将测试文件放在可执行文件同目录下\n")
		os.Exit(1)
	}

	fmt.Printf("文件路径: %s\n", filePath)
	fmt.Printf("文件大小: %.2f MB\n", float64(fileInfo.Size())/(1024*1024))

	// 预读取文件到内存（避免每次请求读磁盘）
	fileData, err := os.ReadFile(filePath)
	if err != nil {
		fmt.Printf("错误: 读取文件失败: %v\n", err)
		os.Exit(1)
	}

	fmt.Printf("文件已加载到内存\n")

	// 统计计数器
	var requestCount atomic.Int64
	var bytesSent atomic.Int64

	// 创建 HTTP handler
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		// 统计
		requestCount.Add(1)

		// 设置响应头
		w.Header().Set("Content-Type", "application/octet-stream")
		w.Header().Set("Content-Length", fmt.Sprintf("%d", len(fileData)))
		w.Header().Set("X-Debug-Mode", "true")

		// 直接写入文件数据
		written, err := w.Write(fileData)
		if err != nil {
			fmt.Printf("写入响应失败: %v\n", err)
			return
		}

		bytesSent.Add(int64(written))
	})

	// 启动统计goroutine
	stopStats := make(chan struct{})
	go func() {
		ticker := time.NewTicker(1 * time.Second)
		defer ticker.Stop()

		lastReq := int64(0)
		lastBytes := int64(0)
		lastTime := time.Now()

		for {
			select {
			case <-ticker.C:
				now := time.Now()
				elapsed := now.Sub(lastTime).Seconds()

				currentReq := requestCount.Load()
				currentBytes := bytesSent.Load()

				reqRate := float64(currentReq-lastReq) / elapsed
				speed := float64(currentBytes-lastBytes) / 1024 / 1024 / elapsed // MB/s

				fmt.Printf("[统计] 请求: %d (%.1f req/s) | 流量: %.2f MB (%.2f MB/s)\n",
					currentReq, reqRate, float64(currentBytes)/(1024*1024), speed)

				lastReq = currentReq
				lastBytes = currentBytes
				lastTime = now

			case <-stopStats:
				return
			}
		}
	}()

	// 创建服务器
	server := &http.Server{
		Addr:         fmt.Sprintf(":%d", port),
		Handler:      handler,
		ReadTimeout:  60 * time.Second,
		WriteTimeout: 60 * time.Second,
	}

	fmt.Println("\n✅ 调试服务器已启动")
	fmt.Println("按 Ctrl+C 退出\n")

	// 启动服务器（非阻塞）
	go func() {
		if err := server.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			fmt.Printf("服务器错误: %v\n", err)
		}
	}()

	// 等待退出信号
	sigChan := make(chan os.Signal, 1)
	signal.Notify(sigChan, os.Interrupt, syscall.SIGTERM)
	<-sigChan

	fmt.Println("\n收到退出信号，正在关闭...")
	close(stopStats)

	// 优雅关闭
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	if err := server.Shutdown(ctx); err != nil {
		fmt.Printf("关闭服务器失败: %v\n", err)
	}

	fmt.Println("服务已退出")
}

// debugModeEnabled 调试模式是否启用
const debugModeEnabled = true
