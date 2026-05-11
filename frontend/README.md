# 人脸考勤与情绪分析平台 — 前端项目文档

> 📖 本文档面帮助快速启动项目、理解架构、完成联调。

---

## 1. 🚀 项目简介

本项目是《内容安全实验》课程大作业的前端部分，实现了一套基于人脸识别的**智能考勤与情绪分析平台**。

**核心解决的问题：**
- 传统签到效率低、易作弊 → 用摄像头实时人脸采集完成无感打卡
- 活动合照中的参与人员难以统计 → 上传合照自动识别并生成名单
- 班级情绪状态不可见 → ECharts 图表实时呈现情绪分布与活动频次

**前端核心特色：**

| 特色 | 说明 |
|------|------|
| 🎨 沉浸式粉蓝毛玻璃 UI | 全站 Glassmorphism 风格，`backdrop-filter` + 渐变背景 |
| 🔐 前端路由级角色鉴权 | `router.beforeEach` 守卫 + 侧边栏 `v-if` 双重权限隔离 |
| 📷 WebRTC 实时采集 | 调用 `getUserMedia` 获取摄像头流，Canvas 截帧上传 |
| 📊 ECharts 可视化 | 情绪分布环形饼图 + 活动频次渐变柱状图，支持响应式 resize |
| 🧩 模块化页面拆分 | 四大独立视图，职责单一，便于维护和扩展 |

---

## 2. 🛠️ 技术栈与环境准备

### 主要依赖

| 库 | 版本 | 用途 |
|----|------|------|
| Vue 3 | 3.4.x | 核心框架，全程使用 `<script setup>` Composition API |
| Vite | 5.3.x | 构建工具，开发服务器 + 代理转发 |
| Vue Router | 4.3.x | 客户端路由，含全局前置守卫 |
| Element Plus | 2.7.x | UI 组件库（表单、表格、上传、弹窗等） |
| ECharts | 5.5.x | 数据可视化图表 |
| Axios | 1.7.x | HTTP 请求，统一封装在 `src/utils/request.js` |

### 本地运行步骤

```bash
# 1. 进入前端目录
cd frontend

# 2. 安装依赖（首次运行必须执行）
npm install

# 3. 启动开发服务器（默认端口 5173）
npm run dev

# 4. 构建生产包（部署时使用）
npm run build
```

> ⚠️ **Node.js 版本要求**：`>= 18.0.0`。运行 `node -v` 确认版本。

启动成功后，浏览器访问 `http://localhost:5173` 即可看到登录页。

---

## 3. 📂 目录结构说明

```
frontend/
├── index.html                  # HTML 入口，挂载 #app
├── vite.config.js              # Vite 配置（别名、代理）⬅️ 联调时修改这里
├── package.json
└── src/
    ├── main.js                 # Vue 应用入口，注册 Element Plus 和全局图标
    ├── App.vue                 # 根组件，仅含 <router-view />
    │
    ├── assets/
    │   ├── main.css            # 全局 CSS 重置样式
    │   └── bg.jpg              # 登录页背景图（替换此文件可换背景）
    │
    ├── router/
    │   └── index.js            # 路由表 + 全局守卫（权限控制核心）⬅️ 重要
    │
    ├── api/
    │   └── index.js            # 所有接口函数（统一出口）⬅️ 联调时对照这里
    │
    ├── utils/
    │   └── request.js          # Axios 实例（Token 注入、401 拦截、错误提示）
    │
    ├── layouts/
    │   └── MainLayout.vue      # 主骨架：侧边栏 + 顶部栏 + 内容区
    │
    └── views/
        ├── Login.vue           # 登录页（当前为模拟登录，见第4节）
        ├── Attendance.vue      # 模块一：考勤打卡（摄像头采集）
        ├── GroupPhoto.vue      # 模块二：活动合照分析（仅教师）
        ├── Records.vue         # 模块三：考勤记录查询与导出
        └── Dashboard.vue       # 模块四：班级数据看板（ECharts）
```

---

## 4. 🔐 核心逻辑解释（写给队友看）

### 4.1 路由与权限鉴权

本项目实现了一套轻量级的前端 RBAC（基于角色的访问控制），分为**两道防线**：

#### 第一道：路由守卫（`src/router/index.js`）

```js
router.beforeEach((to, from, next) => {
  const token = localStorage.getItem('token')

  // 拦截一：未登录 → 强制跳转登录页
  if (to.meta.requiresAuth !== false && !token) {
    next({ name: 'Login' })
    return
  }

  // 拦截二：角色权限检查
  // 路由 meta 中配置了 roles: ['teacher']，表示仅教师可访问
  if (to.meta.roles && to.meta.roles.length > 0) {
    const role = localStorage.getItem('role') // 'teacher' 或 'student'
    if (!to.meta.roles.includes(role)) {
      ElMessage.warning('权限不足：该页面仅教师账号可访问')
      next({ name: 'Attendance' }) // 重定向到考勤打卡页
      return
    }
  }

  next()
})
```

路由表中，`GroupPhoto` 路由的配置如下：

```js
{
  path: 'group-photo',
  name: 'GroupPhoto',
  component: () => import('@/views/GroupPhoto.vue'),
  meta: {
    title: '活动合照分析',
    roles: ['teacher'],  // ⬅️ 只有 teacher 能进入此路由
  },
}
```

#### 第二道：侧边栏 `v-if`（`src/layouts/MainLayout.vue`）

即使学生知道路由地址，路由守卫已经拦截了直接访问。侧边栏再用 `v-if` 从视觉上彻底隐藏该入口：

```html
<!-- 仅当 role === 'teacher' 时，此菜单项才会渲染到 DOM 中 -->
<el-menu-item
  v-if="userInfo.role === 'teacher'"
  index="/group-photo"
>
  <el-icon><Picture /></el-icon>
  <span>活动合照分析</span>
</el-menu-item>
```

`userInfo` 在组件初始化时从 `localStorage` 读取：

```js
const userInfo = reactive(
  JSON.parse(localStorage.getItem('userInfo') || '{"name":"未知用户","role":"student"}')
)
```

**两道防线的分工：**
- 路由守卫 → 防止直接输入 URL 绕过权限
- 侧边栏 `v-if` → 防止学生看到不该看到的功能入口

---

### 4.2 模拟登录说明（⚠️ 后端队友必读）

**当前状态**：`Login.vue` 中的 `handleLogin` 函数使用了一个硬编码的 `fakeRes` 对象来模拟登录，**没有真正调用后端接口**。这是为了在后端未就绪时让前端可以独立开发和演示。

**当前模拟登录代码位置**：`src/views/Login.vue` 第 83 行

```js
async function handleLogin() {
  await loginFormRef.value.validate()
  isLoading.value = true
  try {
    // ⚠️ 这里是模拟数据，后端接口就绪后需要替换！
    const fakeRes = {
      data: {
        token: 'fake-token-123456',
        role: 'teacher',           // 改成 'student' 可切换角色测试
        user_info: {
          name: '张老师',
          id: loginForm.username,
          role: 'teacher'
        }
      }
    }
    // 将 token、userInfo、role 存入 localStorage
    localStorage.setItem('token', fakeRes.data.token)
    localStorage.setItem('userInfo', JSON.stringify(fakeRes.data.user_info))
    localStorage.setItem('role', fakeRes.data.role)
    // ...
  }
}
```

**后端接口就绪后，按以下步骤恢复真实请求：**

**第一步**：确认 `src/api/index.js` 中已有 `login` 函数：

```js
// src/api/index.js
export function login(username, password) {
  return request.post('/api/auth/login', { username, password })
}
```

**第二步**：将 `Login.vue` 中的 `fakeRes` 替换为真实 Axios 调用：

```js
// 删除 fakeRes 对象，改为：
import { login } from '@/api/index'

const res = await login(loginForm.username, loginForm.password)

// 后端返回的数据结构需要与下面对齐：
// res.data.token      → JWT Token 字符串
// res.data.role       → 'teacher' 或 'student'
// res.data.user_info  → { name, id, role }
localStorage.setItem('token', res.data.token)
localStorage.setItem('userInfo', JSON.stringify(res.data.user_info))
localStorage.setItem('role', res.data.role)
```

> 💡 **测试角色切换**：在后端接口就绪前，可以临时把 `fakeRes.data.role` 改为 `'student'`，刷新页面后侧边栏会自动隐藏"活动合照分析"菜单项，验证权限控制效果。

---

## 5. 🎨 UI 与主题规范

### 整体风格

全站采用 **Glassmorphism（毛玻璃）** 风格，核心 CSS 属性：

```css
/* 毛玻璃效果的三要素 */
background: rgba(255, 255, 255, 0.45);  /* 半透明白色背景 */
backdrop-filter: blur(20px);             /* 背景模糊 */
border: 1px solid rgba(255, 255, 255, 0.5); /* 半透明白色边框 */
```

主题色为 **玫瑰粉 `#db7093`**，配合 **天蓝 `#87CEFA`** 作为辅助色，整体背景使用粉蓝渐变：

```css
background: linear-gradient(135deg, #fff0f5 0%, #f0f8ff 100%);
```

### 如何修改主题

| 想改什么 | 去哪里改 |
|----------|----------|
| 全局主题色（粉色 `#db7093`） | `src/layouts/MainLayout.vue` `<style scoped>` 中全局替换 |
| 登录页背景图 | 替换 `src/assets/bg.jpg` 文件（保持文件名不变） |
| 全局卡片透明度 | `MainLayout.vue` 底部 `:deep(.el-card)` 中修改 `background` 的 `rgba` 第四个参数 |
| 侧边栏宽度 | `MainLayout.vue` 中 `<el-aside width="220px">` |
| 全局字体/间距重置 | `src/assets/main.css` |

### Element Plus 组件覆盖方式

由于 Element Plus 组件使用了 Shadow DOM 隔离，在 `<style scoped>` 中需要用 `:deep()` 穿透：

```css
/* 示例：覆盖 el-card 的圆角和背景 */
:deep(.el-card) {
  border-radius: 15px;
  background: rgba(255, 255, 255, 0.7) !important;
}

/* 示例：覆盖 el-input 输入框背景 */
:deep(.el-input__wrapper) {
  background: rgba(255, 255, 255, 0.7) !important;
}
```

---

## 6. 🔌 前后端联调指南（极其重要）

### 6.1 跨域问题的解决方案

浏览器的同源策略会阻止前端（`localhost:5173`）直接请求后端（`localhost:8000`），产生 CORS 跨域错误。

**Vite 的解决方案**：在开发服务器层面配置代理，让 Vite 作为中间人转发请求。前端代码中所有以 `/api` 开头的请求，都会被 Vite 悄悄转发给后端，浏览器感知不到跨域。

```
浏览器 → localhost:5173/api/xxx
              ↓ Vite 代理转发
         localhost:8000/api/xxx  ← 后端服务
```

### 6.2 修改代理目标地址

**配置文件位置**：`vite.config.js`（项目根目录）

```js
// vite.config.js
export default defineConfig({
  server: {
    port: 5173,
    proxy: {
      '/api': {
        // ⬇️ 把这里改成你后端服务的实际地址
        target: 'http://localhost:8000',
        changeOrigin: true,
        // 如果后端路由本身不带 /api 前缀，取消下面这行的注释：
        // rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
```

**常见场景对照表：**

| 场景 | `target` 应填写的值 |
|------|---------------------|
| 后端跑在本机 8000 端口 | `http://localhost:8000` |
| 后端跑在局域网另一台机器 | `http://192.168.x.x:8000` |
| 后端跑在 8080 端口 | `http://localhost:8080` |
| 后端已部署到服务器 | `http://your-server-ip:8000` |

> ⚠️ 修改 `vite.config.js` 后需要**重启开发服务器**（`Ctrl+C` 后重新 `npm run dev`）才能生效。

### 6.3 前端接口函数总览

所有接口调用统一在 `src/api/index.js` 中定义，后端队友可以对照此文件确认接口路径和参数格式：

```js
// src/api/index.js 接口清单

login(username, password)
// POST /api/auth/login
// Body: { username, password }
// 返回: { token, role, user_info: { name, id, role } }

checkAttendance(imageFile)
// POST /api/attendance/check
// FormData: { image_file: File }
// 返回: { student_id, student_name, emotion, liveness_pass, status }

getAttendanceRecords({ date, student_id })
// GET /api/attendance/records?date=xxx&student_id=xxx
// 返回: [{ record_id, student_id, student_name, attendance_time, emotion, status }]

exportAttendance({ date, student_id })
// GET /api/attendance/export（返回 Blob，前端自动触发下载）

analyzeGroupPhoto(photoFile, activityName)
// POST /api/group_photo/analyze
// FormData: { photo: File, activity_name: string }
// 返回: { total_faces_detected, matched_count, unmatched_count, participant_list }

getDashboardStats(type)
// GET /api/stats/dashboard?type=emotion 或 type=activity
// 返回: { labels: [...], series: [...] }
```

### 6.4 Token 鉴权机制

登录成功后，`token` 存入 `localStorage`。之后每次请求，`src/utils/request.js` 中的请求拦截器会自动将 Token 注入请求头：

```js
// src/utils/request.js（无需修改，了解即可）
request.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})
```

后端只需在需要鉴权的接口中验证 `Authorization: Bearer <token>` 请求头即可。当后端返回 `401` 状态码时，前端会自动清除 Token 并跳转到登录页。

---

## 7. 📋 快速问题排查

| 现象 | 可能原因 | 解决方法 |
|------|----------|----------|
| 登录后侧边栏没有"活动合照分析" | 当前角色是 `student` | 在 `Login.vue` 第 86 行把 `role` 改为 `'teacher'` |
| 接口请求报 404 | 后端路由路径与前端不一致 | 对照 `src/api/index.js` 检查后端路由 |
| 接口请求报 CORS 错误 | Vite 代理未生效 | 检查 `vite.config.js` 的 `target` 并重启服务 |
| 摄像头无法打开 | 浏览器权限被拒绝 | 在浏览器地址栏左侧点击锁图标，允许摄像头权限 |
| ECharts 图表空白 | 后端 stats 接口未返回数据 | 检查 `/api/stats/dashboard` 接口是否有数据 |
| 页面刷新后跳回登录页 | Token 过期或后端返回 401 | 检查后端 Token 验证逻辑 |

---

*© 2026 内容安全实验第21小组*
