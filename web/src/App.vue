<script setup lang="ts">
import ChatPanel from './components/ChatPanel.vue'
import { useChat } from './composables/useChat'

const { messages, isLoading, sendMessage, clearMessages } = useChat()
</script>

<template>
  <ChatPanel
    :messages="messages"
    :isLoading="isLoading"
    @send="sendMessage"
    @clear="clearMessages"
  />
</template>
