// go:build !debug
// +build !debug

package main

import (
	"fmt"
	"os"
)

// runDebugServer 调试模式未编译
// 发布版本不包含调试功能，调用此函数会提示错误并退出
func runDebugServer(fileName string, port int) {
	fmt.Println("错误: 此版本不包含调试功能")
	fmt.Println("如需使用调试模式，请使用开发版本：")
	fmt.Println("  go build -tags=debug")
	os.Exit(1)
}

// debugModeEnabled 调试模式是否启用
const debugModeEnabled = false
