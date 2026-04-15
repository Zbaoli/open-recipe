export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
}

export interface Recipe {
  id: number
  title: string
  ingredients: string[]
  instructions: string | null
  cuisine: string | null
  score?: number
}
