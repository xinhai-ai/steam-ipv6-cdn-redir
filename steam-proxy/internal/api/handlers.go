package api

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"time"

	"github.com/steam-ipv6-cdn-redir/steam-proxy/internal/config"
)

// StatusResponse 状态响应
type StatusResponse struct {
	IsRunning       bool               `json:"is_running"`
	DownloadSpeed   float64            `json:"download_speed"`   // KB/s
	UploadSpeed     float64            `json:"upload_speed"`     // KB/s
	TotalDownloaded int64              `json:"total_downloaded"` // bytes
	TotalUploaded   int64              `json:"total_uploaded"`   // bytes
	CDNStats        map[string]CDNStat `json:"cdn_stats"`        // 分CDN统计
}

// CDNStat 单个CDN统计
type CDNStat struct {
	Domain          string  `json:"domain"`
	DownloadSpeed   float64 `json:"download_speed"`
	UploadSpeed     float64 `json:"upload_speed"`
	TotalDownloaded int64   `json:"total_downloaded"`
	TotalUploaded   int64   `json:"total_uploaded"`
	RequestCount    int64   `json:"request_count"`
}

// handleConfig 处理配置更新
func (s *APIServer) handleConfig(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	// 读取请求体
	body, err := io.ReadAll(r.Body)
	if err != nil {
		s.logger.Error(fmt.Sprintf("读取配置失败: %v", err))
		http.Error(w, "Failed to read config", http.StatusBadRequest)
		return
	}
	defer r.Body.Close()

	// 解析配置
	newConfig, err := config.FromJSON(body)
	if err != nil {
		s.logger.Error(fmt.Sprintf("解析配置失败: %v", err))
		http.Error(w, "Invalid config", http.StatusBadRequest)
		return
	}

	// 验证配置
	if err := newConfig.Validate(); err != nil {
		s.logger.Error(fmt.Sprintf("配置验证失败: %v", err))
		http.Error(w, fmt.Sprintf("Invalid config: %v", err), http.StatusBadRequest)
		return
	}

	// 更新配置
	s.mu.Lock()
	s.config = newConfig
	s.mu.Unlock()

	// 更新代理服务器配置
	s.logger.Info("正在启动代理服务器...")
	if err := s.proxyServer.UpdateConfig(newConfig); err != nil {
		s.logger.Error(fmt.Sprintf("更新代理配置失败: %v", err))
		http.Error(w, fmt.Sprintf("Failed to update proxy: %v", err), http.StatusInternalServerError)
		return
	}

	s.logger.Success("配置已更新，代理服务器已启动")

	w.WriteHeader(http.StatusOK)
	json.NewEncoder(w).Encode(map[string]string{
		"status": "ok",
	})
}

// handleStatus 处理状态查询
func (s *APIServer) handleStatus(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	// 获取统计数据
	downloadSpeed, uploadSpeed, totalDownloaded, totalUploaded := s.monitor.GetStats()
	cdnStats := s.monitor.GetCDNStats()

	// 转换为响应格式
	cdnStatsMap := make(map[string]CDNStat)
	for domain, stats := range cdnStats {
		cdnStatsMap[domain] = CDNStat{
			Domain:          stats.Domain,
			DownloadSpeed:   stats.DownloadSpeed,
			UploadSpeed:     stats.UploadSpeed,
			TotalDownloaded: stats.TotalDownloaded,
			TotalUploaded:   stats.TotalUploaded,
			RequestCount:    stats.RequestCount,
		}
	}

	response := StatusResponse{
		IsRunning:       s.proxyServer.IsRunning(),
		DownloadSpeed:   downloadSpeed,
		UploadSpeed:     uploadSpeed,
		TotalDownloaded: totalDownloaded,
		TotalUploaded:   totalUploaded,
		CDNStats:        cdnStatsMap,
	}

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(response)
}

// handleReload 处理重载配置
func (s *APIServer) handleReload(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	s.logger.Info("重载配置...")

	s.mu.RLock()
	cfg := s.config
	s.mu.RUnlock()

	if err := s.proxyServer.UpdateConfig(cfg); err != nil {
		s.logger.Error(fmt.Sprintf("重载配置失败: %v", err))
		http.Error(w, fmt.Sprintf("Failed to reload: %v", err), http.StatusInternalServerError)
		return
	}

	s.logger.Success("配置重载成功")

	w.WriteHeader(http.StatusOK)
	json.NewEncoder(w).Encode(map[string]string{
		"status": "ok",
	})
}

// handleStop 处理停止代理
func (s *APIServer) handleStop(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	s.logger.Info("停止代理服务器...")

	if err := s.proxyServer.Stop(); err != nil {
		s.logger.Error(fmt.Sprintf("停止代理失败: %v", err))
		http.Error(w, fmt.Sprintf("Failed to stop: %v", err), http.StatusInternalServerError)
		return
	}

	s.logger.Success("代理服务器已停止")

	w.WriteHeader(http.StatusOK)
	json.NewEncoder(w).Encode(map[string]string{
		"status": "ok",
	})
}

// handleHealth 处理健康检查
func (s *APIServer) handleHealth(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	w.WriteHeader(http.StatusOK)
	json.NewEncoder(w).Encode(map[string]string{
		"status": "healthy",
	})
}

// handleLogStream 处理日志流（SSE）
func (s *APIServer) handleLogStream(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	// 设置 SSE 响应头
	w.Header().Set("Content-Type", "text/event-stream; charset=utf-8")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("Connection", "keep-alive")
	w.Header().Set("Access-Control-Allow-Origin", "*")

	// 订阅日志流
	logChan := s.logger.Subscribe()
	defer s.logger.Unsubscribe(logChan)

	flusher, ok := w.(http.Flusher)
	if !ok {
		http.Error(w, "Streaming not supported", http.StatusInternalServerError)
		return
	}

	var out bytes.Buffer
	out.Grow(512)
	enc := json.NewEncoder(&out)

	// 先发送最近的 50 条日志
	recentLogs := s.logger.GetRecentLogs(50)
	for _, log := range recentLogs {
		out.Reset()
		out.WriteString("data: ")
		if err := enc.Encode(log); err != nil {
			continue
		}
		out.WriteByte('\n')
		if _, err := w.Write(out.Bytes()); err != nil {
			return
		}
		flusher.Flush()
	}

	// 实时推送新日志
	ctx := r.Context()
	ticker := time.NewTicker(30 * time.Second) // 心跳，保持连接
	defer ticker.Stop()

	for {
		select {
		case <-ctx.Done():
			// 客户端断开连接
			return

		case log := <-logChan:
			out.Reset()
			out.WriteString("data: ")
			if err := enc.Encode(log); err != nil {
				continue
			}
			out.WriteByte('\n')
			if _, err := w.Write(out.Bytes()); err != nil {
				return
			}
			flusher.Flush()

		case <-ticker.C:
			// 发送心跳
			_, _ = io.WriteString(w, ": heartbeat\n\n")
			flusher.Flush()
		}
	}
}
