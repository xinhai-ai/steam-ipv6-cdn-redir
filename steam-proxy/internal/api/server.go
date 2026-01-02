package api

import (
	"context"
	"fmt"
	"net/http"
	"net/http/pprof"
	"sync"
	"time"

	"github.com/steam-cdn-redir/steam-proxy/internal/config"
	"github.com/steam-cdn-redir/steam-proxy/internal/logger"
	"github.com/steam-cdn-redir/steam-proxy/internal/monitor"
	"github.com/steam-cdn-redir/steam-proxy/internal/proxy"
)

// APIServer API 服务器
type APIServer struct {
	proxyServer *proxy.ProxyServer
	monitor     *monitor.SpeedMonitor
	logger      *logger.Logger
	config      *config.ProxyConfig
	httpServer  *http.Server
	isRunning   bool
	mu          sync.RWMutex
}

// NewAPIServer 创建新的 API 服务器
func NewAPIServer(
	proxyServer *proxy.ProxyServer,
	mon *monitor.SpeedMonitor,
	log *logger.Logger,
	cfg *config.ProxyConfig,
) *APIServer {
	return &APIServer{
		proxyServer: proxyServer,
		monitor:     mon,
		logger:      log,
		config:      cfg,
	}
}

// Start 启动 API 服务器
func (s *APIServer) Start() error {
	s.mu.Lock()
	defer s.mu.Unlock()

	if s.isRunning {
		return fmt.Errorf("API server already running")
	}

	// 创建路由
	mux := http.NewServeMux()

	// 注册路由
	mux.HandleFunc("/api/config", s.handleConfig)
	mux.HandleFunc("/api/status", s.handleStatus)
	mux.HandleFunc("/api/reload", s.handleReload)
	mux.HandleFunc("/api/stop", s.handleStop)
	mux.HandleFunc("/api/health", s.handleHealth)
	mux.HandleFunc("/api/logs/stream", s.handleLogStream)

	// pprof（仅监听本机回环地址）
	mux.HandleFunc("/debug/pprof/", pprof.Index)
	mux.HandleFunc("/debug/pprof/cmdline", pprof.Cmdline)
	mux.HandleFunc("/debug/pprof/profile", pprof.Profile)
	mux.HandleFunc("/debug/pprof/symbol", pprof.Symbol)
	mux.HandleFunc("/debug/pprof/trace", pprof.Trace)

	// 创建 HTTP 服务器
	s.httpServer = &http.Server{
		Addr:    "127.0.0.1:8765",
		Handler: mux,
	}

	// 在独立 goroutine 中启动
	go func() {
		s.logger.Info("API 服务器启动: http://127.0.0.1:8765")
		if err := s.httpServer.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			s.logger.Error(fmt.Sprintf("API 服务器错误: %v", err))
		}
	}()

	s.isRunning = true
	s.logger.Success("API 服务器启动成功")

	return nil
}

// Stop 停止 API 服务器
func (s *APIServer) Stop() error {
	s.mu.Lock()
	defer s.mu.Unlock()

	if !s.isRunning {
		return fmt.Errorf("API server not running")
	}

	s.logger.Info("正在停止 API 服务器...")

	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()

	if err := s.httpServer.Shutdown(ctx); err != nil {
		return fmt.Errorf("failed to shutdown API server: %w", err)
	}

	s.isRunning = false
	s.logger.Info("API 服务器已停止")

	return nil
}

// IsRunning 返回 API 服务器是否正在运行
func (s *APIServer) IsRunning() bool {
	s.mu.RLock()
	defer s.mu.RUnlock()
	return s.isRunning
}
