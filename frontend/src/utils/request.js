/**
 * @file request.js
 * @description Axios 请求封装模块
 * 实验要求：统一处理请求头（携带 JWT Token）、响应拦截（统一弹窗提示）、错误处理。
 * 对应接口文档"全局统一响应规范"章节。
 */

import axios from 'axios'
import { ElMessage } from 'element-plus'

/**
 * 开发环境默认 baseURL 为空，请求发往当前页同源（如 http://127.0.0.1:5173/api/...），
 * 由 vite.config.js 的 proxy 转发到后端，避免：
 * - 用 127.0.0.1 或局域网 IP 打开前端时，仍去连「浏览器本机」的 localhost:5000 而连不上；
 * - 直连后端时的跨域/端口不一致问题。
 * 生产环境若前后端分离部署，请在构建前设置 VITE_API_BASE_URL 为完整后端根地址。
 */
function resolveApiBaseURL() {
  const raw = import.meta.env.VITE_API_BASE_URL
  if (typeof raw === 'string' && raw.trim() !== '') {
    return raw.trim().replace(/\/+$/, '')
  }
  if (import.meta.env.DEV) {
    return ''
  }
  // 生产未配置时：与前端同源的 /api（需 Nginx 等把 /api 反代到 Flask）
  return ''
}

// 创建 axios 实例，统一配置基础 URL 和超时时间
const service = axios.create({
  baseURL: resolveApiBaseURL(),
  timeout: 15000, // 超时 15 秒，考虑到人脸识别算法耗时较长
})

// ===================== 请求拦截器 =====================
// 在每次请求发出前，自动从 localStorage 读取 token 并注入到请求头
service.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token')
    if (token) {
      // 按照标准 Bearer Token 格式携带认证信息
      config.headers['Authorization'] = `Bearer ${token}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// ===================== 响应拦截器 =====================
// 统一处理后端返回的业务状态码，对应接口文档中 code 字段的约定
service.interceptors.response.use(
  (response) => {
    const res = response.data

    // 文件流响应（如导出 Excel）直接透传，不做 JSON 解析
    if (response.config.responseType === 'blob') {
      return response
    }

    // code 200 表示业务成功，直接返回 data 字段
    if (res.code === 200) {
      return res
    }

    // code 401：未授权，清除本地 token 并提示重新登录
    if (res.code === 401) {
      ElMessage.error('登录已过期，请重新登录')
      localStorage.removeItem('token')
      localStorage.removeItem('userInfo')
      // 跳转到登录页（如果使用了 router，可在此处引入并跳转）
      window.location.href = '/login'
      return Promise.reject(new Error(res.msg))
    }

    // 其他业务错误（400 参数错误、500 服务器异常）：直接弹窗展示后端返回的 msg
    ElMessage.error(res.msg || '请求失败，请稍后重试')
    return Promise.reject(new Error(res.msg))
  },
  (error) => {
    // 网络层错误（断网、超时、服务器宕机等）
    const msg = error.response
      ? `服务器错误 ${error.response.status}`
      : '网络连接失败，请检查网络'
    ElMessage.error(msg)
    return Promise.reject(error)
  }
)

export default service
