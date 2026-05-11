import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      // 配置 @ 别名指向 src 目录，与代码中 import '@/...' 对应
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5173,
    // 开发环境代理：将 /api 请求转发到后端服务，解决跨域问题
    proxy: {
      '/api': {
        // 与 Flask 默认监听一致；用 127.0.0.1 减少 Windows 上 localhost→IPv6 解析异常
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
    },
  },
})
