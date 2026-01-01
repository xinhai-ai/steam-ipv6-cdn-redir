package monitor

import (
	"fmt"
	"sync"
	"sync/atomic"
	"time"
)

// CDNStats 单个CDN统计
type CDNStats struct {
	Domain          string
	DownloadBytes   int64
	UploadBytes     int64
	TotalDownloaded int64
	TotalUploaded   int64
	DownloadSpeed   float64
	UploadSpeed     float64
	RequestCount    int64
}

// SpeedMonitor 速度监控器
type SpeedMonitor struct {
	// 当前周期的字节数（使用 atomic 操作）
	// 使用 padding 避免 false sharing
	downloadBytes   int64
	_padding1       [7]int64 // 缓存行填充（避免 false sharing）
	uploadBytes     int64
	_padding2       [7]int64 // 缓存行填充
	totalDownloaded int64
	_padding3       [7]int64 // 缓存行填充
	totalUploaded   int64
	_padding4       [7]int64 // 缓存行填充

	// 当前速度（KB/s）
	downloadSpeed float64
	uploadSpeed   float64

	// 上次更新时间
	lastUpdate time.Time

	// 分CDN统计（新增）
	cdnStats map[string]*CDNStats

	// 读写锁（保护速度和时间）
	mu sync.RWMutex
}

// NewSpeedMonitor 创建新的速度监控器
func NewSpeedMonitor() *SpeedMonitor {
	return &SpeedMonitor{
		lastUpdate: time.Now(),
		cdnStats:   make(map[string]*CDNStats),
	}
}

// RecordDownload 记录下载字节数（线程安全）
func (m *SpeedMonitor) RecordDownload(cdnDomain string, bytes int64) {
	// 全局统计
	atomic.AddInt64(&m.downloadBytes, bytes)
	atomic.AddInt64(&m.totalDownloaded, bytes)

	// CDN统计
	if cdnDomain != "" {
		m.mu.Lock()
		if stats, ok := m.cdnStats[cdnDomain]; ok {
			atomic.AddInt64(&stats.DownloadBytes, bytes)
			atomic.AddInt64(&stats.TotalDownloaded, bytes)
			atomic.AddInt64(&stats.RequestCount, 1)
		}
		m.mu.Unlock()
	}
}

// RecordUpload 记录上传字节数（线程安全）
func (m *SpeedMonitor) RecordUpload(cdnDomain string, bytes int64) {
	// 全局统计
	atomic.AddInt64(&m.uploadBytes, bytes)
	atomic.AddInt64(&m.totalUploaded, bytes)

	// CDN统计
	if cdnDomain != "" {
		m.mu.Lock()
		if stats, ok := m.cdnStats[cdnDomain]; ok {
			atomic.AddInt64(&stats.UploadBytes, bytes)
			atomic.AddInt64(&stats.TotalUploaded, bytes)
		}
		m.mu.Unlock()
	}
}

// Calculate 计算当前速度（应该每秒调用一次）
func (m *SpeedMonitor) Calculate() {
	m.mu.Lock()
	defer m.mu.Unlock()

	now := time.Now()
	elapsed := now.Sub(m.lastUpdate).Seconds()

	if elapsed <= 0 {
		return
	}

	// 读取并重置当前周期字节数
	downloadBytes := atomic.SwapInt64(&m.downloadBytes, 0)
	uploadBytes := atomic.SwapInt64(&m.uploadBytes, 0)

	// 计算全局速度（KB/s）
	m.downloadSpeed = float64(downloadBytes) / 1024.0 / elapsed
	m.uploadSpeed = float64(uploadBytes) / 1024.0 / elapsed

	// 分CDN速度计算
	for _, stats := range m.cdnStats {
		downloadBytes := atomic.SwapInt64(&stats.DownloadBytes, 0)
		uploadBytes := atomic.SwapInt64(&stats.UploadBytes, 0)
		stats.DownloadSpeed = float64(downloadBytes) / 1024.0 / elapsed
		stats.UploadSpeed = float64(uploadBytes) / 1024.0 / elapsed
	}

	m.lastUpdate = now
}

// GetStats 获取统计数据（线程安全）
func (m *SpeedMonitor) GetStats() (downloadSpeed, uploadSpeed float64, totalDownloaded, totalUploaded int64) {
	m.mu.RLock()
	defer m.mu.RUnlock()

	downloadSpeed = m.downloadSpeed
	uploadSpeed = m.uploadSpeed
	totalDownloaded = atomic.LoadInt64(&m.totalDownloaded)
	totalUploaded = atomic.LoadInt64(&m.totalUploaded)

	return
}

// Reset 重置所有统计数据
func (m *SpeedMonitor) Reset() {
	m.mu.Lock()
	defer m.mu.Unlock()

	atomic.StoreInt64(&m.downloadBytes, 0)
	atomic.StoreInt64(&m.uploadBytes, 0)
	atomic.StoreInt64(&m.totalDownloaded, 0)
	atomic.StoreInt64(&m.totalUploaded, 0)

	m.downloadSpeed = 0
	m.uploadSpeed = 0
	m.lastUpdate = time.Now()

	// 重置CDN统计
	for _, stats := range m.cdnStats {
		atomic.StoreInt64(&stats.DownloadBytes, 0)
		atomic.StoreInt64(&stats.UploadBytes, 0)
		atomic.StoreInt64(&stats.TotalDownloaded, 0)
		atomic.StoreInt64(&stats.TotalUploaded, 0)
		atomic.StoreInt64(&stats.RequestCount, 0)
		stats.DownloadSpeed = 0
		stats.UploadSpeed = 0
	}
}

// InitializeCDNs 初始化CDN统计
func (m *SpeedMonitor) InitializeCDNs(cdns []string) {
	m.mu.Lock()
	defer m.mu.Unlock()

	m.cdnStats = make(map[string]*CDNStats)
	for _, domain := range cdns {
		m.cdnStats[domain] = &CDNStats{Domain: domain}
	}
}

// GetCDNStats 获取所有CDN统计
func (m *SpeedMonitor) GetCDNStats() map[string]CDNStats {
	m.mu.RLock()
	defer m.mu.RUnlock()

	result := make(map[string]CDNStats)
	for domain, stats := range m.cdnStats {
		result[domain] = CDNStats{
			Domain:          stats.Domain,
			TotalDownloaded: atomic.LoadInt64(&stats.TotalDownloaded),
			TotalUploaded:   atomic.LoadInt64(&stats.TotalUploaded),
			DownloadSpeed:   stats.DownloadSpeed,
			UploadSpeed:     stats.UploadSpeed,
			RequestCount:    atomic.LoadInt64(&stats.RequestCount),
		}
	}
	return result
}

// FormatSpeed 格式化速度显示
func FormatSpeed(bytesPerSecond float64) string {
	// 输入是 KB/s
	if bytesPerSecond < 1024 {
		return fmt.Sprintf("%.2f KB/s", bytesPerSecond)
	}

	mbps := bytesPerSecond / 1024.0
	if mbps < 1024 {
		return fmt.Sprintf("%.2f MB/s", mbps)
	}

	gbps := mbps / 1024.0
	return fmt.Sprintf("%.2f GB/s", gbps)
}

// FormatBytes 格式化字节数显示
func FormatBytes(bytes int64) string {
	if bytes < 1024 {
		return fmt.Sprintf("%d B", bytes)
	}

	kb := float64(bytes) / 1024.0
	if kb < 1024 {
		return fmt.Sprintf("%.2f KB", kb)
	}

	mb := kb / 1024.0
	if mb < 1024 {
		return fmt.Sprintf("%.2f MB", mb)
	}

	gb := mb / 1024.0
	if gb < 1024 {
		return fmt.Sprintf("%.2f GB", gb)
	}

	tb := gb / 1024.0
	return fmt.Sprintf("%.2f TB", tb)
}
