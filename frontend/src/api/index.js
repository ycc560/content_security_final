/**
 * @file api/index.js
 * @description 所有后端接口请求函数的统一出口
 * 实验要求：按模块封装接口，与接口文档一一对应，方便维护和联调。
 * 接口文档共 7 个接口，本文件全部覆盖。
 */

import request from '@/utils/request'

// ===================== 一、用户权限与认证模块 =====================

/**
 * 用户登录
 * 接口文档：POST /api/auth/login
 * @param {string} username - 用户名/学号
 * @param {string} password - 密码
 * @returns 包含 token、role、user_info 的响应对象
 */
export function login(username, password) {
  return request({
    url: '/api/auth/login',
    method: 'post',
    data: { username, password },
  })
}

// ===================== 二、基础考勤与情绪识别模块 =====================

/**
 * 实时人脸考勤打卡
 * 接口文档：POST /api/attendance/check
 * 功能：前端传递摄像头实时帧，后端进行活体检测、人脸比对、情绪分析
 * @param {File|Blob} imageFile - 从 canvas 截取的图像 Blob 对象
 * @returns 包含 is_live、student_id、student_name、emotion、attendance_time、status 的响应
 */
export function checkAttendance(imageFile) {
  const formData = new FormData()
  // 接口文档要求字段名为 image_file
  formData.append('image_file', imageFile, 'capture.jpg')
  return request({
    url: '/api/attendance/check',
    method: 'post',
    data: formData,
    // 不手动设置 Content-Type，让浏览器自动生成带 boundary 的 multipart/form-data
  })
}

/**
 * 考勤记录查询（带权限过滤）
 * 接口文档：GET /api/attendance/records
 * 注意：学生账号调用时，后端会强制覆盖 student_id 为当前账号学号
 * @param {object} params - 查询参数
 * @param {string} [params.date] - 筛选日期，格式 YYYY-MM-DD
 * @param {string} [params.student_id] - 筛选学号
 * @returns 考勤记录数组
 */
export function getAttendanceRecords(params) {
  return request({
    url: '/api/attendance/records',
    method: 'get',
    params,
  })
}

/**
 * 导出考勤数据报表（Excel）
 * 接口文档：GET /api/attendance/export
 * 注意：该接口不返回 JSON，直接返回二进制文件流，需特殊处理
 * @param {object} params - 可选的筛选参数（与查询接口一致）
 */
export function exportAttendance(params) {
  return request({
    url: '/api/attendance/export',
    method: 'get',
    params,
    responseType: 'blob', // 告知 axios 以二进制流方式接收响应
  })
}

// ===================== 三、合照识别与分析模块 =====================

/**
 * 合照上传与批量识别
 * 接口文档：POST /api/group_photo/analyze
 * 功能：上传大合照，后端批量匹配人脸库，生成参与名单并更新活动频次
 * @param {File} photoFile - 合照图片文件
 * @param {string} activityName - 活动名称标识
 * @returns 包含 total_faces_detected、matched_count、participant_list 的响应
 */
export function analyzeGroupPhoto(photoFile, activityName) {
  const formData = new FormData()
  formData.append('photo_file', photoFile)
  formData.append('activity_name', activityName)
  return request({
    url: '/api/group_photo/analyze',
    method: 'post',
    data: formData,
  })
}

// ===================== 四、数据统计与人脸库管理模块 =====================

/**
 * 获取数据看板统计信息
 * 接口文档：GET /api/stats/dashboard
 * @param {'activity'|'emotion'} type - 统计类型：activity 活动频次 / emotion 情绪分布
 * @returns 包含 labels 和 series 数组的图表数据
 */
export function getDashboardStats(type) {
  return request({
    url: '/api/stats/dashboard',
    method: 'get',
    params: { type },
  })
}

/**
 * 班级人脸库信息管理（单个/批量添加）
 * 接口文档：POST /api/face_library/add
 * @param {object} payload - 入库参数
 * @param {string} [payload.student_id] - 学号（单个添加时必填）
 * @param {string} [payload.student_name] - 姓名（单个添加时必填）
 * @param {File} [payload.face_image] - 单张人脸图片
 * @param {File} [payload.batch_zip] - 批量压缩包
 * @returns 包含 success_count、fail_count 的响应
 */
export function addToFaceLibrary(payload) {
  const formData = new FormData()
  if (payload.student_id) formData.append('student_id', payload.student_id)
  if (payload.student_name) formData.append('student_name', payload.student_name)
  if (payload.face_image) formData.append('face_image', payload.face_image)
  if (payload.batch_zip) formData.append('batch_zip', payload.batch_zip)
  return request({
    url: '/api/face_library/add',
    method: 'post',
    data: formData,
  })
}
