package monitor

import (
	"fmt"
	"sync"
	"sync/atomic"
	"time"
)

// StatsEvent 统计事件（用于异步channel）
type StatsEvent struct {
	CDNDomain string
	Bytes     int64
	IsUpload  bool // true=上传, false=下载
}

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

// SpeedMonitor 速度监控器（异步统计）
type SpeedMonitor struct {
	// 当前周期的字节数（使用 atomic 操作）
	downloadBytes   int64
	uploadBytes     int64
	totalDownloaded int64
	totalUploaded   int64

	// 当前速度（KB/s）
	downloadSpeed float64
	uploadSpeed   float64

	// 上次更新时间
	lastUpdate time.Time

	// 分CDN统计（使用 sync.Map 避免锁竞争）
	cdnStats sync.Map // key: string (domain), value: *CDNStats

	// 异步统计channel（缓冲10000，足够高性能）
	statsChan chan StatsEvent

	// 读写锁（仅保护速度和时间）
	mu sync.RWMutex

	// 停止信号
	stopChan chan struct{}
	stopOnce sync.Once
	stopped  atomic.Bool
	wg       sync.WaitGroup
}

// NewSpeedMonitor 创建新的速度监控器
func NewSpeedMonitor() *SpeedMonitor {
	m := &SpeedMonitor{
		lastUpdate: time.Now(),
		statsChan:  make(chan StatsEvent, 10000), // 大缓冲区，避免阻塞
		stopChan:   make(chan struct{}),
	}

	// 启动异步统计处理goroutine
	m.wg.Add(1)
	go m.statsWorker()

	return m
}

// statsWorker 后台异步处理统计事件（批量优化）
func (m *SpeedMonitor) statsWorker() {
	defer m.wg.Done()

	// 批量缓冲区（减少atomic操作频率）
	const batchSize = 100
	batch := make([]StatsEvent, 0, batchSize)

	flushBatch := func() {
		if len(batch) == 0 {
			return
		}

		// 批量聚合统计
		globalDown := int64(0)
		globalUp := int64(0)
		cdnAgg := make(map[string]struct{ down, up int64 })

		for _, event := range batch {
			if event.IsUpload {
				globalUp += event.Bytes
				if event.CDNDomain != "" {
					stats := cdnAgg[event.CDNDomain]
					stats.up += event.Bytes
					cdnAgg[event.CDNDomain] = stats
				}
			} else {
				globalDown += event.Bytes
				if event.CDNDomain != "" {
					stats := cdnAgg[event.CDNDomain]
					stats.down += event.Bytes
					cdnAgg[event.CDNDomain] = stats
				}
			}
		}

		// 一次性更新全局统计
		atomic.AddInt64(&m.downloadBytes, globalDown)
		atomic.AddInt64(&m.totalDownloaded, globalDown)
		atomic.AddInt64(&m.uploadBytes, globalUp)
		atomic.AddInt64(&m.totalUploaded, globalUp)

		// 批量更新CDN统计
		for domain, agg := range cdnAgg {
			if value, ok := m.cdnStats.Load(domain); ok {
				stats := value.(*CDNStats)
				atomic.AddInt64(&stats.DownloadBytes, agg.down)
				atomic.AddInt64(&stats.TotalDownloaded, agg.down)
				atomic.AddInt64(&stats.UploadBytes, agg.up)
				atomic.AddInt64(&stats.TotalUploaded, agg.up)
			}
		}

		batch = batch[:0] // 清空批次
	}

	ticker := time.NewTicker(10 * time.Millisecond) // 每10ms刷新一次批次
	defer ticker.Stop()

	for {
		select {
		case event := <-m.statsChan:
			batch = append(batch, event)
			if len(batch) >= batchSize {
				flushBatch()
			}

		case <-ticker.C:
			flushBatch() // 定时刷新，避免数据积压

		case <-m.stopChan:
			// 停止前尽量处理剩余事件（不关闭 statsChan，避免并发发送导致 panic）
			for {
				select {
				case event := <-m.statsChan:
					batch = append(batch, event)
					if len(batch) >= batchSize {
						flushBatch()
					}
				default:
					flushBatch()
					return
				}
			}
			return
		}
	}
}

// Stop 停止监控器（清理资源）
func (m *SpeedMonitor) Stop() {
	m.stopOnce.Do(func() {
		m.stopped.Store(true)
		close(m.stopChan)
	})
	m.wg.Wait()
}

// RecordDownload 记录下载字节数（完全异步，零开销）
func (m *SpeedMonitor) RecordDownload(cdnDomain string, bytes int64) {
	if m.stopped.Load() {
		return
	}
	// 非阻塞发送到channel（如果满了则丢弃，保证不阻塞转发）
	select {
	case m.statsChan <- StatsEvent{CDNDomain: cdnDomain, Bytes: bytes, IsUpload: false}:
	default:
		// channel满了，丢弃本次统计（优先保证转发性能）
	}
}

// RecordRequest 记录请求数（每个请求调用一次）
func (m *SpeedMonitor) RecordRequest(cdnDomain string) {
	if cdnDomain != "" {
		if value, ok := m.cdnStats.Load(cdnDomain); ok {
			stats := value.(*CDNStats)
			atomic.AddInt64(&stats.RequestCount, 1)
		}
	}
}

// RecordUpload 记录上传字节数（完全异步，零开销）
func (m *SpeedMonitor) RecordUpload(cdnDomain string, bytes int64) {
	if m.stopped.Load() {
		return
	}
	// 非阻塞发送到channel
	select {
	case m.statsChan <- StatsEvent{CDNDomain: cdnDomain, Bytes: bytes, IsUpload: true}:
	default:
		// channel满了，丢弃本次统计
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

	// 分CDN速度计算（使用 Range 遍历 sync.Map）
	m.cdnStats.Range(func(key, value interface{}) bool {
		stats := value.(*CDNStats)
		downloadBytes := atomic.SwapInt64(&stats.DownloadBytes, 0)
		uploadBytes := atomic.SwapInt64(&stats.UploadBytes, 0)
		stats.DownloadSpeed = float64(downloadBytes) / 1024.0 / elapsed
		stats.UploadSpeed = float64(uploadBytes) / 1024.0 / elapsed
		return true // 继续遍历
	})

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

	// 重置CDN统计（使用 Range 遍历 sync.Map）
	m.cdnStats.Range(func(key, value interface{}) bool {
		stats := value.(*CDNStats)
		atomic.StoreInt64(&stats.DownloadBytes, 0)
		atomic.StoreInt64(&stats.UploadBytes, 0)
		atomic.StoreInt64(&stats.TotalDownloaded, 0)
		atomic.StoreInt64(&stats.TotalUploaded, 0)
		atomic.StoreInt64(&stats.RequestCount, 0)
		stats.DownloadSpeed = 0
		stats.UploadSpeed = 0
		return true
	})
}

// InitializeCDNs 初始化CDN统计（使用 sync.Map，无需加锁）
func (m *SpeedMonitor) InitializeCDNs(cdns []string) {
	// 清空旧数据
	m.cdnStats.Range(func(key, value interface{}) bool {
		m.cdnStats.Delete(key)
		return true
	})

	// 添加新CDN
	for _, domain := range cdns {
		m.cdnStats.Store(domain, &CDNStats{Domain: domain})
	}
}

// GetCDNStats 获取所有CDN统计
func (m *SpeedMonitor) GetCDNStats() map[string]CDNStats {
	m.mu.RLock()
	defer m.mu.RUnlock()

	result := make(map[string]CDNStats)
	m.cdnStats.Range(func(key, value interface{}) bool {
		domain := key.(string)
		stats := value.(*CDNStats)
		result[domain] = CDNStats{
			Domain:          stats.Domain,
			TotalDownloaded: atomic.LoadInt64(&stats.TotalDownloaded),
			TotalUploaded:   atomic.LoadInt64(&stats.TotalUploaded),
			DownloadSpeed:   stats.DownloadSpeed,
			UploadSpeed:     stats.UploadSpeed,
			RequestCount:    atomic.LoadInt64(&stats.RequestCount),
		}
		return true
	})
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
