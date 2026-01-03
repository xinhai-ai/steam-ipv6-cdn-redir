package proxy

import (
	"context"
	"crypto/ecdsa"
	"crypto/rsa"
	"crypto/tls"
	"crypto/x509"
	"encoding/pem"
	"fmt"
	"net/http"
	"sync"
	"sync/atomic"
	"time"

	"github.com/steam-ipv6-cdn-redir/steam-proxy/internal/config"
	"github.com/steam-ipv6-cdn-redir/steam-proxy/internal/logger"
	"github.com/steam-ipv6-cdn-redir/steam-proxy/internal/monitor"
)

// ProxyServer 代理服务器
type ProxyServer struct {
	configAtomic  atomic.Value         // *config.ProxyConfig（无锁读取）
	logger        *logger.Logger
	monitor       *monitor.SpeedMonitor
	httpClient    *http.Client
	httpServer    *http.Server
	httpsServer   *http.Server
	isRunning     bool
	mu            sync.RWMutex
	shutdownChan  chan struct{}
	semaphore     chan struct{}        // 并发限制信号量
	ipv6RR        uint32               // IPv6 轮询计数器（用于多 IPv6 地址分流）
	cdnBalancer   *CDNLoadBalancer     // CDN负载均衡器
	cdnHostMapper *CDNHostMapper       // CDN域名到IPv6映射器
}

// NewProxyServer 创建新的代理服务器
func NewProxyServer(cfg *config.ProxyConfig, mon *monitor.SpeedMonitor, log *logger.Logger) *ProxyServer {
	p := &ProxyServer{
		logger:       log,
		monitor:      mon,
		shutdownChan: make(chan struct{}),
	}
	p.configAtomic.Store(cfg)
	return p
}

// Start 启动代理服务器
func (p *ProxyServer) Start() error {
	p.mu.Lock()
	defer p.mu.Unlock()

	if p.isRunning {
		return fmt.Errorf("proxy server already running")
	}

	cfg := p.configAtomic.Load().(*config.ProxyConfig)

	// 创建并初始化 CDN Host 映射器
	if p.cdnHostMapper == nil {
		p.cdnHostMapper = NewCDNHostMapper()
	}
	// 添加所有CDN域名到IPv6的映射
	for _, cdn := range cfg.CDNs {
		p.cdnHostMapper.Add(cdn.Domain, cdn.IPv6Addresses)
		p.logger.Info(fmt.Sprintf("添加CDN映射: %s -> %d个IPv6地址", cdn.Domain, len(cdn.IPv6Addresses)))
	}

	// 创建 IPv6 HTTP 客户端（传入CDN映射器）
	transport := CreateIPv6Transport(
		time.Duration(cfg.ConnectTimeout)*time.Second,
		cfg.MaxConnections,
		cfg.MaxHostConnections,
		p.cdnHostMapper, // 传入映射器
	)

	p.httpClient = &http.Client{
		Transport: transport,
		Timeout:   time.Duration(cfg.TotalTimeout) * time.Second,
		CheckRedirect: func(req *http.Request, via []*http.Request) error {
			// 不自动跟随重定向
			return http.ErrUseLastResponse
		},
	}

	// 创建 HTTP handler
	handler := http.HandlerFunc(p.handleProxyRequest)

	// 启动 HTTP 服务器
	p.httpServer = &http.Server{
		Addr:    fmt.Sprintf("127.0.0.1:%d", cfg.HTTPPort),
		Handler: handler,
	}

	go func() {
		p.logger.Info(fmt.Sprintf("HTTP 代理服务器启动: http://127.0.0.1:%d", cfg.HTTPPort))
		if err := p.httpServer.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			p.logger.Error(fmt.Sprintf("HTTP 服务器错误: %v", err))
		}
	}()

	// 如果有 SSL 证书，启动 HTTPS 服务器
	if cfg.SSLCertData != "" && cfg.SSLKeyData != "" {
		certPEM, err := cfg.GetSSLCertPEM()
		if err != nil {
			return fmt.Errorf("failed to decode SSL cert: %w", err)
		}

		keyPEM, err := cfg.GetSSLKeyPEM()
		if err != nil {
			return fmt.Errorf("failed to decode SSL key: %w", err)
		}

		// 解析 PEM 块
		keyBlock, _ := pem.Decode(keyPEM)
		if keyBlock == nil {
			return fmt.Errorf("failed to decode PEM block containing private key")
		}

		// 检查私钥是否加密
		var keyDER []byte
		if x509.IsEncryptedPEMBlock(keyBlock) {
			// 私钥已加密，使用密码解密
			if cfg.SSLPassword == "" {
				p.logger.Warning("私钥已加密但未提供密码，尝试不启动 HTTPS")
				// 不启动 HTTPS 服务器，只启动 HTTP
				p.isRunning = true
				p.logger.Success("代理服务器启动成功（仅 HTTP）")
				return nil
			}

			p.logger.Info("正在解密私钥...")
			keyDER, err = x509.DecryptPEMBlock(keyBlock, []byte(cfg.SSLPassword))
			if err != nil {
				return fmt.Errorf("failed to decrypt private key: %w (check password)", err)
			}
		} else {
			// 私钥未加密
			keyDER = keyBlock.Bytes
		}

		// 解析私钥（尝试多种格式）
		var privateKey interface{}

		// 尝试 PKCS8 格式
		privateKey, err = x509.ParsePKCS8PrivateKey(keyDER)
		if err != nil {
			// 尝试 PKCS1 RSA 格式
			privateKey, err = x509.ParsePKCS1PrivateKey(keyDER)
			if err != nil {
				// 尝试 EC 私钥
				privateKey, err = x509.ParseECPrivateKey(keyDER)
				if err != nil {
					return fmt.Errorf("failed to parse private key: %w", err)
				}
			}
		}

		// 将私钥编码回 PEM 格式（未加密）
		var privateKeyPEM []byte
		switch key := privateKey.(type) {
		case *rsa.PrivateKey:
			privateKeyPEM = pem.EncodeToMemory(&pem.Block{
				Type:  "RSA PRIVATE KEY",
				Bytes: x509.MarshalPKCS1PrivateKey(key),
			})
		case *ecdsa.PrivateKey:
			keyBytes, err := x509.MarshalECPrivateKey(key)
			if err != nil {
				return fmt.Errorf("failed to marshal EC private key: %w", err)
			}
			privateKeyPEM = pem.EncodeToMemory(&pem.Block{
				Type:  "EC PRIVATE KEY",
				Bytes: keyBytes,
			})
		default:
			return fmt.Errorf("unsupported private key type")
		}

		// 使用解密后的私钥加载证书
		cert, err := tls.X509KeyPair(certPEM, privateKeyPEM)
		if err != nil {
			return fmt.Errorf("failed to load SSL certificate: %w", err)
		}

		tlsConfig := &tls.Config{
			Certificates: []tls.Certificate{cert},
			MinVersion:   tls.VersionTLS12,
		}

		p.httpsServer = &http.Server{
			Addr:      fmt.Sprintf("127.0.0.1:%d", cfg.HTTPSPort),
			Handler:   handler,
			TLSConfig: tlsConfig,
		}

		go func() {
			p.logger.Info(fmt.Sprintf("HTTPS 代理服务器启动: https://127.0.0.1:%d", cfg.HTTPSPort))
			if err := p.httpsServer.ListenAndServeTLS("", ""); err != nil && err != http.ErrServerClosed {
				p.logger.Error(fmt.Sprintf("HTTPS 服务器错误: %v", err))
			}
		}()
	}

	p.isRunning = true
	p.logger.Success("代理服务器启动成功")

	return nil
}

// Stop 停止代理服务器
func (p *ProxyServer) Stop() error {
	p.mu.Lock()
	defer p.mu.Unlock()

	if !p.isRunning {
		return fmt.Errorf("proxy server not running")
	}

	p.logger.Info("正在停止代理服务器...")

	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()

	// 停止 HTTP 服务器
	if p.httpServer != nil {
		if err := p.httpServer.Shutdown(ctx); err != nil {
			p.logger.Warning(fmt.Sprintf("HTTP 服务器关闭错误: %v", err))
		}
	}

	// 停止 HTTPS 服务器
	if p.httpsServer != nil {
		if err := p.httpsServer.Shutdown(ctx); err != nil {
			p.logger.Warning(fmt.Sprintf("HTTPS 服务器关闭错误: %v", err))
		}
	}

	// 关闭 HTTP 客户端连接
	if p.httpClient != nil {
		p.httpClient.CloseIdleConnections()
	}

	p.isRunning = false
	p.logger.Info("代理服务器已停止")

	return nil
}

// UpdateConfig 更新配置并启动/重启
func (p *ProxyServer) UpdateConfig(cfg *config.ProxyConfig) error {
	wasRunning := p.isRunning

	if wasRunning {
		if err := p.Stop(); err != nil {
			return fmt.Errorf("failed to stop server: %w", err)
		}
	}

	// 初始化CDN统计
	cdnDomains := make([]string, len(cfg.CDNs))
	for i, cdn := range cfg.CDNs {
		cdnDomains[i] = cdn.Domain
	}
	p.monitor.InitializeCDNs(cdnDomains)

	// 更新负载均衡器
	if p.cdnBalancer == nil {
		p.cdnBalancer = NewCDNLoadBalancer(cfg.CDNs)
	} else {
		p.cdnBalancer.UpdateCDNs(cfg.CDNs)
	}

	// 原子更新配置（无锁）
	p.configAtomic.Store(cfg)

	p.logger.Info(fmt.Sprintf("配置已更新，共 %d 个CDN", len(cfg.CDNs)))

	// 总是启动代理服务器（无论之前是否在运行）
	if err := p.Start(); err != nil {
		return fmt.Errorf("failed to start server: %w", err)
	}

	return nil
}

// IsRunning 返回服务器是否正在运行
func (p *ProxyServer) IsRunning() bool {
	p.mu.RLock()
	defer p.mu.RUnlock()
	return p.isRunning
}
