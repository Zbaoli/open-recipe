export interface ToolCall {
  name: string
  arguments: Record<string, unknown>
  result?: string
  expanded?: boolean
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  toolCalls?: ToolCall[]
}

export interface Recipe {
  id: number
  title: string
  ingredients: string[]
  instructions: string | null
  cuisine: string | null
  score?: number
}
