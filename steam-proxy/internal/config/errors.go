package config

import "errors"

var (
	ErrInvalidCDNDomain = errors.New("invalid CDN domain")
	ErrNoIPv6Addresses  = errors.New("no IPv6 addresses provided")
	ErrInvalidPort      = errors.New("invalid port number")
	ErrNoCDNsConfigured = errors.New("no CDNs configured")
)
