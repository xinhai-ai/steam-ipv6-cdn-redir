package config

import (
	"encoding/base64"
	"encoding/json"
)

// CDNConfig 单个CDN配置
type CDNConfig struct {
	Domain        string   `json:"domain"`
	IPv6Addresses []string `json:"ipv6_addresses"`
}

// ProxyConfig 代理服务器配置
type ProxyConfig struct {
	CDNs               []CDNConfig `json:"cdns"` // 多CDN列表
	HTTPPort           int         `json:"http_port"`
	HTTPSPort          int         `json:"https_port"`
	SSLCertData        string      `json:"ssl_cert_data"`        // Base64 encoded
	SSLKeyData         string      `json:"ssl_key_data"`         // Base64 encoded
	SSLPassword        string      `json:"ssl_password"`
	MaxConnections     int         `json:"max_connections"`      // 1000
	MaxHostConnections int         `json:"max_host_connections"` // 200
	TotalTimeout       int         `json:"total_timeout"`        // 600s
	ConnectTimeout     int         `json:"connect_timeout"`      // 10s
	LogLevel           string      `json:"log_level"`
	UseTLS             bool        `json:"use_tls"` // 是否对上游CDN使用HTTPS
}

// DefaultConfig 返回默认配置
func DefaultConfig() *ProxyConfig {
	return &ProxyConfig{
		CDNs:               []CDNConfig{},
		HTTPPort:           80,
		HTTPSPort:          443,
		SSLCertData:        "",
		SSLKeyData:         "",
		SSLPassword:        "",
		MaxConnections:     1000,
		MaxHostConnections: 200,
		TotalTimeout:       600,
		ConnectTimeout:     10,
		LogLevel:           "INFO",
		UseTLS:             true, // 默认使用HTTPS（更好的性能和安全性）
	}
}

// FromJSON 从 JSON 字符串解析配置
func FromJSON(data []byte) (*ProxyConfig, error) {
	config := DefaultConfig()
	if err := json.Unmarshal(data, config); err != nil {
		return nil, err
	}
	return config, nil
}

// ToJSON 将配置转换为 JSON
func (c *ProxyConfig) ToJSON() ([]byte, error) {
	return json.Marshal(c)
}

// GetSSLCertPEM 获取 SSL 证书的 PEM 格式数据
func (c *ProxyConfig) GetSSLCertPEM() ([]byte, error) {
	if c.SSLCertData == "" {
		return nil, nil
	}
	return base64.StdEncoding.DecodeString(c.SSLCertData)
}

// GetSSLKeyPEM 获取 SSL 密钥的 PEM 格式数据
func (c *ProxyConfig) GetSSLKeyPEM() ([]byte, error) {
	if c.SSLKeyData == "" {
		return nil, nil
	}
	return base64.StdEncoding.DecodeString(c.SSLKeyData)
}

// Validate 验证配置
func (c *ProxyConfig) Validate() error {
	if len(c.CDNs) == 0 {
		return ErrNoCDNsConfigured
	}

	for _, cdn := range c.CDNs {
		if cdn.Domain == "" {
			return ErrInvalidCDNDomain
		}
		if len(cdn.IPv6Addresses) == 0 {
			return ErrNoIPv6Addresses
		}
	}

	if c.HTTPPort <= 0 || c.HTTPPort > 65535 {
		return ErrInvalidPort
	}
	if c.HTTPSPort <= 0 || c.HTTPSPort > 65535 {
		return ErrInvalidPort
	}
	return nil
}
