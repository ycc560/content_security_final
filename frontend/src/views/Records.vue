<template>
  <!--
    考勤记录查询页面 (Records.vue)
    实验要求：使用 Element Plus 的 Table 和 Form 组件，
    实现按日期、学号筛选的查询面板，并支持导出 Excel。
    对应评分点：考勤记录查询(3分)
  -->
  <div class="records-page">
    <!-- ========== 筛选表单区 ========== -->
    <el-card shadow="hover" class="filter-card">
      <template #header>
        <span>查询条件</span>
      </template>

      <!--
        el-form 的 inline 模式：将表单项横向排列，适合筛选场景。
        ref="filterFormRef" 用于手动触发重置。
      -->
      <el-form :model="filterForm" inline ref="filterFormRef" label-width="70px">
        <!-- 日期选择器：限制只能选择日期（不含时间） -->
        <el-form-item label="日期" prop="date">
          <el-date-picker
            v-model="filterForm.date"
            type="date"
            placeholder="选择日期"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            clearable
            style="width: 180px"
          />
        </el-form-item>

        <!-- 学号输入框：教师可任意输入，学生账号后端会强制覆盖 -->
        <el-form-item label="学号" prop="student_id">
          <el-input
            v-model="filterForm.student_id"
            placeholder="输入学号（可选）"
            clearable
            style="width: 200px"
          />
        </el-form-item>

        <el-form-item>
          <el-button type="primary" icon="Search" :loading="isLoading" @click="handleQuery">
            查询
          </el-button>
          <el-button icon="Refresh" @click="handleReset">重置</el-button>
          <!-- 导出按钮：调用后端文件流接口，触发浏览器下载 -->
          <el-button type="success" icon="Download" :loading="isExporting" @click="handleExport">
            导出 Excel
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- ========== 数据表格区 ========== -->
    <el-card shadow="hover" class="table-card">
      <template #header>
        <div class="table-header">
          <span>考勤记录列表</span>
          <el-tag type="info">共 {{ tableData.length }} 条</el-tag>
        </div>
      </template>

      <!--
        el-table：stripe 斑马纹提升可读性，border 显示边框，
        v-loading 在请求期间显示加载动画。
      -->
      <el-table
        :data="tableData"
        stripe
        border
        v-loading="isLoading"
        empty-text="暂无数据，请先设置查询条件"
        style="width: 100%"
      >
        <el-table-column prop="record_id" label="记录ID" width="90" align="center" />
        <el-table-column prop="student_id" label="学号" width="150" />
        <el-table-column prop="student_name" label="姓名" width="100" align="center" />
        <el-table-column prop="attendance_time" label="打卡时间" width="180" />

        <!-- 活体检测列：根据值渲染不同颜色的标签 -->
        <el-table-column label="活体检测" width="110" align="center">
          <template #default="{ row }">
            <el-tag :type="row.liveness_check === 'passed' ? 'success' : 'danger'" size="small">
              {{ row.liveness_check === 'passed' ? '通过' : '未通过' }}
            </el-tag>
          </template>
        </el-table-column>

        <!-- 情绪列：复用 Attendance.vue 中的情绪映射逻辑 -->
        <el-table-column label="情绪" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="emotionTagType(row.emotion)" size="small">
              {{ emotionLabel(row.emotion) }}
            </el-tag>
          </template>
        </el-table-column>

        <!-- 打卡状态列 -->
        <el-table-column label="状态" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="row.status === 'success' ? 'success' : 'danger'" size="small">
              {{ row.status === 'success' ? '成功' : '失败' }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
/**
 * 考勤记录查询页面逻辑
 * 实验要求：
 *   1. 使用 el-form + el-date-picker + el-input 构建筛选面板
 *   2. 使用 el-table 渲染后端返回的考勤记录数组
 *   3. 支持导出 Excel（处理后端返回的二进制文件流）
 */
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getAttendanceRecords, exportAttendance } from '@/api/index'

// ===================== 响应式状态 =====================
const filterFormRef = ref(null)  // 表单实例引用，用于重置
const isLoading = ref(false)     // 表格加载状态
const isExporting = ref(false)   // 导出按钮加载状态
const tableData = ref([])        // 表格数据

// 筛选表单数据模型
const filterForm = reactive({
  date: '',        // 日期，格式 YYYY-MM-DD
  student_id: '',  // 学号
})

// ===================== 查询逻辑 =====================

/**
 * 执行查询：将表单数据作为 query 参数传给后端
 * 空字符串字段不传递（后端不做过滤）
 */
async function handleQuery() {
  isLoading.value = true
  try {
    // 构建请求参数，过滤掉空值字段
    const params = {}
    if (filterForm.date) params.date = filterForm.date
    if (filterForm.student_id) params.student_id = filterForm.student_id

    const res = await getAttendanceRecords(params)
    tableData.value = res.data
  } catch (err) {
    // 错误已由 request.js 统一处理，此处无需重复弹窗
  } finally {
    isLoading.value = false
  }
}

/** 重置表单并清空表格数据 */
function handleReset() {
  filterFormRef.value?.resetFields()
  tableData.value = []
}

// ===================== 导出 Excel 逻辑 =====================

/**
 * 导出考勤数据为 Excel 文件
 * 实现原理：
 *   1. 后端返回二进制文件流（Blob），不是 JSON
 *   2. 前端创建一个临时的 <a> 标签，设置 href 为 Blob URL
 *   3. 模拟点击触发浏览器下载，下载完成后释放 URL 对象
 */
async function handleExport() {
  isExporting.value = true
  try {
    const params = {}
    if (filterForm.date) params.date = filterForm.date
    if (filterForm.student_id) params.student_id = filterForm.student_id

    // exportAttendance 在 request.js 中配置了 responseType: 'blob'
    const response = await exportAttendance(params)

    // 从响应头中读取文件名，若没有则使用默认名
    const disposition = response.headers['content-disposition'] || ''
    const filenameMatch = disposition.match(/filename="?([^";\n]+)"?/)
    const filename = filenameMatch ? filenameMatch[1] : 'attendance_report.xlsx'

    // 创建 Blob URL 并触发下载
    const blob = new Blob([response.data], {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    // 释放内存中的临时 URL
    URL.revokeObjectURL(url)

    ElMessage.success('导出成功')
  } catch (err) {
    ElMessage.error('导出失败，请稍后重试')
  } finally {
    isExporting.value = false
  }
}

// ===================== 情绪辅助函数（与 Attendance.vue 保持一致） =====================
function emotionLabel(emotion) {
  const map = {
    Happy: '开心', Neutral: '平静', Sad: '悲伤',
    Surprise: '惊讶', Angry: '愤怒', Fear: '恐惧', Disgust: '厌恶',
  }
  return map[emotion] || emotion || '未知'
}

function emotionTagType(emotion) {
  const map = {
    Happy: 'success', Neutral: 'info', Sad: 'primary',
    Surprise: 'warning', Angry: 'danger',
  }
  return map[emotion] || 'info'
}

// ===================== 初始化：页面加载时自动查询今日记录 =====================
onMounted(() => {
  // 默认填入今日日期，方便用户直接查看当天考勤
  const today = new Date().toISOString().slice(0, 10)
  filterForm.date = today
  handleQuery()
})
</script>

<style scoped>
.records-page {
  padding: 20px;
}

.filter-card {
  margin-bottom: 20px;
}

.table-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
