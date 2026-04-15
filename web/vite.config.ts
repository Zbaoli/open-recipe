import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 清除代理环境变量，避免 Vite 反向代理请求被 Clash 等系统代理拦截
delete process.env.http_proxy
delete process.env.HTTP_PROXY
delete process.env.https_proxy
delete process.env.HTTPS_PROXY

export default defineConfig({
  plugins: [vue()],
  server: {
    proxy: {
      '/api': {
        target: 'http://localhost:8002',
        changeOrigin: true,
      },
    },
  },
})
