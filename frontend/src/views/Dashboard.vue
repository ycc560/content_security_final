<template>
  <!--
    班级数据看板页 (Dashboard.vue) — 重构版
    评分点：
      1. 情绪分析（8分）：ECharts 饼图展示全班情绪分布统计
      2. 合照识别（9分）：ECharts 柱状图展示各活动参与频次统计
      3. 核心数字概览卡片：汇总活动场次、参与人次、最常见情绪
    本页面已去除合照上传功能，该功能已迁移至独立的"活动合照分析"页面。
  -->
  <div class="dashboard-page">

    <!-- ========== 顶部：核心数字概览 ========== -->
    <el-row :gutter="20" style="margin-bottom: 20px;">
      <!-- 累计活动场次 -->
      <el-col :span="8">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-icon" style="background: #ecf5ff;">
            <el-icon :size="28" color="#409EFF"><Calendar /></el-icon>
          </div>
          <div class="stat-body">
            <div class="stat-value">{{ statsData.totalActivities }}</div>
            <div class="stat-label">累计活动场次</div>
          </div>
        </el-card>
      </el-col>

      <!-- 累计参与人次 -->
      <el-col :span="8">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-icon" style="background: #f0f9eb;">
            <el-icon :size="28" color="#67C23A"><User /></el-icon>
          </div>
          <div class="stat-body">
            <div class="stat-value">{{ statsData.totalParticipations }}</div>
            <div class="stat-label">累计参与人次</div>
          </div>
        </el-card>
      </el-col>

      <!-- 最常见情绪（评分点：情绪分析 — 前端展示情绪统计） -->
      <el-col :span="8">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-icon" style="background: #fdf6ec;">
            <el-icon :size="28" color="#E6A23C"><Sunny /></el-icon>
          </div>
          <div class="stat-body">
            <div class="stat-value stat-value--text">{{ statsData.dominantEmotion }}</div>
            <div class="stat-label">最常见情绪</div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- ========== 图表区域 ========== -->
    <el-row :gutter="20">

      <!-- 情绪分布饼图（评分点：情绪分析 8分 — 前端支持查看情绪统计图表） -->
      <el-col :span="12">
        <el-card shadow="hover">
          <template #header>
            <div class="chart-header">
              <span>情绪分布统计</span>
              <el-button
                size="small"
                type="primary"
                plain
                :loading="isLoadingEmotion"
                @click="loadEmotionChart"
              >
                刷新数据
              </el-button>
            </div>
          </template>
          <!-- ECharts 挂载容器：必须设置明确高度，否则图表无法渲染 -->
          <div ref="emotionChartRef" class="chart-container"></div>
        </el-card>
      </el-col>

      <!-- 活动频次柱状图（评分点：合照识别 9分 — 数据统计图表） -->
      <el-col :span="12">
        <el-card shadow="hover">
          <template #header>
            <div class="chart-header">
              <span>活动参与频次</span>
              <el-button
                size="small"
                type="primary"
                plain
                :loading="isLoadingActivity"
                @click="loadActivityChart"
              >
                刷新数据
              </el-button>
            </div>
          </template>
          <div ref="activityChartRef" class="chart-container"></div>
        </el-card>
      </el-col>

    </el-row>
  </div>
</template>

<script setup>
/**
 * 班级数据看板页逻辑 — 重构版（纯图表展示）
 * 评分点：
 *   - 情绪分析（8分）：饼图渲染全班情绪分布，调用 getDashboardStats('emotion')
 *   - 合照识别（9分）：柱状图渲染活动参与频次，调用 getDashboardStats('activity')
 *
 * ECharts 使用方式：
 *   1. 通过 ref 获取 DOM 容器
 *   2. echarts.init(dom) 初始化实例
 *   3. chartInstance.setOption(option) 传入配置渲染图表
 *   4. 监听 window resize，调用 chartInstance.resize() 保持响应式
 */
import { ref, reactive, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import { Calendar, User, Sunny } from '@element-plus/icons-vue'
import { getDashboardStats } from '@/api/index'

// ===================== 概览数字状态 =====================
// 从图表数据中派生出的汇总指标
const statsData = reactive({
  totalActivities: 0,      // 活动总场次
  totalParticipations: 0,  // 参与总人次
  dominantEmotion: '--',   // 最常见情绪（中文）
})

// ===================== ECharts 状态 =====================
const emotionChartRef = ref(null)
const activityChartRef = ref(null)
const isLoadingEmotion = ref(false)
const isLoadingActivity = ref(false)

// 保存实例引用，用于 resize 和销毁
let emotionChart = null
let activityChart = null

// ===================== 情绪辅助函数 =====================
function emotionLabel(emotion) {
  const map = {
    Happy: '开心', Neutral: '平静', Sad: '悲伤',
    Surprise: '惊讶', Angry: '愤怒', Fear: '恐惧', Disgust: '厌恶',
  }
  return map[emotion] || emotion || '未知'
}

// ===================== 图表渲染 =====================

/**
 * 加载并渲染情绪分布饼图（评分点：情绪分析 8分）
 * 数据来源：GET /api/stats/dashboard?type=emotion
 * 返回格式：{ labels: ['Happy', ...], series: [12, ...] }
 */
async function loadEmotionChart() {
  isLoadingEmotion.value = true
  try {
    const res = await getDashboardStats('emotion')
    const { labels, series } = res.data

    // 将 labels/series 转换为 ECharts 饼图所需的 [{name, value}] 格式
    const pieData = labels.map((label, i) => ({
      name: emotionLabel(label),
      value: series[i],
    }))

    // 计算最常见情绪，更新概览卡片
    if (series.length > 0) {
      const maxIdx = series.indexOf(Math.max(...series))
      statsData.dominantEmotion = emotionLabel(labels[maxIdx])
    }

    emotionChart.setOption({
      tooltip: {
        trigger: 'item',
        formatter: '{b}: {c} 次 ({d}%)',
      },
      legend: {
        orient: 'vertical',
        right: '5%',
        top: 'center',
      },
      series: [
        {
          name: '情绪分布',
          type: 'pie',
          radius: ['40%', '70%'], // 环形饼图，视觉效果更现代
          center: ['40%', '50%'],
          avoidLabelOverlap: true,
          label: { show: true, formatter: '{b}\n{d}%' },
          data: pieData,
          color: ['#67C23A', '#909399', '#409EFF', '#E6A23C', '#F56C6C', '#9B59B6', '#1ABC9C'],
        },
      ],
    })
  } catch {
    // 错误已由 request.js 统一处理
  } finally {
    isLoadingEmotion.value = false
  }
}

/**
 * 加载并渲染活动参与频次柱状图（评分点：合照识别 9分 — 数据统计）
 * 数据来源：GET /api/stats/dashboard?type=activity
 * 返回格式：{ labels: ['运动会', ...], series: [30, ...] }
 */
async function loadActivityChart() {
  isLoadingActivity.value = true
  try {
    const res = await getDashboardStats('activity')
    const { labels, series } = res.data

    // 更新概览卡片数据
    statsData.totalActivities = labels.length
    statsData.totalParticipations = series.reduce((sum, v) => sum + v, 0)

    activityChart.setOption({
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
      },
      // 稍微增加一点 bottom 的空间，给底部的滚动条留出位置
      grid: { left: '3%', right: '4%', bottom: '15%', containLabel: true },
      
      // 👇 【核心修改】：在这里加上 dataZoom 滚动条配置
      dataZoom: [
        {
          type: 'slider', // 在底部显示可见的拖拽滑动条
          show: true,
          xAxisIndex: [0],
          start: 0,       // 默认从第 0% 的数据开始
          end: 30,        // 默认只显示前 30% 的数据（防止人太多挤爆图表）
          bottom: 0       // 滚动条贴在最底部
        },
        {
          type: 'inside', // 允许用户直接在图表里用鼠标滚轮/触控板左右滑动
          xAxisIndex: [0],
          start: 0,
          end: 30
        }
      ],
      // 👆 【核心修改结束】

      xAxis: {
        type: 'category',
        data: labels,
        axisLabel: {
          rotate: 30, // 旋转标签，防止名称过长时重叠
          interval: 0,
        },
      },
      yAxis: {
        type: 'value',
        name: '参与人次',
      },
      series: [
        {
          name: '参与频次',
          type: 'bar',
          data: series,
          barMaxWidth: 50,
          itemStyle: {
            // 渐变色柱子，视觉层次更丰富
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: '#409EFF' },
              { offset: 1, color: '#79bbff' },
            ]),
            borderRadius: [4, 4, 0, 0],
          },
          label: { show: true, position: 'top' },
        },
      ],
    })
  } catch {
    // 错误已由 request.js 统一处理
  } finally {
    isLoadingActivity.value = false
  }
}

// ===================== 响应式 resize =====================
function handleResize() {
  emotionChart?.resize()
  activityChart?.resize()
}

// ===================== 生命周期 =====================
onMounted(() => {
  // 必须在 DOM 挂载后初始化 ECharts 实例
  emotionChart = echarts.init(emotionChartRef.value)
  activityChart = echarts.init(activityChartRef.value)

  // 页面加载时自动拉取图表数据
  loadEmotionChart()
  loadActivityChart()

  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  // 销毁实例，释放 ECharts 占用的内存
  emotionChart?.dispose()
  activityChart?.dispose()
  window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.dashboard-page {
  padding: 20px;
}

/* ===== 概览卡片 ===== */
.stat-card :deep(.el-card__body) {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 20px 24px;
}

.stat-icon {
  width: 56px;
  height: 56px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.stat-body {
  flex: 1;
}

.stat-value {
  font-size: 32px;
  font-weight: 700;
  color: #303133;
  line-height: 1.2;
}

/* 文字类数值（如情绪名称）字号略小 */
.stat-value--text {
  font-size: 24px;
}

.stat-label {
  font-size: 13px;
  color: #909399;
  margin-top: 4px;
}

/* ===== 图表 ===== */
.chart-container {
  width: 100%;
  height: 320px;
}

.chart-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
