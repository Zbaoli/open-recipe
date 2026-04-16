<script setup lang="ts">
import { ref, nextTick, watch } from 'vue'
import type { ChatMessage, ToolCall } from '../types'

const props = defineProps<{
  messages: ChatMessage[]
  isLoading: boolean
}>()

const emit = defineEmits<{
  send: [message: string]
  clear: []
}>()

const input = ref('')
const chatContainer = ref<HTMLElement | null>(null)

function handleSend() {
  if (!input.value.trim()) return
  emit('send', input.value)
  input.value = ''
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    handleSend()
  }
}

function toggleTool(tc: ToolCall) {
  tc.expanded = !tc.expanded
}

function formatArgs(args: Record<string, unknown>): string {
  return Object.entries(args)
    .map(([k, v]) => `${k}: ${JSON.stringify(v)}`)
    .join(', ')
}

// 自动滚动到底部
watch(
  () => {
    if (props.messages.length === 0) return ''
    const last = props.messages[props.messages.length - 1]
    const tcLen = last.toolCalls?.length ?? 0
    return `${last.content}_${tcLen}`
  },
  () => {
    nextTick(() => {
      if (chatContainer.value) {
        chatContainer.value.scrollTop = chatContainer.value.scrollHeight
      }
    })
  },
)
</script>

<template>
  <div class="chat-panel">
    <div class="chat-header">
      <h2>🍳 Open Recipe</h2>
      <button class="clear-btn" @click="emit('clear')" :disabled="messages.length === 0">
        清空对话
      </button>
    </div>

    <div class="chat-messages" ref="chatContainer">
      <div v-if="messages.length === 0" class="empty-state">
        <p>你好！我是你的智能美食助手。</p>
        <p>试试问我：</p>
        <ul>
          <li>「I have chicken, lemon and garlic, what can I make?」</li>
          <li>「鸡蛋和西红柿能做什么菜？」</li>
          <li>「quick breakfast ideas」</li>
        </ul>
      </div>

      <div
        v-for="(msg, i) in messages"
        :key="i"
        class="message"
        :class="msg.role"
      >
        <div class="message-content">
          <span class="role-tag">{{ msg.role === 'user' ? '你' : 'AI' }}</span>

          <!-- 工具调用卡片 -->
          <div v-if="msg.toolCalls?.length" class="tool-calls">
            <div v-for="(tc, j) in msg.toolCalls" :key="j" class="tool-card">
              <div class="tool-header" @click="toggleTool(tc)">
                <span class="tool-icon">{{ tc.result ? '🔧' : '⏳' }}</span>
                <span class="tool-name">{{ tc.name }}</span>
                <span class="tool-args">{{ formatArgs(tc.arguments) }}</span>
                <span class="tool-toggle" v-if="tc.result">{{ tc.expanded ? '▾' : '▸' }}</span>
              </div>
              <div v-if="tc.expanded && tc.result" class="tool-result">
                <pre>{{ tc.result }}</pre>
              </div>
            </div>
          </div>

          <div class="text" v-if="msg.content" v-text="msg.content" />
        </div>
      </div>

      <div v-if="isLoading && messages[messages.length - 1]?.content === '' && !messages[messages.length - 1]?.toolCalls?.length" class="loading">
        正在思考...
      </div>
    </div>

    <div class="chat-input">
      <textarea
        v-model="input"
        @keydown="handleKeydown"
        placeholder="输入食材、菜名或问题..."
        rows="2"
        :disabled="isLoading"
      />
      <button @click="handleSend" :disabled="!input.trim() || isLoading">
        发送
      </button>
    </div>
  </div>
</template>

<style scoped>
.chat-panel {
  display: flex;
  flex-direction: column;
  height: 100vh;
  max-width: 800px;
  margin: 0 auto;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.chat-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  border-bottom: 1px solid #e5e7eb;
}

.chat-header h2 {
  margin: 0;
  font-size: 1.25rem;
}

.clear-btn {
  padding: 6px 12px;
  border: 1px solid #d1d5db;
  border-radius: 6px;
  background: white;
  cursor: pointer;
  font-size: 0.875rem;
}

.clear-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
}

.empty-state {
  color: #6b7280;
  text-align: center;
  padding: 40px 20px;
}

.empty-state ul {
  list-style: none;
  padding: 0;
}

.empty-state li {
  padding: 8px 0;
  color: #374151;
}

.message {
  margin-bottom: 16px;
}

.message.user .message-content {
  background: #eff6ff;
  border-radius: 12px 12px 4px 12px;
  margin-left: 40px;
}

.message.assistant .message-content {
  background: #f9fafb;
  border-radius: 12px 12px 12px 4px;
  margin-right: 40px;
}

.message-content {
  padding: 12px 16px;
}

.role-tag {
  display: inline-block;
  font-size: 0.75rem;
  font-weight: 600;
  color: #6b7280;
  margin-bottom: 4px;
}

.text {
  white-space: pre-wrap;
  line-height: 1.6;
}

/* 工具调用卡片样式 */
.tool-calls {
  margin: 8px 0;
}

.tool-card {
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  margin-bottom: 6px;
  overflow: hidden;
  background: white;
}

.tool-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  cursor: pointer;
  font-size: 0.85rem;
  user-select: none;
}

.tool-header:hover {
  background: #f3f4f6;
}

.tool-icon {
  flex-shrink: 0;
}

.tool-name {
  font-weight: 600;
  color: #4b5563;
  flex-shrink: 0;
}

.tool-args {
  color: #9ca3af;
  font-size: 0.8rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
  min-width: 0;
}

.tool-toggle {
  flex-shrink: 0;
  color: #9ca3af;
  font-size: 0.75rem;
}

.tool-result {
  border-top: 1px solid #e5e7eb;
  padding: 8px 12px;
  background: #f9fafb;
  max-height: 300px;
  overflow-y: auto;
}

.tool-result pre {
  margin: 0;
  font-size: 0.8rem;
  white-space: pre-wrap;
  word-break: break-all;
  color: #374151;
  font-family: 'SF Mono', Monaco, 'Cascadia Code', monospace;
}

.loading {
  color: #9ca3af;
  padding: 8px 0;
}

.chat-input {
  display: flex;
  gap: 8px;
  padding: 16px 20px;
  border-top: 1px solid #e5e7eb;
}

.chat-input textarea {
  flex: 1;
  padding: 10px 14px;
  border: 1px solid #d1d5db;
  border-radius: 8px;
  resize: none;
  font-size: 0.95rem;
  font-family: inherit;
}

.chat-input textarea:focus {
  outline: none;
  border-color: #3b82f6;
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.1);
}

.chat-input button {
  padding: 10px 20px;
  background: #3b82f6;
  color: white;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  font-size: 0.95rem;
  font-weight: 500;
}

.chat-input button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.chat-input button:hover:not(:disabled) {
  background: #2563eb;
}
</style>
