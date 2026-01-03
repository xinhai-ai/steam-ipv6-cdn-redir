package proxy

import (
	"crypto/tls"
	"fmt"
	"io"
	"net/http"
	"net/http/httptrace"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/steam-ipv6-cdn-redir/steam-proxy/internal/config"
	"github.com/steam-ipv6-cdn-redir/steam-proxy/internal/logger"
)

var proxyCopyBufPool = sync.Pool{
	New: func() any {
		return make([]byte, 128*1024) // 128KB 缓冲区，匹配 Steam chunk 大小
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

type upstreamTrace struct {
	dns       time.Duration
	connect   time.Duration
	tls       time.Duration
	ttfb      time.Duration
	reused    bool
	wasIdle   bool
	idleTime  time.Duration
	remoteAddr string
}

// handleProxyRequest 处理代理请求
func (p *ProxyServer) handleProxyRequest(w http.ResponseWriter, r *http.Request) {
	debugUpstream := r.Header.Get("X-Steam-Proxy-Debug") != ""

	// 1. 负载均衡选择CDN
	selectedCDN := p.cdnBalancer.SelectCDN()
	cdnDomain := selectedCDN.Domain

	// 检查 CDN 配置
	if cdnDomain == "" {
		p.logger.Error("负载均衡器返回了空的CDN域名")
		http.Error(w, "No CDN available", http.StatusInternalServerError)
		return
	}

	// 获取配置（检查是否使用TLS）
	cfg := p.configAtomic.Load().(*config.ProxyConfig)
	useTLS := cfg.UseTLS

	// 2. 构造上游 URL（根据配置使用 HTTP 或 HTTPS）
	path := r.URL.Path
	if path == "" {
		path = "/"
	}

	var upstreamURL string
	protocol := "http"
	if useTLS {
		protocol = "https"
	}

	upstreamURL = protocol + "://" + cdnDomain + path
	if r.URL.RawQuery != "" {
		upstreamURL += "?" + r.URL.RawQuery
	}

	// 3. 记录上传流量（如果有请求体）
	if r.ContentLength > 0 {
		p.monitor.RecordUpload(cdnDomain, r.ContentLength)
	}

	// 4. 记录请求数
	p.monitor.RecordRequest(cdnDomain)

	// 4. 创建上游请求
	var body io.Reader
	if r.Method != http.MethodGet && r.Method != http.MethodHead {
		body = r.Body
	}

	upstreamReq, err := http.NewRequestWithContext(r.Context(), r.Method, upstreamURL, body)
	if err != nil {
		p.logger.Error(fmt.Sprintf("创建上游请求失败: %v", err))
		http.Error(w, "Failed to create upstream request", http.StatusInternalServerError)
		return
	}

	var traceData upstreamTrace
	var upstreamStart, dnsStart, connectStart, tlsStart time.Time
	if debugUpstream {
		upstreamStart = time.Now()
		trace := &httptrace.ClientTrace{
			DNSStart: func(_ httptrace.DNSStartInfo) { dnsStart = time.Now() },
			DNSDone: func(_ httptrace.DNSDoneInfo) { traceData.dns = time.Since(dnsStart) },
			ConnectStart: func(_, _ string) { connectStart = time.Now() },
			ConnectDone: func(_, _ string, err error) {
				if err == nil {
					traceData.connect = time.Since(connectStart)
				}
			},
			TLSHandshakeStart: func() { tlsStart = time.Now() },
			TLSHandshakeDone: func(_ tls.ConnectionState, err error) {
				if err == nil {
					traceData.tls = time.Since(tlsStart)
				}
			},
			GotConn: func(info httptrace.GotConnInfo) {
				traceData.reused = info.Reused
				traceData.wasIdle = info.WasIdle
				traceData.idleTime = info.IdleTime
				if info.Conn != nil {
					traceData.remoteAddr = info.Conn.RemoteAddr().String()
				}
			},
			GotFirstResponseByte: func() { traceData.ttfb = time.Since(upstreamStart) },
		}
		upstreamReq = upstreamReq.WithContext(httptrace.WithClientTrace(upstreamReq.Context(), trace))
	}

	// 5. 复制请求头并移除 hop-by-hop headers
	upstreamReq.Header = r.Header.Clone()
	removeHopByHopHeaders(upstreamReq.Header)

	// 移除可能导致问题的头（由 net/http 自动设置）
	upstreamReq.Header.Del("Content-Length")
	upstreamReq.Header.Del("Transfer-Encoding")
	if body != nil {
		upstreamReq.ContentLength = r.ContentLength
	}

	// 注意：不需要手动设置 Host 和 TLS ServerName，Go会自动从URL提取

	// 6. 发送请求到上游（Transport会自动：域名映射 -> IPv6连接 -> TLS握手 -> 连接复用）
	upstreamResp, err := p.httpClient.Do(upstreamReq)
	if err != nil {
		p.logger.Error(fmt.Sprintf("上游请求失败: %v", err))
		http.Error(w, "Bad Gateway", http.StatusBadGateway)
		return
	}
	defer upstreamResp.Body.Close()

	// 7. 记录日志（不再显示IPv6地址，因为是Transport内部自动选择的）
	symbol, level := getLogSymbolAndLevel(upstreamResp.StatusCode)
	displayPath := path
	if len(displayPath) > 80 {
		displayPath = displayPath[:77] + "..."
	}
	p.logger.LogWithCDN(
		logger.LogLevel(level),
		fmt.Sprintf("[代理] %s %d %s %s%s",
			symbol, upstreamResp.StatusCode, r.Method, cdnDomain, displayPath),
		cdnDomain,
	)

	// 复制响应头（移除 hop-by-hop headers）
	respHeader := upstreamResp.Header.Clone()
	removeHopByHopHeaders(respHeader)
	for key, values := range respHeader {
		w.Header()[key] = values
	}

	if debugUpstream {
		w.Header().Set("X-Steam-Proxy-CDN", cdnDomain)
		if traceData.remoteAddr != "" {
			w.Header().Set("X-Steam-Proxy-Upstream-Addr", traceData.remoteAddr)
		}
		w.Header().Set("X-Steam-Proxy-Upstream-Reused", strconv.FormatBool(traceData.reused))
		w.Header().Set("X-Steam-Proxy-Upstream-WasIdle", strconv.FormatBool(traceData.wasIdle))
		w.Header().Set("X-Steam-Proxy-Upstream-IdleMs", strconv.FormatFloat(traceData.idleTime.Seconds()*1000, 'f', 2, 64))
		w.Header().Set("X-Steam-Proxy-Upstream-DNSMs", strconv.FormatFloat(traceData.dns.Seconds()*1000, 'f', 2, 64))
		w.Header().Set("X-Steam-Proxy-Upstream-ConnectMs", strconv.FormatFloat(traceData.connect.Seconds()*1000, 'f', 2, 64))
		w.Header().Set("X-Steam-Proxy-Upstream-TLSMs", strconv.FormatFloat(traceData.tls.Seconds()*1000, 'f', 2, 64))
		w.Header().Set("X-Steam-Proxy-Upstream-TTFBMs", strconv.FormatFloat(traceData.ttfb.Seconds()*1000, 'f', 2, 64))
	}

	// 设置状态码
	w.WriteHeader(upstreamResp.StatusCode)

	// 流式传输响应体（无需频繁 flush，让 TCP 自己批量传输）
	buf := proxyCopyBufPool.Get().([]byte)
	defer proxyCopyBufPool.Put(buf)

	// 使用 io.CopyBuffer + 大缓冲区，避免触发 net/http ResponseWriter.ReadFrom 的 32KB 内部缓冲
	written, copyErr := io.CopyBuffer(countingWriter{w: w}, upstreamResp.Body, buf)
	if written > 0 {
		p.monitor.RecordDownload(cdnDomain, written)
	}
	if copyErr != nil && copyErr != io.EOF {
		p.logger.Warning(fmt.Sprintf("转发响应失败: %v", copyErr))
		return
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
