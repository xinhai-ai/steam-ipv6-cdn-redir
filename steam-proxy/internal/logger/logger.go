package logger

import (
	"container/ring"
	"encoding/json"
	"sync"
	"time"
)

// LogLevel 日志级别
type LogLevel string

const (
	LevelInfo    LogLevel = "INFO"
	LevelSuccess LogLevel = "SUCCESS"
	LevelWarning LogLevel = "WARNING"
	LevelError   LogLevel = "ERROR"
)

// LogEntry 日志条目
type LogEntry struct {
	Timestamp time.Time `json:"timestamp"`
	Level     string    `json:"level"`
	Message   string    `json:"message"`
	CDNDomain string    `json:"cdn_domain,omitempty"` // CDN域名（可选）
}

// Logger 日志记录器
type Logger struct {
	buffer      *ring.Ring            // 环形缓冲区，存储最近的日志
	bufferSize  int                   // 缓冲区大小
	subscribers map[chan LogEntry]bool // 订阅者
	mu          sync.RWMutex          // 读写锁
}

// NewLogger 创建新的日志记录器
func NewLogger(bufferSize int) *Logger {
	return &Logger{
		buffer:      ring.New(bufferSize),
		bufferSize:  bufferSize,
		subscribers: make(map[chan LogEntry]bool),
	}
}

// Log 记录日志
func (l *Logger) Log(level LogLevel, message string) {
	entry := LogEntry{
		Timestamp: time.Now(),
		Level:     string(level),
		Message:   message,
	}

	l.mu.Lock()

	// 添加到缓冲区
	l.buffer.Value = entry
	l.buffer = l.buffer.Next()

	// 复制订阅者列表以避免死锁
	subs := make([]chan LogEntry, 0, len(l.subscribers))
	for ch := range l.subscribers {
		subs = append(subs, ch)
	}

	l.mu.Unlock()

	// 非阻塞发送到所有订阅者
	for _, ch := range subs {
		select {
		case ch <- entry:
			// 成功发送
		default:
			// channel 满了，跳过此订阅者
		}
	}
}

// LogWithCDN 记录日志（带CDN域名）
func (l *Logger) LogWithCDN(level LogLevel, message string, cdnDomain string) {
	entry := LogEntry{
		Timestamp: time.Now(),
		Level:     string(level),
		Message:   message,
		CDNDomain: cdnDomain,
	}

	l.mu.Lock()

	// 添加到缓冲区
	l.buffer.Value = entry
	l.buffer = l.buffer.Next()

	// 复制订阅者列表以避免死锁
	subs := make([]chan LogEntry, 0, len(l.subscribers))
	for ch := range l.subscribers {
		subs = append(subs, ch)
	}

	l.mu.Unlock()

	// 非阻塞发送到所有订阅者
	for _, ch := range subs {
		select {
		case ch <- entry:
			// 成功发送
		default:
			// channel 满了，跳过此订阅者
		}
	}
}

// Info 记录 INFO 级别日志
func (l *Logger) Info(message string) {
	l.Log(LevelInfo, message)
}

// Success 记录 SUCCESS 级别日志
func (l *Logger) Success(message string) {
	l.Log(LevelSuccess, message)
}

// Warning 记录 WARNING 级别日志
func (l *Logger) Warning(message string) {
	l.Log(LevelWarning, message)
}

// Error 记录 ERROR 级别日志
func (l *Logger) Error(message string) {
	l.Log(LevelError, message)
}

// Subscribe 订阅日志流
func (l *Logger) Subscribe() chan LogEntry {
	ch := make(chan LogEntry, 100) // 带缓冲，避免阻塞

	l.mu.Lock()
	l.subscribers[ch] = true
	l.mu.Unlock()

	return ch
}

// Unsubscribe 取消订阅日志流
func (l *Logger) Unsubscribe(ch chan LogEntry) {
	l.mu.Lock()
	delete(l.subscribers, ch)
	l.mu.Unlock()
	close(ch)
}

// GetRecentLogs 获取最近的 N 条日志
func (l *Logger) GetRecentLogs(n int) []LogEntry {
	l.mu.RLock()
	defer l.mu.RUnlock()

	if n > l.bufferSize {
		n = l.bufferSize
	}

	logs := make([]LogEntry, 0, n)

	// 从当前位置向前遍历
	r := l.buffer
	for i := 0; i < l.bufferSize; i++ {
		r = r.Prev()
		if r.Value != nil {
			if entry, ok := r.Value.(LogEntry); ok {
				logs = append([]LogEntry{entry}, logs...) // 前插，保持时间顺序
				if len(logs) >= n {
					break
				}
			}
		}
	}

	return logs
}

// ToJSON 将日志条目转换为 JSON
func (e *LogEntry) ToJSON() ([]byte, error) {
	return json.Marshal(e)
}
