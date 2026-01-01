package proxy

import (
	"context"
	"net"
	"net/http"
	"time"
)

// CreateIPv6Transport 创建强制使用 IPv6 的 HTTP Transport
func CreateIPv6Transport(connectTimeout time.Duration, maxConnections, maxHostConnections int) *http.Transport {
	// 创建 IPv6 Dialer
	dialer := &net.Dialer{
		Timeout:   connectTimeout,
		KeepAlive: 60 * time.Second,
		// 关键：只使用 IPv6
		Resolver: &net.Resolver{
			PreferGo: true,
			Dial: func(ctx context.Context, network, address string) (net.Conn, error) {
				// 强制使用 IPv6 DNS
				d := net.Dialer{
					Timeout: connectTimeout,
				}
				return d.DialContext(ctx, "udp6", address)
			},
		},
	}

	// 创建自定义 DialContext，强制使用 IPv6
	dialContext := func(ctx context.Context, network, addr string) (net.Conn, error) {
		// 将 tcp 替换为 tcp6，强制使用 IPv6
		if network == "tcp" || network == "tcp4" {
			network = "tcp6"
		}
		return dialer.DialContext(ctx, network, addr)
	}

	return &http.Transport{
		DialContext:           dialContext,
		MaxIdleConns:          maxConnections,
		MaxIdleConnsPerHost:   maxHostConnections,
		MaxConnsPerHost:       maxHostConnections,
		IdleConnTimeout:       90 * time.Second,
		TLSHandshakeTimeout:   10 * time.Second,
		ExpectContinueTimeout: 1 * time.Second,
		// 性能优化
		DisableCompression: true,
		DisableKeepAlives:  false,
		// TCP 优化
		WriteBufferSize: 8 * 1024, // 8KB
		ReadBufferSize:  8 * 1024, // 8KB
	}
}
