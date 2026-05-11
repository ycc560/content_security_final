/**
 * @file main.js
 * @description Vue 应用入口文件
 * 注册全局插件：Element Plus（含图标库）、Vue Router、ECharts
 */

import { createApp } from 'vue'
import App from './App.vue'
import router from './router/index'

// 引入 Element Plus 组件库及其样式
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
// 引入 Element Plus 图标库（全局注册，模板中可直接使用 <el-icon><Camera /></el-icon>）
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

// 引入全局样式重置
import './assets/main.css'

const app = createApp(App)

// 全局注册所有 Element Plus 图标
for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}

app.use(ElementPlus)
app.use(router)
app.mount('#app')
