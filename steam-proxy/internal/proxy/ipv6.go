package proxy

import (
	"context"
	"crypto/tls"
	"net"
	"net/http"
	"time"
)

// CreateIPv6Transport 创建支持HTTPS的IPv6 Transport（带CDN域名映射）
func CreateIPv6Transport(connectTimeout time.Duration, maxConnections, maxHostConnections int, cdnMapper *CDNHostMapper) *http.Transport {
	// 创建 IPv6 Dialer
	dialer := &net.Dialer{
		Timeout:   connectTimeout,
		KeepAlive: 30 * time.Second,
	}

	// 创建自定义 DialContext，支持CDN域名到IPv6的映射
	dialContext := func(ctx context.Context, network, addr string) (net.Conn, error) {
		// 强制使用 IPv6
		if network == "tcp" || network == "tcp4" {
			network = "tcp6"
		}

		// 解析地址（格式: "domain:port" 或 "[ipv6]:port"）
		host, port, err := net.SplitHostPort(addr)
		if err != nil {
			return nil, err
		}

		// 检查是否有CDN域名映射
		if cdnMapper != nil {
			if preferred, candidates, ok := cdnMapper.GetIPv6ForDial(host); ok {
				// 优先使用固定的首选 IPv6；拨号失败才尝试其它候选（不做轮询）
				conn, dialErr := dialer.DialContext(ctx, network, net.JoinHostPort(preferred, port))
				if dialErr == nil {
					return conn, nil
				}

				lastErr := dialErr
				for _, candidate := range candidates {
					if candidate == preferred {
						continue
					}
					conn, dialErr = dialer.DialContext(ctx, network, net.JoinHostPort(candidate, port))
					if dialErr == nil {
						// 将成功地址设为新的首选，避免下次继续碰到坏地址
						_ = cdnMapper.PinIPv6(host, candidate)
						return conn, nil
					}
					lastErr = dialErr
				}
				return nil, lastErr
			}
		}
		// 否则使用原地址（正常DNS解析流程）

		return dialer.DialContext(ctx, network, addr)
	}

	return &http.Transport{
		DialContext: dialContext,

		// TLS配置（支持HTTPS上游连接）
		TLSClientConfig: &tls.Config{
			MinVersion: tls.VersionTLS12,
			MaxVersion: tls.VersionTLS13,
			// TLS会话缓存（关键！大幅减少握手开销）
			ClientSessionCache: tls.NewLRUClientSessionCache(1024),
			// 正常验证证书（SNI会自动从URL提取）
			InsecureSkipVerify: false,
		},

		// 连接池优化（关键性能参数）
		MaxIdleConns:        maxConnections,
		MaxIdleConnsPerHost: maxHostConnections, // 每个CDN保持的空闲连接数
		MaxConnsPerHost:     maxHostConnections * 4, // 允许更多并发连接
		IdleConnTimeout:     90 * time.Second,

		// TLS握手超时
		TLSHandshakeTimeout:   10 * time.Second,
		ExpectContinueTimeout: 1 * time.Second,

		// HTTP/2支持（对大文件传输，HTTP/1.1可能更快）
		ForceAttemptHTTP2: false, // 禁用HTTP/2，减少帧封装和流控开销

		// 性能优化
		DisableCompression: true,  // Steam数据已压缩
		DisableKeepAlives:  false, // 必须启用，否则无法复用连接

		// TCP缓冲区（加大缓冲，减少系统调用频率）
		WriteBufferSize: 256 * 1024, // 256KB（Steam文件通常1MB+）
		ReadBufferSize:  256 * 1024, // 256KB
	}
}
