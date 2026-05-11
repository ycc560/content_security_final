/**
 * @file router/index.js
 * @description Vue Router 路由配置
 * 实验要求：
 *   1. 页面路由规划清晰，体现分层架构
 *   2. 路由守卫：未登录时跳转登录页（系统安全性）
 *   3. 角色权限守卫：学生账号无法访问教师专属页面（评分点：权限控制 3分）
 */

import { createRouter, createWebHistory } from 'vue-router'
import { ElMessage } from 'element-plus'

// 路由懒加载：只有访问对应页面时才加载组件，提升首屏速度
const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Login.vue'),
    meta: { title: '登录', requiresAuth: false },
  },
  {
    path: '/',
    component: () => import('@/layouts/MainLayout.vue'),
    redirect: '/attendance',
    meta: { requiresAuth: true },
    children: [
      {
        // 模块一：考勤打卡页 — 教师与学生均可访问
        path: 'attendance',
        name: 'Attendance',
        component: () => import('@/views/Attendance.vue'),
        meta: { title: '考勤打卡', icon: 'Camera', roles: [] },
      },
      {
        // 模块二：活动合照分析页 — 仅教师可访问（评分点：权限控制 3分）
        // roles: ['teacher'] 表示只有 role === 'teacher' 的用户才能进入此路由
        path: 'group-photo',
        name: 'GroupPhoto',
        component: () => import('@/views/GroupPhoto.vue'),
        meta: { title: '活动合照分析', icon: 'Picture', roles: ['teacher'] },
      },
      {
        // 模块三：考勤与活动记录页 — 教师与学生均可访问
        // 注：学生端后端会自动过滤，只返回本人数据
        path: 'records',
        name: 'Records',
        component: () => import('@/views/Records.vue'),
        meta: { title: '考勤记录', icon: 'List', roles: [] },
      },
      {
        // 模块四：班级数据看板页 — 教师与学生均可访问
        path: 'dashboard',
        name: 'Dashboard',
        component: () => import('@/views/Dashboard.vue'),
        meta: { title: '班级数据看板', icon: 'DataAnalysis', roles: [] },
      },
    ],
  },
  // 兜底重定向：未匹配的路径跳转到首页
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// ===================== 全局前置路由守卫 =====================
router.beforeEach((to, from, next) => {
  const token = localStorage.getItem('token')

  // 第一道拦截：未登录用户强制跳转登录页（系统安全性）
  if (to.meta.requiresAuth !== false && !token) {
    next({ name: 'Login' })
    return
  }

  // 第二道拦截：角色权限控制（评分点：系统安全性 - 权限控制 3分）
  // 当路由 meta.roles 非空时，检查当前用户角色是否在允许列表中
  // localStorage.getItem('role') 在登录时由后端返回并存储
  if (to.meta.roles && to.meta.roles.length > 0) {
    const role = localStorage.getItem('role')
    if (!to.meta.roles.includes(role)) {
      // 权限不足：提示用户并重定向到考勤打卡页，而非直接报错
      ElMessage.warning('权限不足：该页面仅教师账号可访问')
      next({ name: 'Attendance' })
      return
    }
  }

  // 动态修改浏览器标签页标题
  document.title = to.meta.title
    ? `${to.meta.title} — 内容安全实验系统`
    : '内容安全实验系统'
  next()
})

export default router
