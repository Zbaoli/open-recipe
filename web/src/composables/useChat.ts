import { ref } from 'vue'
import type { ChatMessage, ToolCall } from '../types'

export function useChat() {
  const messages = ref<ChatMessage[]>([])
  const isLoading = ref(false)

  async function sendMessage(text: string) {
    if (!text.trim() || isLoading.value) return

    messages.value.push({ role: 'user', content: text })
    isLoading.value = true

    // 预先添加空的 assistant 消息，然后通过响应式代理引用进行流式填充
    const msgIndex = messages.value.length
    messages.value.push({ role: 'assistant', content: '', toolCalls: [] })

    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: text,
          history: messages.value.slice(0, -1).map(m => ({
            role: m.role,
            content: m.content,
          })),
        }),
      })

      if (!response.ok || !response.body) {
        messages.value[msgIndex].content = '请求失败，请重试'
        return
      }

      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const parts = buffer.split('\n')
        // 最后一段可能是不完整的行，保留到下次处理
        buffer = parts.pop()!

        for (const line of parts) {
          if (!line.startsWith('data: ')) continue
          const data = line.slice(6).trim()
          if (data === '[DONE]') break

          try {
            const parsed = JSON.parse(data)
            const msg = messages.value[msgIndex]
            if (parsed.__tool_start__) {
              msg.toolCalls!.push({
                name: parsed.name,
                arguments: parsed.arguments,
                expanded: false,
              })
            } else if (parsed.__tool_result__) {
              const tc = [...msg.toolCalls!].reverse().find(t => t.name === parsed.name && !t.result)
              if (tc) {
                tc.result = parsed.content
              }
            } else if (parsed.token) {
              msg.content += parsed.token
            }
          } catch {
            // 忽略解析错误
          }
        }
      }
    } catch (error) {
      messages.value[msgIndex].content = '网络错误，请检查后端服务是否运行'
    } finally {
      isLoading.value = false
    }
  }

  function clearMessages() {
    messages.value = []
  }

  return { messages, isLoading, sendMessage, clearMessages }
}
