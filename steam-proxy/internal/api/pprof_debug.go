// go:build debug
// +build debug

package api

import (
	"net/http"
	"net/http/pprof"
)

// registerPprofHandlers 注册 pprof 调试端点（仅开发版本）
func registerPprofHandlers(mux *http.ServeMux) {
	// pprof 性能分析端点（仅监听本机回环地址）
	mux.HandleFunc("/debug/pprof/", pprof.Index)
	mux.HandleFunc("/debug/pprof/cmdline", pprof.Cmdline)
	mux.HandleFunc("/debug/pprof/profile", pprof.Profile)
	mux.HandleFunc("/debug/pprof/symbol", pprof.Symbol)
	mux.HandleFunc("/debug/pprof/trace", pprof.Trace)
}

// pprofEnabled pprof 是否启用
const pprofEnabled = true
