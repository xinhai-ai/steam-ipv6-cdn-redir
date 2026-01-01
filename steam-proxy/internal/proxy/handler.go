package proxy

import (
	"fmt"
	"io"
	"net/http"
	"strings"
	"sync"
	"sync/atomic"

	"github.com/steam-cdn-redir/steam-proxy/internal/logger"
)

var proxyCopyBufPool = sync.Pool{
	New: func() any {
		return make([]byte, 10*1024) // 
	},
}

// hop-by-hop headers (RFC 7230, section 6.1)
var hopByHopHeaders = []string{
	"Connection",
	"Proxy-Connection",
	"Keep-Alive",
	"Proxy-Authenticate",
	"Proxy-Authorization",
	"TE",
	"Trailer",
	"Transfer-Encoding",
	"Upgrade",
}

func removeHopByHopHeaders(h http.Header) {
	// Connection: keep-alive, Upgrade, etc. may list additional hop-by-hop headers.
	if c := h.Get("Connection"); c != "" {
		for _, f := range strings.Split(c, ",") {
			if f = strings.TrimSpace(f); f != "" {
				h.Del(f)
			}
		}
	}
	for _, key := range hopByHopHeaders {
		h.Del(key)
	}
}

type countingWriter struct {
	w      io.Writer
	record func(int64)
}

func (cw countingWriter) Write(p []byte) (int, error) {
	n, err := cw.w.Write(p)
	if n > 0 && cw.record != nil {
		cw.record(int64(n))
	}
	return n, err
}

// handleProxyRequest 处理代理请求
func (p *ProxyServer) handleProxyRequest(w http.ResponseWriter, r *http.Request) {
	// 1. 选择CDN（负载均衡）
	selectedCDN := p.cdnBalancer.SelectCDN()
	cdnDomain := selectedCDN.Domain
	ipv6Addrs := selectedCDN.IPv6Addresses

	// 检查 IPv6 地址
	if len(ipv6Addrs) == 0 {
		p.logger.Error(fmt.Sprintf("CDN %s 没有可用的 IPv6 地址", cdnDomain))
		http.Error(w, "No IPv6 address available", http.StatusInternalServerError)
		return
	}

	// 对多 IPv6 地址做轮询分流（Steam 多线程分片下载通常会产生大量并发请求）。
	startIdx := 0
	if len(ipv6Addrs) > 1 {
		startIdx = int(atomic.AddUint32(&p.ipv6RR, 1)-1) % len(ipv6Addrs)
	}

	// 构造上游 URL（使用 IPv6 地址）
	path := r.URL.Path
	if path == "" {
		path = "/"
	}

	// 记录上传流量（如果有请求体）
	if r.ContentLength > 0 {
		p.monitor.RecordUpload(cdnDomain, r.ContentLength)
	}

	// 仅对无请求体的 GET/HEAD 做快速重试（不同 IPv6），提升可用性与多线程总体速度。
	canRetry := (r.Method == http.MethodGet || r.Method == http.MethodHead) && r.ContentLength <= 0
	maxAttempts := 1
	if canRetry {
		maxAttempts = len(ipv6Addrs)
	}

	var (
		upstreamResp *http.Response
		err          error
		ipv6Addr     string
	)

	for attempt := 0; attempt < maxAttempts; attempt++ {
		if r.Context().Err() != nil {
			return
		}

		ipv6Addr = ipv6Addrs[(startIdx+attempt)%len(ipv6Addrs)]

		// 构造完整的上游 URL
		var upstreamURL string
		if r.URL.RawQuery != "" {
			upstreamURL = fmt.Sprintf("http://[%s]%s?%s", ipv6Addr, path, r.URL.RawQuery)
		} else {
			upstreamURL = fmt.Sprintf("http://[%s]%s", ipv6Addr, path)
		}

		var body io.Reader
		if r.Method != http.MethodGet && r.Method != http.MethodHead {
			body = r.Body
		}

		// 创建上游请求
		upstreamReq, reqErr := http.NewRequestWithContext(r.Context(), r.Method, upstreamURL, body)
		if reqErr != nil {
			p.logger.Error(fmt.Sprintf("创建上游请求失败: %v", reqErr))
			http.Error(w, "Failed to create upstream request", http.StatusInternalServerError)
			return
		}

		// 复制请求头并移除 hop-by-hop headers
		upstreamReq.Header = r.Header.Clone()
		removeHopByHopHeaders(upstreamReq.Header)

		// Range 分片请求必须避免压缩（避免破坏 Content-Range/长度与浪费 CPU）
		if r.Header.Get("Range") != "" {
			upstreamReq.Header.Set("Accept-Encoding", "identity")
		}

		// 设置 Host 头为原始 CDN 域名
		upstreamReq.Header.Del("Host")
		upstreamReq.Host = cdnDomain

		// 移除可能导致问题的头（由 net/http 自动设置）
		upstreamReq.Header.Del("Content-Length")
		upstreamReq.Header.Del("Transfer-Encoding")
		if body != nil {
			upstreamReq.ContentLength = r.ContentLength
		}

		// 发送请求到上游
		upstreamResp, err = p.httpClient.Do(upstreamReq)
		if err == nil {
			break
		}
	}

	if err != nil {
		p.logger.Error(fmt.Sprintf("上游请求失败: %v", err))
		http.Error(w, "Bad Gateway", http.StatusBadGateway)
		return
	}
	defer upstreamResp.Body.Close()

	// 记录日志
	symbol, level := getLogSymbolAndLevel(upstreamResp.StatusCode)
	displayPath := path
	if len(displayPath) > 80 {
		displayPath = displayPath[:77] + "..."
	}
	p.logger.LogWithCDN(
		logger.LogLevel(level),
		fmt.Sprintf("[代理] %s %d %s %s%s -> [%s]",
			symbol, upstreamResp.StatusCode, r.Method, cdnDomain, displayPath, ipv6Addr),
		cdnDomain,
	)

	// 复制响应头（移除 hop-by-hop headers）
	respHeader := upstreamResp.Header.Clone()
	removeHopByHopHeaders(respHeader)
	for key, values := range respHeader {
		for _, value := range values {
			w.Header().Add(key, value)
		}
	}

	// 设置状态码
	w.WriteHeader(upstreamResp.StatusCode)

	// 流式传输响应体（优化：大文件不频繁 flush，减少系统调用开销）
	buf := proxyCopyBufPool.Get().([]byte)
	defer proxyCopyBufPool.Put(buf)

	// 获取 Flusher（仅在支持时使用）
	flusher, canFlush := w.(http.Flusher)

	// 手动流式传输，控制 flush 频率
	totalBytes := int64(0)
	for {
		n, readErr := upstreamResp.Body.Read(buf)
		if n > 0 {
			// 统计流量
			p.monitor.RecordDownload(cdnDomain, int64(n))
			totalBytes += int64(n)

			// 写入响应
			if _, writeErr := w.Write(buf[:n]); writeErr != nil {
				p.logger.Warning(fmt.Sprintf("写入响应失败: %v", writeErr))
				return
			}

			// 低延迟策略：每 128KB flush 一次，或首 32KB 立即 flush
			if canFlush && (totalBytes <= 32*1024 || totalBytes%(32*1024) == 0) {
				flusher.Flush()
			}
		}

		if readErr != nil {
			if readErr != io.EOF {
				p.logger.Warning(fmt.Sprintf("读取上游响应失败: %v", readErr))
			}
			break
		}
	}
}

// getLogSymbolAndLevel 根据状态码获取日志符号和级别
func getLogSymbolAndLevel(statusCode int) (string, string) {
	switch {
	case statusCode >= 200 && statusCode < 300:
		return "✓", "SUCCESS"
	case statusCode >= 300 && statusCode < 400:
		return "→", "INFO"
	case statusCode >= 400 && statusCode < 500:
		return "⚠", "WARNING"
	default:
		return "✗", "ERROR"
	}
}

// shouldSkipHeader 判断是否应该跳过某个响应头
func shouldSkipHeader(key string) bool {
	key = strings.ToLower(key)
	return key == "content-length" || key == "transfer-encoding" || key == "connection"
}
