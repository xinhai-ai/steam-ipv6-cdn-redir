// go:build !debug
// +build !debug

package api

import (
	"net/http"
)

// registerPprofHandlers 注册 pprof 调试端点（发布版本不包含）
func registerPprofHandlers(mux *http.ServeMux) {
	// 发布版本不注册 pprof 端点
	// 调用此函数无任何操作
}

// pprofEnabled pprof 是否启用
const pprofEnabled = false
