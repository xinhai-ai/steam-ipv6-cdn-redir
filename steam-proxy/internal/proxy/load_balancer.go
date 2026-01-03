package proxy

import (
	"sync"
	"sync/atomic"

	"github.com/steam-ipv6-cdn-redir/steam-proxy/internal/config"
)

// CDNLoadBalancer CDN负载均衡器
type CDNLoadBalancer struct {
	cdns    []config.CDNConfig
	rrIndex uint32 // Round-Robin计数器
	mu      sync.RWMutex
}

// NewCDNLoadBalancer 创建负载均衡器
func NewCDNLoadBalancer(cdns []config.CDNConfig) *CDNLoadBalancer {
	return &CDNLoadBalancer{
		cdns: cdns,
	}
}

// SelectCDN 选择一个CDN（Round-Robin）
func (b *CDNLoadBalancer) SelectCDN() config.CDNConfig {
	b.mu.RLock()
	defer b.mu.RUnlock()

	if len(b.cdns) == 0 {
		return config.CDNConfig{}
	}

	if len(b.cdns) == 1 {
		return b.cdns[0]
	}

	idx := atomic.AddUint32(&b.rrIndex, 1) - 1
	return b.cdns[idx%uint32(len(b.cdns))]
}

// UpdateCDNs 更新CDN列表
func (b *CDNLoadBalancer) UpdateCDNs(cdns []config.CDNConfig) {
	b.mu.Lock()
	defer b.mu.Unlock()
	b.cdns = cdns
}

// GetCDNCount 获取CDN数量
func (b *CDNLoadBalancer) GetCDNCount() int {
	b.mu.RLock()
	defer b.mu.RUnlock()
	return len(b.cdns)
}
