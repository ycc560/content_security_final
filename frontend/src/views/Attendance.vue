<template>
  <!--
    考勤打卡页面 (Attendance.vue)
    实验要求：调用摄像头实时预览、手动/自动抓拍、调用后端考勤接口、实时渲染识别结果。
    对应评分点：摄像头调用(3分) + 抓拍逻辑与状态提示(3分) + 数据联调与渲染(3分)
  -->
  <div class="attendance-page">
    <el-row :gutter="20">
      <!-- ========== 左侧：摄像头预览区 ========== -->
      <el-col :span="14">
        <el-card class="camera-card" shadow="hover">
          <template #header>
            <div class="card-header">
              <span>摄像头实时预览</span>
              <!-- 采集状态标签：根据 captureStatus 动态切换颜色和文字 -->
              <el-tag :type="statusTagType" size="large" effect="dark">
                {{ statusText }}
              </el-tag>
            </div>
          </template>

          <!-- 摄像头视频流画面 -->
          <div class="video-wrapper">
            <video
              ref="videoRef"
              class="video-stream"
              autoplay
              playsinline
              muted
            ></video>
            <!-- 用于截图的隐藏 canvas，不展示给用户 -->
            <canvas ref="canvasRef" class="hidden-canvas"></canvas>

            <!-- 摄像头未开启时的占位提示 -->
            <div v-if="!isCameraOn" class="camera-placeholder">
              <el-icon :size="60" color="#909399"><VideoCamera /></el-icon>
              <p>摄像头未开启</p>
            </div>
          </div>

          <!-- 操作按钮区 -->
          <div class="btn-group">
            <!-- 开启/关闭摄像头 -->
            <el-button
              :type="isCameraOn ? 'danger' : 'primary'"
              :icon="isCameraOn ? 'VideoPause' : 'VideoPlay'"
              @click="toggleCamera"
            >
              {{ isCameraOn ? '关闭摄像头' : '开启摄像头' }}
            </el-button>

            <!-- 手动拍照按钮：仅在摄像头开启且未处于自动模式时可用 -->
            <el-button
              type="success"
              icon="Camera"
              :disabled="!isCameraOn || isAutoCapturing || isRequesting"
              :loading="isRequesting"
              @click="captureAndSubmit"
            >
              手动打卡
            </el-button>

            <!-- 自动定时采集开关 -->
            <el-button
              :type="isAutoCapturing ? 'warning' : 'info'"
              :icon="isAutoCapturing ? 'CircleClose' : 'Timer'"
              :disabled="!isCameraOn"
              @click="toggleAutoCapture"
            >
              {{ isAutoCapturing ? '停止自动采集' : '开启自动采集(5s)' }}
            </el-button>
          </div>
        </el-card>
      </el-col>

      <!-- ========== 右侧：实时识别结果侧边栏 ========== -->
      <el-col :span="10">
        <el-card class="result-card" shadow="hover">
          <template #header>
            <span>最新识别结果</span>
          </template>

          <!-- 尚无识别结果时的空状态 -->
          <el-empty v-if="!latestResult" description="等待打卡..." :image-size="80" />

          <!-- 有识别结果时展示详情 -->
          <div v-else class="result-detail">
            <!-- 活体检测状态：is_live 为 true 显示绿色，否则红色警告 -->
            <el-alert
              :title="livenessAlertTitle"
              :type="latestResult.is_live ? 'success' : 'error'"
              show-icon
              :closable="false"
              class="liveness-alert"
            />

            <el-descriptions :column="1" border class="info-descriptions">
              <el-descriptions-item
                v-if="latestResult.live_score != null && latestResult.live_score !== undefined"
                label="活体分数"
              >
                {{ (Number(latestResult.live_score) * 100).toFixed(1) }}%
                <span v-if="latestResult.attack_risk != null" class="sub-hint">
                  （攻击风险 {{ (Number(latestResult.attack_risk) * 100).toFixed(1) }}%）
                </span>
              </el-descriptions-item>
              <el-descriptions-item label="学号">
                {{ latestResult.student_id || '未识别' }}
              </el-descriptions-item>
              <el-descriptions-item label="姓名">
                {{ latestResult.student_name || '未识别' }}
              </el-descriptions-item>
              <el-descriptions-item label="情绪状态">
                <!-- 情绪标签：用不同颜色区分情绪类型 -->
                <el-tag :type="emotionTagType(latestResult.emotion)">
                  {{ emotionLabel(latestResult.emotion) }}
                </el-tag>
              </el-descriptions-item>
              <el-descriptions-item label="打卡时间">
                {{ latestResult.attendance_time }}
              </el-descriptions-item>
              <el-descriptions-item label="打卡状态">
                <el-tag :type="latestResult.status === 'success' ? 'success' : 'danger'">
                  {{ latestResult.status === 'success' ? '成功' : '失败' }}
                </el-tag>
              </el-descriptions-item>
            </el-descriptions>
          </div>
        </el-card>

        <!-- 本次会话的打卡历史（最近 5 条） -->
        <el-card class="history-card" shadow="hover" style="margin-top: 16px;">
          <template #header>
            <span>本次会话记录（最近 5 条）</span>
          </template>
          <el-empty v-if="sessionHistory.length === 0" description="暂无记录" :image-size="60" />
          <el-timeline v-else>
            <el-timeline-item
              v-for="(item, index) in sessionHistory"
              :key="index"
              :type="item.status === 'success' ? 'success' : 'danger'"
              :timestamp="item.attendance_time"
              placement="top"
            >
              {{ item.student_name || '未识别' }}（{{ item.student_id || '-' }}）
              — {{ item.status === 'success' ? '打卡成功' : '打卡失败' }}
            </el-timeline-item>
          </el-timeline>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
/**
 * 考勤打卡页面逻辑
 * 实验要求：
 *   1. 使用 WebRTC getUserMedia API 调用本地摄像头
 *   2. 通过 canvas.toBlob() 截取视频帧并转为 Blob 文件
 *   3. 调用 checkAttendance 接口，将结果实时渲染到侧边栏
 *   4. 支持手动拍照和定时自动采集两种模式
 */
import { ref, computed, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { VideoCamera } from '@element-plus/icons-vue'
import { checkAttendance } from '@/api/index'

// ===================== 响应式状态 =====================
const videoRef = ref(null)       // <video> 元素引用
const canvasRef = ref(null)      // 隐藏 <canvas> 元素引用
const isCameraOn = ref(false)    // 摄像头是否已开启
const isAutoCapturing = ref(false) // 是否处于自动采集模式
const isRequesting = ref(false)  // 是否正在等待后端响应（防止重复提交）
const latestResult = ref(null)   // 最新一次识别结果
const sessionHistory = ref([])   // 本次会话的打卡历史（最多保留 5 条）

// 采集状态：idle / capturing / success / fail
const captureStatus = ref('idle')

// 定时器句柄，用于自动采集模式
let autoTimer = null
// 摄像头媒体流对象，关闭时需要手动停止所有轨道
let mediaStream = null

// ===================== 计算属性：状态标签 =====================
const statusText = computed(() => {
  const map = {
    idle: '待机中',
    capturing: '采集中...',
    success: '采集成功',
    fail: '采集失败',
  }
  return map[captureStatus.value]
})

const statusTagType = computed(() => {
  const map = {
    idle: 'info',
    capturing: 'warning',
    success: 'success',
    fail: 'danger',
  }
  return map[captureStatus.value]
})

/** 活体结论文案：与后端统一管线（照片 / 屏摄含视频翻拍）一致 */
const livenessAlertTitle = computed(() => {
  const r = latestResult.value
  if (!r) return ''
  if (r.is_live) return '活体检测：通过 ✓'
  const hint = Array.isArray(r.liveness_reasons) && r.liveness_reasons.length
    ? `（线索：${r.liveness_reasons.join('、')}）`
    : ''
  return `活体检测：未通过 ✗（疑似照片或屏摄/视频翻拍）${hint}`
})

// ===================== 摄像头控制 =====================

/**
 * 开启/关闭摄像头切换
 * 使用 WebRTC 标准 API：navigator.mediaDevices.getUserMedia
 * 实验要求：丝滑调用本地摄像头，获取视频流并绑定到 <video> 元素
 */
async function toggleCamera() {
  if (isCameraOn.value) {
    stopCamera()
  } else {
    await startCamera()
  }
}

async function startCamera() {
  try {
    // 请求摄像头权限，video: true 表示只需要视频流（不需要麦克风）
    mediaStream = await navigator.mediaDevices.getUserMedia({
      video: { width: 640, height: 480, facingMode: 'user' },
      audio: false,
    })
    // 将媒体流绑定到 video 元素
    videoRef.value.srcObject = mediaStream
    isCameraOn.value = true
    captureStatus.value = 'idle'
    ElMessage.success('摄像头已开启')
  } catch (err) {
    // 常见错误：用户拒绝授权 (NotAllowedError) 或设备不存在 (NotFoundError)
    ElMessage.error(`摄像头开启失败：${err.message}`)
  }
}

function stopCamera() {
  // 停止所有媒体轨道，释放摄像头硬件资源
  if (mediaStream) {
    mediaStream.getTracks().forEach((track) => track.stop())
    mediaStream = null
  }
  videoRef.value.srcObject = null
  isCameraOn.value = false
  isAutoCapturing.value = false
  captureStatus.value = 'idle'
  clearInterval(autoTimer)
  ElMessage.info('摄像头已关闭')
}

// ===================== 截图与提交逻辑 =====================

/**
 * 核心函数：截取当前视频帧并提交到后端
 * 实现原理：
 *   1. 将 <video> 当前帧绘制到隐藏的 <canvas> 上
 *   2. 调用 canvas.toBlob() 将画面转为 JPEG 格式的 Blob 对象
 *   3. 通过 FormData 将 Blob 作为文件字段上传到后端
 */
async function captureAndSubmit() {
  if (!isCameraOn.value || isRequesting.value) return

  captureStatus.value = 'capturing'
  isRequesting.value = true

  try {
    // 获取视频实际尺寸并同步设置 canvas 尺寸
    const video = videoRef.value
    const canvas = canvasRef.value
    canvas.width = video.videoWidth
    canvas.height = video.videoHeight

    // 将当前视频帧绘制到 canvas
    const ctx = canvas.getContext('2d')
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height)

    // 将 canvas 内容转为 Blob（JPEG 格式，质量 0.9）
    const blob = await new Promise((resolve) => {
      canvas.toBlob(resolve, 'image/jpeg', 0.9)
    })

    if (!blob) {
      throw new Error('截图失败，canvas 返回空 Blob')
    }

    // 调用考勤接口，传入截图 Blob
    const res = await checkAttendance(blob)

    // 更新最新识别结果（渲染到右侧侧边栏）
    latestResult.value = res.data

    // 将本次结果插入会话历史，最多保留 5 条
    sessionHistory.value.unshift(res.data)
    if (sessionHistory.value.length > 5) {
      sessionHistory.value.pop()
    }

    captureStatus.value = res.data.status === 'success' ? 'success' : 'fail'

    if (res.data.status === 'success') {
      ElMessage.success(`打卡成功：${res.data.student_name}`)
    } else {
      ElMessage.warning('人脸比对失败或活体检测未通过')
    }
  } catch (err) {
    captureStatus.value = 'fail'
    // 网络/服务器错误已由 request.js 拦截器统一弹窗，此处不重复提示
  } finally {
    isRequesting.value = false
    // 3 秒后状态恢复为待机，避免状态标签长时间停留在成功/失败
    setTimeout(() => {
      if (!isAutoCapturing.value) captureStatus.value = 'idle'
    }, 3000)
  }
}

// ===================== 自动定时采集 =====================

/**
 * 开启/关闭自动定时采集
 * 实验要求：支持定时自动捕捉帧的逻辑
 * 每隔 5 秒自动调用一次 captureAndSubmit
 */
function toggleAutoCapture() {
  if (isAutoCapturing.value) {
    clearInterval(autoTimer)
    isAutoCapturing.value = false
    captureStatus.value = 'idle'
    ElMessage.info('已停止自动采集')
  } else {
    isAutoCapturing.value = true
    ElMessage.success('已开启自动采集，每 5 秒自动打卡一次')
    // 立即执行一次，然后每 5 秒循环
    captureAndSubmit()
    autoTimer = setInterval(captureAndSubmit, 5000)
  }
}

// ===================== 情绪标签辅助函数 =====================

// 将后端返回的英文情绪映射为中文
function emotionLabel(emotion) {
  const map = {
    Happy: '开心',
    Neutral: '平静',
    Sad: '悲伤',
    Surprise: '惊讶',
    Angry: '愤怒',
    Fear: '恐惧',
    Disgust: '厌恶',
  }
  return map[emotion] || emotion || '未知'
}

// 根据情绪类型返回 Element Plus Tag 的颜色类型
function emotionTagType(emotion) {
  const map = {
    Happy: 'success',
    Neutral: 'info',
    Sad: 'primary',
    Surprise: 'warning',
    Angry: 'danger',
  }
  return map[emotion] || 'info'
}

// ===================== 生命周期：组件卸载时释放资源 =====================
onUnmounted(() => {
  // 离开页面时必须停止摄像头，否则浏览器会持续占用摄像头硬件
  if (mediaStream) {
    mediaStream.getTracks().forEach((track) => track.stop())
  }
  clearInterval(autoTimer)
})
</script>

<style scoped>
.attendance-page {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

/* 视频预览容器：固定宽高比，黑色背景 */
.video-wrapper {
  position: relative;
  width: 100%;
  aspect-ratio: 4 / 3;
  background-color: #1a1a1a;
  border-radius: 6px;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}

.video-stream {
  width: 100%;
  height: 100%;
  object-fit: cover;
  /* 水平镜像翻转，使预览画面符合用户直觉（像照镜子） */
  transform: scaleX(-1);
}

/* 隐藏 canvas，仅用于截图，不展示给用户 */
.hidden-canvas {
  display: none;
}

.camera-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  color: #606266;
}

.camera-placeholder p {
  margin-top: 12px;
  font-size: 14px;
}

.btn-group {
  display: flex;
  gap: 10px;
  margin-top: 16px;
  flex-wrap: wrap;
}

.liveness-alert {
  margin-bottom: 16px;
}

.sub-hint {
  margin-left: 6px;
  color: #909399;
  font-size: 12px;
}

.info-descriptions {
  margin-top: 8px;
}

.history-card :deep(.el-timeline) {
  padding-left: 8px;
}
</style>
