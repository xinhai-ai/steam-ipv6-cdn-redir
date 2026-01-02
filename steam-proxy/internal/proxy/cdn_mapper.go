package proxy

import (
	"sync"
	"sync/atomic"
)

// CDNHostMapper CDN域名到IPv6地址的映射器
type CDNHostMapper struct {
	mu          sync.RWMutex
	hostMap     map[string][]string // domain -> []ipv6
	pinnedIndex map[string]*uint32  // domain -> pinned index (no round-robin)
}

// NewCDNHostMapper 创建新的CDN Host映射器
func NewCDNHostMapper() *CDNHostMapper {
	return &CDNHostMapper{
		hostMap:     make(map[string][]string),
		pinnedIndex: make(map[string]*uint32),
	}
}

// Add 添加CDN域名到IPv6地址的映射
func (m *CDNHostMapper) Add(domain string, ipv6Addrs []string) {
	m.mu.Lock()
	defer m.mu.Unlock()

	if len(ipv6Addrs) == 0 {
		return
	}

	m.hostMap[domain] = ipv6Addrs
	var idx uint32 = 0
	m.pinnedIndex[domain] = &idx
}

// GetIPv6 获取指定域名对应的IPv6地址（固定选择，不做轮询）
func (m *CDNHostMapper) GetIPv6(domain string) (string, bool) {
	m.mu.RLock()
	defer m.mu.RUnlock()

	addrs, exists := m.hostMap[domain]
	if !exists || len(addrs) == 0 {
		return "", false
	}

	idxPtr := m.pinnedIndex[domain]
	if idxPtr == nil {
		return addrs[0], true
	}

	idx := atomic.LoadUint32(idxPtr)
	if idx >= uint32(len(addrs)) {
		idx = 0
	}
	return addrs[idx], true
}

// GetIPv6ForDial 获取用于拨号的 IPv6 地址：返回首选地址 + 所有候选（候选为拷贝，避免并发/外部修改）
func (m *CDNHostMapper) GetIPv6ForDial(domain string) (preferred string, candidates []string, ok bool) {
	m.mu.RLock()
	addrs, exists := m.hostMap[domain]
	idxPtr := m.pinnedIndex[domain]
	m.mu.RUnlock()

	if !exists || len(addrs) == 0 {
		return "", nil, false
	}

	candidates = append([]string(nil), addrs...)

	var idx uint32
	if idxPtr != nil {
		idx = atomic.LoadUint32(idxPtr)
	}
	if idx >= uint32(len(candidates)) {
		idx = 0
	}
	return candidates[idx], candidates, true
}

// PinIPv6 将某个 IPv6 地址设为首选（不会轮询；仅用于拨号失败后的切换/手动固定）
func (m *CDNHostMapper) PinIPv6(domain string, ipv6Addr string) bool {
	m.mu.RLock()
	addrs, exists := m.hostMap[domain]
	idxPtr := m.pinnedIndex[domain]
	m.mu.RUnlock()

	if !exists || len(addrs) == 0 || idxPtr == nil {
		return false
	}

	// 使用拷贝，避免 Update 并发替换 slice 时的潜在风险
	addrsCopy := append([]string(nil), addrs...)
	for i, addr := range addrsCopy {
		if addr == ipv6Addr {
			atomic.StoreUint32(idxPtr, uint32(i))
			return true
		}
	}
	return false
}

// Update 更新所有CDN映射（用于热更新）
func (m *CDNHostMapper) Update(mappings map[string][]string) {
	m.mu.Lock()
	defer m.mu.Unlock()

	// 清空旧映射
	m.hostMap = make(map[string][]string)
	m.pinnedIndex = make(map[string]*uint32)

	// 添加新映射
	for domain, ipv6Addrs := range mappings {
		if len(ipv6Addrs) > 0 {
			m.hostMap[domain] = ipv6Addrs
			var idx uint32 = 0
			m.pinnedIndex[domain] = &idx
		}
	}
}

// Clear 清空所有映射
func (m *CDNHostMapper) Clear() {
	m.mu.Lock()
	defer m.mu.Unlock()

	m.hostMap = make(map[string][]string)
	m.pinnedIndex = make(map[string]*uint32)
}

// GetAllMappings 获取所有映射（用于调试）
func (m *CDNHostMapper) GetAllMappings() map[string][]string {
	m.mu.RLock()
	defer m.mu.RUnlock()

	result := make(map[string][]string)
	for domain, addrs := range m.hostMap {
		result[domain] = append([]string{}, addrs...)
	}
	return result
}
