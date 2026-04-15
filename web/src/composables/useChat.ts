import { ref } from 'vue'
import type { ChatMessage } from '../types'

export function useChat() {
  const messages = ref<ChatMessage[]>([])
  const isLoading = ref(false)

  async function sendMessage(text: string) {
    if (!text.trim() || isLoading.value) return

    messages.value.push({ role: 'user', content: text })
    isLoading.value = true

    // 预先添加空的 assistant 消息用于流式填充
    const assistantMsg: ChatMessage = { role: 'assistant', content: '' }
    messages.value.push(assistantMsg)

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
        assistantMsg.content = '请求失败，请重试'
        return
      }

      const reader = response.body.getReader()
      const decoder = new TextDecoder()

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        const text = decoder.decode(value, { stream: true })
        const lines = text.split('\n')

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          const data = line.slice(6).trim()
          if (data === '[DONE]') break

          try {
            const parsed = JSON.parse(data)
            if (parsed.token) {
              assistantMsg.content += parsed.token
            }
          } catch {
            // 忽略解析错误
          }
        }
      }
    } catch (error) {
      assistantMsg.content = '网络错误，请检查后端服务是否运行'
    } finally {
      isLoading.value = false
    }
  }

  function clearMessages() {
    messages.value = []
  }

  return { messages, isLoading, sendMessage, clearMessages }
}
