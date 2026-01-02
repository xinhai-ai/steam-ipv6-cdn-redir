package main

import (
	"crypto/tls"
	"flag"
	"fmt"
	"io"
	"net/http"
	"net/http/httptrace"
	"strconv"
	"sync"
	"sync/atomic"
	"time"
)

const (
	// 测试文件URL
	TestFileURL = "http://st.dl.bscstorage.net/depot/1483871/chunk/aed6df9cf1988b8678c91f0d3a9df2038e649794"
)

// TestConfig 测试配置
type TestConfig struct {
	DirectMode     bool   // 是否直连模式（不使用代理）
	Threads        int    // 并发线程数
	Duration       int    // 测试持续时间（秒）
	WarmupRequests int    // 预热请求次数
}

// RequestMetrics 单次请求的性能指标
type RequestMetrics struct {
	DNSLookup       time.Duration // DNS解析时间
	TCPConnect      time.Duration // TCP连接时间
	TLSHandshake    time.Duration // TLS握手时间
	ServerProcessing time.Duration // 服务器处理时间（到首字节）
	ContentTransfer time.Duration // 内容传输时间
	TotalTime       time.Duration // 总时间
	BytesRead       int64         // 读取字节数
	Error           error         // 错误信息

	// 代理模式下：由 steam-proxy 返回的上游耗时（通过 X-Steam-Proxy-Debug 启用）
	UpstreamDebugOK bool
	UpstreamDNS     time.Duration
	UpstreamConnect time.Duration
	UpstreamTLS     time.Duration
	UpstreamTTFB    time.Duration
	UpstreamReused  bool
	UpstreamCDN     string
	UpstreamAddr    string
}

// AggregatedMetrics 聚合性能指标
type AggregatedMetrics struct {
	TotalRequests     int64         // 总请求数
	SuccessRequests   int64         // 成功请求数
	FailedRequests    int64         // 失败请求数
	TotalBytes        int64         // 总下载字节数
	TotalDuration     time.Duration // 总测试时长
	AvgTTFB           time.Duration // 平均首字节延迟
	AvgTotalTime      time.Duration // 平均总时间
	AvgDownloadSpeed  float64       // 平均下载速度 (MB/s)
	PeakDownloadSpeed float64       // 峰值下载速度 (MB/s)
	MinLatency        time.Duration // 最小延迟
	MaxLatency        time.Duration // 最大延迟
	P50Latency        time.Duration // 50分位延迟
	P95Latency        time.Duration // 95分位延迟
	P99Latency        time.Duration // 99分位延迟

	// 代理上游指标（如果启用 Debug）
	UpstreamDebugRequests int64
	UpstreamReusedRatio   float64
	AvgUpstreamDNS        time.Duration
	AvgUpstreamConnect    time.Duration
	AvgUpstreamTLS        time.Duration
	AvgUpstreamTTFB       time.Duration
}

func main() {
	// 命令行参数
	var config TestConfig
	flag.BoolVar(&config.DirectMode, "direct", true, "直连模式（不使用代理）")
	flag.IntVar(&config.Threads, "threads", 1, "并发线程数")
	flag.IntVar(&config.Duration, "duration", 10, "测试持续时间（秒）")
	flag.IntVar(&config.WarmupRequests, "warmup", 3, "预热请求次数")
	flag.Parse()

	fmt.Println("=== Steam CDN 性能基准测试工具 ===")
	fmt.Printf("测试文件: %s\n", TestFileURL)
	fmt.Printf("测试模式: ")
	if config.DirectMode {
		fmt.Println("直连（无代理）")
	} else {
		fmt.Println("代理")
	}
	fmt.Printf("并发数: %d\n", config.Threads)
	fmt.Printf("测试时长: %d 秒\n\n", config.Duration)

	// 预热
	if config.WarmupRequests > 0 {
		fmt.Printf("开始预热 (%d 次请求)...\n", config.WarmupRequests)
		warmup(&config)
		fmt.Println("预热完成\n")
		time.Sleep(1 * time.Second)
	}

	// 单线程测试
	fmt.Println("=== 单线程性能测试 ===")
	singleThreadMetrics := runSingleThreadTest(&config)
	printSingleThreadResults(singleThreadMetrics)

	time.Sleep(2 * time.Second)

	// 多线程测试
	if config.Threads > 1 {
		fmt.Printf("\n=== 多线程性能测试 (并发数: %d) ===\n", config.Threads)
		multiThreadMetrics := runMultiThreadTest(&config)
		printMultiThreadResults(multiThreadMetrics)
	}
}

// warmup 预热连接池
func warmup(config *TestConfig) {
	client := createHTTPClient(config)
	for i := 0; i < config.WarmupRequests; i++ {
		req, _ := http.NewRequest("GET", TestFileURL, nil)
		if !config.DirectMode {
			req.Header.Set("X-Steam-Proxy-Debug", "1")
		}
		resp, err := client.Do(req)
		if err == nil {
			io.Copy(io.Discard, resp.Body)
			resp.Body.Close()
		}
		time.Sleep(100 * time.Millisecond)
	}
}

// runSingleThreadTest 单线程测试
func runSingleThreadTest(config *TestConfig) []RequestMetrics {
	client := createHTTPClient(config)
	metrics := make([]RequestMetrics, 0)

	// 连续发送5个请求，测试单线程性能
	for i := 0; i < 5; i++ {
		metric := performRequest(config, client, TestFileURL)
		metrics = append(metrics, metric)
		time.Sleep(500 * time.Millisecond) // 避免过于密集
	}

	return metrics
}

// runMultiThreadTest 多线程测试
func runMultiThreadTest(config *TestConfig) *AggregatedMetrics {
	var (
		totalRequests   int64
		successRequests int64
		failedRequests  int64
		totalBytes      int64
		allLatencies    []time.Duration
		latenciesMux    sync.Mutex

		upstreamDebugRequests int64
		upstreamReused        int64
		upstreamDNSNs         int64
		upstreamConnectNs     int64
		upstreamTLSNs         int64
		upstreamTTFBNs        int64
	)

	startTime := time.Now()
	endTime := startTime.Add(time.Duration(config.Duration) * time.Second)

	var wg sync.WaitGroup
	wg.Add(config.Threads)

	// 启动多个goroutine
	for i := 0; i < config.Threads; i++ {
		go func(threadID int) {
			defer wg.Done()

			client := createHTTPClient(config)

			for time.Now().Before(endTime) {
				metric := performRequest(config, client, TestFileURL)
				atomic.AddInt64(&totalRequests, 1)

				if metric.Error == nil {
					atomic.AddInt64(&successRequests, 1)
					atomic.AddInt64(&totalBytes, metric.BytesRead)

					latenciesMux.Lock()
					allLatencies = append(allLatencies, metric.TotalTime)
					latenciesMux.Unlock()

					if metric.UpstreamDebugOK {
						atomic.AddInt64(&upstreamDebugRequests, 1)
						if metric.UpstreamReused {
							atomic.AddInt64(&upstreamReused, 1)
						}
						atomic.AddInt64(&upstreamDNSNs, metric.UpstreamDNS.Nanoseconds())
						atomic.AddInt64(&upstreamConnectNs, metric.UpstreamConnect.Nanoseconds())
						atomic.AddInt64(&upstreamTLSNs, metric.UpstreamTLS.Nanoseconds())
						atomic.AddInt64(&upstreamTTFBNs, metric.UpstreamTTFB.Nanoseconds())
					}
				} else {
					atomic.AddInt64(&failedRequests, 1)
				}
			}
		}(i)
	}

	wg.Wait()
	totalDuration := time.Since(startTime)

	// 计算聚合指标
	return calculateAggregatedMetrics(
		totalRequests,
		successRequests,
		failedRequests,
		totalBytes,
		totalDuration,
		allLatencies,
		upstreamDebugRequests,
		upstreamReused,
		upstreamDNSNs,
		upstreamConnectNs,
		upstreamTLSNs,
		upstreamTTFBNs,
	)
}

func parseHeaderMs(val string) time.Duration {
	if val == "" {
		return 0
	}
	f, err := strconv.ParseFloat(val, 64)
	if err != nil {
		return 0
	}
	return time.Duration(f * float64(time.Millisecond))
}

// performRequest 执行单次HTTP请求并收集指标
func performRequest(config *TestConfig, client *http.Client, url string) RequestMetrics {
	var metric RequestMetrics
	var start, dnsStart, connectStart, tlsStart, firstByteTime time.Time

	// 创建请求追踪
	trace := &httptrace.ClientTrace{
		DNSStart: func(_ httptrace.DNSStartInfo) {
			dnsStart = time.Now()
		},
		DNSDone: func(_ httptrace.DNSDoneInfo) {
			metric.DNSLookup = time.Since(dnsStart)
		},
		ConnectStart: func(_, _ string) {
			connectStart = time.Now()
		},
		ConnectDone: func(_, _ string, err error) {
			if err == nil {
				metric.TCPConnect = time.Since(connectStart)
			}
		},
		TLSHandshakeStart: func() {
			tlsStart = time.Now()
		},
		TLSHandshakeDone: func(_ tls.ConnectionState, err error) {
			if err == nil {
				metric.TLSHandshake = time.Since(tlsStart)
			}
		},
		GotFirstResponseByte: func() {
			firstByteTime = time.Now()
			metric.ServerProcessing = time.Since(start) - metric.DNSLookup - metric.TCPConnect - metric.TLSHandshake
		},
	}

	req, err := http.NewRequest("GET", url, nil)
	if err != nil {
		metric.Error = err
		return metric
	}

	if !config.DirectMode {
		req.Header.Set("X-Steam-Proxy-Debug", "1")
	}
	req = req.WithContext(httptrace.WithClientTrace(req.Context(), trace))

	start = time.Now()
	resp, err := client.Do(req)
	if err != nil {
		metric.Error = err
		metric.TotalTime = time.Since(start)
		return metric
	}
	defer resp.Body.Close()

	metric.UpstreamDNS = parseHeaderMs(resp.Header.Get("X-Steam-Proxy-Upstream-DNSMs"))
	metric.UpstreamConnect = parseHeaderMs(resp.Header.Get("X-Steam-Proxy-Upstream-ConnectMs"))
	metric.UpstreamTLS = parseHeaderMs(resp.Header.Get("X-Steam-Proxy-Upstream-TLSMs"))
	metric.UpstreamTTFB = parseHeaderMs(resp.Header.Get("X-Steam-Proxy-Upstream-TTFBMs"))
	if reused, err := strconv.ParseBool(resp.Header.Get("X-Steam-Proxy-Upstream-Reused")); err == nil {
		metric.UpstreamReused = reused
	}
	metric.UpstreamCDN = resp.Header.Get("X-Steam-Proxy-CDN")
	metric.UpstreamAddr = resp.Header.Get("X-Steam-Proxy-Upstream-Addr")
	metric.UpstreamDebugOK = resp.Header.Get("X-Steam-Proxy-Upstream-TTFBMs") != ""

	// 读取全部内容
	bytesRead, err := io.Copy(io.Discard, resp.Body)
	if err != nil {
		metric.Error = err
		metric.TotalTime = time.Since(start)
		return metric
	}

	metric.BytesRead = bytesRead
	metric.TotalTime = time.Since(start)
	if !firstByteTime.IsZero() {
		metric.ContentTransfer = time.Since(firstByteTime)
	}

	return metric
}

// createHTTPClient 创建HTTP客户端
func createHTTPClient(config *TestConfig) *http.Client {
	transport := &http.Transport{
		MaxIdleConns:        100,
		MaxIdleConnsPerHost: 100,
		IdleConnTimeout:     90 * time.Second,
		TLSHandshakeTimeout: 10 * time.Second,
		DisableKeepAlives:   false,
		DisableCompression:  true, // 禁用压缩，测试原始传输速度
	}

	return &http.Client{
		Transport: transport,
		Timeout:   60 * time.Second,
	}
}

// calculateAggregatedMetrics 计算聚合指标
func calculateAggregatedMetrics(
	totalReq, successReq, failedReq, totalBytes int64,
	duration time.Duration,
	latencies []time.Duration,
	upstreamDebugRequests, upstreamReused, upstreamDNSNs, upstreamConnectNs, upstreamTLSNs, upstreamTTFBNs int64,
) *AggregatedMetrics {
	metrics := &AggregatedMetrics{
		TotalRequests:   totalReq,
		SuccessRequests: successReq,
		FailedRequests:  failedReq,
		TotalBytes:      totalBytes,
		TotalDuration:   duration,
		UpstreamDebugRequests: upstreamDebugRequests,
	}

	if len(latencies) == 0 {
		return metrics
	}

	// 计算平均下载速度 (MB/s)
	totalMB := float64(totalBytes) / (1024 * 1024)
	metrics.AvgDownloadSpeed = totalMB / duration.Seconds()

	// 计算平均延迟
	var totalLatency time.Duration
	metrics.MinLatency = latencies[0]
	metrics.MaxLatency = latencies[0]

	for _, lat := range latencies {
		totalLatency += lat
		if lat < metrics.MinLatency {
			metrics.MinLatency = lat
		}
		if lat > metrics.MaxLatency {
			metrics.MaxLatency = lat
		}
	}

	metrics.AvgTotalTime = totalLatency / time.Duration(len(latencies))
	metrics.AvgTTFB = metrics.AvgTotalTime // 简化，实际应该单独统计

	// 计算百分位数（需要排序）
	sortedLatencies := make([]time.Duration, len(latencies))
	copy(sortedLatencies, latencies)
	sortDurations(sortedLatencies)

	metrics.P50Latency = sortedLatencies[len(sortedLatencies)*50/100]
	metrics.P95Latency = sortedLatencies[len(sortedLatencies)*95/100]
	metrics.P99Latency = sortedLatencies[len(sortedLatencies)*99/100]

	if upstreamDebugRequests > 0 {
		metrics.UpstreamReusedRatio = float64(upstreamReused) / float64(upstreamDebugRequests)
		metrics.AvgUpstreamDNS = time.Duration(upstreamDNSNs / upstreamDebugRequests)
		metrics.AvgUpstreamConnect = time.Duration(upstreamConnectNs / upstreamDebugRequests)
		metrics.AvgUpstreamTLS = time.Duration(upstreamTLSNs / upstreamDebugRequests)
		metrics.AvgUpstreamTTFB = time.Duration(upstreamTTFBNs / upstreamDebugRequests)
	}

	return metrics
}

// sortDurations 排序时间切片（简单冒泡排序）
func sortDurations(durations []time.Duration) {
	n := len(durations)
	for i := 0; i < n; i++ {
		for j := 0; j < n-i-1; j++ {
			if durations[j] > durations[j+1] {
				durations[j], durations[j+1] = durations[j+1], durations[j]
			}
		}
	}
}

// printSingleThreadResults 打印单线程测试结果
func printSingleThreadResults(metrics []RequestMetrics) {
	fmt.Printf("请求次数: %d\n\n", len(metrics))

	var totalDNS, totalTCP, totalTLS, totalServer, totalTransfer, totalTime time.Duration
	var totalBytes int64
	successCount := 0

	for i, m := range metrics {
		if m.Error != nil {
			fmt.Printf("请求 #%d: 失败 - %v\n", i+1, m.Error)
			continue
		}

		successCount++
		totalDNS += m.DNSLookup
		totalTCP += m.TCPConnect
		totalTLS += m.TLSHandshake
		totalServer += m.ServerProcessing
		totalTransfer += m.ContentTransfer
		totalTime += m.TotalTime
		totalBytes += m.BytesRead

		fmt.Printf("请求 #%d:\n", i+1)
		fmt.Printf("  DNS解析:    %8.2f ms\n", m.DNSLookup.Seconds()*1000)
		fmt.Printf("  TCP连接:    %8.2f ms\n", m.TCPConnect.Seconds()*1000)
		fmt.Printf("  TLS握手:    %8.2f ms\n", m.TLSHandshake.Seconds()*1000)
		fmt.Printf("  服务器处理:  %8.2f ms\n", m.ServerProcessing.Seconds()*1000)
		fmt.Printf("  内容传输:    %8.2f ms\n", m.ContentTransfer.Seconds()*1000)
		fmt.Printf("  总时间:     %8.2f ms\n", m.TotalTime.Seconds()*1000)
		fmt.Printf("  文件大小:    %8.2f MB\n", float64(m.BytesRead)/(1024*1024))
		fmt.Printf("  下载速度:    %8.2f MB/s\n\n", float64(m.BytesRead)/(1024*1024)/m.TotalTime.Seconds())

		if m.UpstreamDebugOK {
			if m.UpstreamCDN != "" {
				fmt.Printf("  上游CDN:     %s\n", m.UpstreamCDN)
			}
			if m.UpstreamAddr != "" {
				fmt.Printf("  上游地址:    %s\n", m.UpstreamAddr)
			}
			fmt.Printf("  上游DNS:     %8.2f ms\n", m.UpstreamDNS.Seconds()*1000)
			fmt.Printf("  上游TCP:     %8.2f ms\n", m.UpstreamConnect.Seconds()*1000)
			fmt.Printf("  上游TLS:     %8.2f ms\n", m.UpstreamTLS.Seconds()*1000)
			fmt.Printf("  上游TTFB:    %8.2f ms\n", m.UpstreamTTFB.Seconds()*1000)
			fmt.Printf("  上游复用:    %v\n\n", m.UpstreamReused)
		}
	}

	if successCount > 0 {
		fmt.Println("--- 单线程平均指标 ---")
		fmt.Printf("成功请求:    %d / %d\n", successCount, len(metrics))
		fmt.Printf("平均DNS:     %8.2f ms\n", (totalDNS/time.Duration(successCount)).Seconds()*1000)
		fmt.Printf("平均TCP:     %8.2f ms\n", (totalTCP/time.Duration(successCount)).Seconds()*1000)
		fmt.Printf("平均TLS:     %8.2f ms\n", (totalTLS/time.Duration(successCount)).Seconds()*1000)
		fmt.Printf("平均服务器:   %8.2f ms\n", (totalServer/time.Duration(successCount)).Seconds()*1000)
		fmt.Printf("平均传输:    %8.2f ms\n", (totalTransfer/time.Duration(successCount)).Seconds()*1000)
		fmt.Printf("平均总时间:  %8.2f ms\n", (totalTime/time.Duration(successCount)).Seconds()*1000)
		fmt.Printf("平均速度:    %8.2f MB/s\n", (float64(totalBytes)/(1024*1024))/(totalTime.Seconds()))
	}
}

// printMultiThreadResults 打印多线程测试结果
func printMultiThreadResults(m *AggregatedMetrics) {
	fmt.Printf("测试时长:      %8.2f 秒\n", m.TotalDuration.Seconds())
	fmt.Printf("总请求数:      %8d\n", m.TotalRequests)
	fmt.Printf("成功请求:      %8d\n", m.SuccessRequests)
	fmt.Printf("失败请求:      %8d\n", m.FailedRequests)
	fmt.Printf("总下载量:      %8.2f MB\n", float64(m.TotalBytes)/(1024*1024))
	fmt.Printf("平均延迟:      %8.2f ms\n", m.AvgTotalTime.Seconds()*1000)
	fmt.Printf("最小延迟:      %8.2f ms\n", m.MinLatency.Seconds()*1000)
	fmt.Printf("最大延迟:      %8.2f ms\n", m.MaxLatency.Seconds()*1000)
	fmt.Printf("P50 延迟:      %8.2f ms\n", m.P50Latency.Seconds()*1000)
	fmt.Printf("P95 延迟:      %8.2f ms\n", m.P95Latency.Seconds()*1000)
	fmt.Printf("P99 延迟:      %8.2f ms\n", m.P99Latency.Seconds()*1000)
	fmt.Printf("平均下载速度:   %8.2f MB/s\n", m.AvgDownloadSpeed)
	fmt.Printf("请求速率:      %8.2f req/s\n", float64(m.SuccessRequests)/m.TotalDuration.Seconds())

	if m.UpstreamDebugRequests > 0 {
		fmt.Printf("\n--- 代理上游指标 (X-Steam-Proxy-Debug) ---\n")
		fmt.Printf("样本数:        %8d\n", m.UpstreamDebugRequests)
		fmt.Printf("连接复用率:     %8.2f %%\n", m.UpstreamReusedRatio*100)
		fmt.Printf("平均上游DNS:    %8.2f ms\n", m.AvgUpstreamDNS.Seconds()*1000)
		fmt.Printf("平均上游TCP:    %8.2f ms\n", m.AvgUpstreamConnect.Seconds()*1000)
		fmt.Printf("平均上游TLS:    %8.2f ms\n", m.AvgUpstreamTLS.Seconds()*1000)
		fmt.Printf("平均上游TTFB:   %8.2f ms\n", m.AvgUpstreamTTFB.Seconds()*1000)
	}
}
