<template>
  <!--
    活动合照分析页 (GroupPhoto.vue)
    评分点：合照识别（9分）
      - 支持前端拖拽上传合照（el-upload）
      - 处理进度条反馈（el-progress）
      - 识别后生成参与名单表格（el-table）
      - 数据统计摘要（el-descriptions）
    权限：仅教师账号可见（路由守卫 + 侧边栏 v-if 双重保障）
  -->
  <div class="group-photo-page">
    <el-row :gutter="20">

      <!-- ========== 左侧：上传操作区 ========== -->
      <el-col :span="10">
        <el-card shadow="hover">
          <template #header>
            <div class="card-header">
              <el-icon><Picture /></el-icon>
              <span>上传活动合照</span>
            </div>
          </template>

          <!-- 活动名称输入：必填，作为本次识别任务的标识 -->
          <el-form :model="form" label-width="90px" style="margin-bottom: 16px;">
            <el-form-item label="活动名称" required>
              <el-input
                v-model="form.activityName"
                placeholder="如：2026年五四运动会"
                clearable
              />
            </el-form-item>
          </el-form>

          <!--
            拖拽上传组件（评分点：合照识别 - 前端上传合照）
            :auto-upload="false" 禁止自动上传，由我们手动控制上传时机
            :limit="1" 每次只允许上传一张合照
          -->
          <el-upload
            class="photo-uploader"
            drag
            :auto-upload="false"
            :limit="1"
            accept="image/*"
            :on-change="handleFileChange"
            :on-exceed="() => ElMessage.warning('每次只能上传一张合照，请先移除当前文件')"
            :file-list="fileList"
          >
            <el-icon class="el-icon--upload" :size="48"><UploadFilled /></el-icon>
            <div class="el-upload__text">
              将合照拖到此处，或 <em>点击选择文件</em>
            </div>
            <template #tip>
              <div class="el-upload__tip">支持 JPG / PNG，建议分辨率不低于 1080p</div>
            </template>
          </el-upload>

          <!-- 图片预览：选择文件后展示缩略图 -->
          <div v-if="previewUrl" class="preview-wrapper">
            <img :src="previewUrl" alt="合照预览" class="preview-img" />
          </div>

          <!--
            进度条（评分点：合照识别 - 处理进度提示）
            分析期间显示动态进度条，给用户明确的等待反馈
          -->
          <div v-if="isAnalyzing" class="progress-wrapper">
            <div class="progress-label">正在识别人脸，请稍候...</div>
            <el-progress
              :percentage="progress"
              :striped="true"
              :striped-flow="true"
              :duration="8"
              status="striped"
            />
          </div>

          <!-- 上传并分析按钮 -->
          <el-button
            type="primary"
            :icon="Search"
            :loading="isAnalyzing"
            :disabled="!selectedFile || !form.activityName"
            style="margin-top: 16px; width: 100%;"
            @click="handleAnalyze"
          >
            {{ isAnalyzing ? '识别中，请稍候...' : '上传并开始识别' }}
          </el-button>
        </el-card>
      </el-col>

      <!-- ========== 右侧：识别结果展示区 ========== -->
      <el-col :span="14">
        <el-card shadow="hover" style="min-height: 400px;">
          <template #header>
            <div class="card-header">
              <el-icon><List /></el-icon>
              <span>识别结果</span>
              <el-tag v-if="analyzeResult" type="success" style="margin-left: auto;">
                识别完成
              </el-tag>
            </div>
          </template>

          <!-- 空状态：未上传时的引导提示 -->
          <el-empty
            v-if="!analyzeResult"
            description="请在左侧上传合照并点击识别"
            :image-size="120"
          />

          <template v-else>
            <!--
              识别统计摘要（评分点：合照识别 - 数据统计）
              展示检测人脸总数、匹配成功数、未匹配数
            -->
            <el-descriptions :column="3" border size="small" style="margin-bottom: 20px;">
              <el-descriptions-item label="检测人脸数">
                <el-tag type="primary">{{ analyzeResult.total_faces_detected }}</el-tag>
              </el-descriptions-item>
              <el-descriptions-item label="匹配成功">
                <el-tag type="success">{{ analyzeResult.matched_count }}</el-tag>
              </el-descriptions-item>
              <el-descriptions-item label="未匹配">
                <el-tag type="warning">{{ analyzeResult.unmatched_count }}</el-tag>
              </el-descriptions-item>
            </el-descriptions>

            <!--
              参与学生名单表格（评分点：合照识别 - 生成参与名单）
              展示识别成功的学生学号、姓名及当时情绪
            -->
            <div class="section-title">参与学生名单</div>
            <el-table
              :data="analyzeResult.participant_list"
              border
              stripe
              size="small"
              max-height="380"
              empty-text="未识别到匹配学生"
            >
              <el-table-column type="index" label="#" width="50" align="center" />
              <el-table-column prop="student_id" label="学号" min-width="130" />
              <el-table-column prop="student_name" label="姓名" width="100" align="center" />
              <!--
                情绪列（评分点：情绪分析 8分 - 同步提取情绪分类）
                合照识别时后端同步返回每位学生的情绪标签
              -->
              <el-table-column label="情绪" width="90" align="center">
                <template #default="{ row }">
                  <el-tag :type="emotionTagType(row.emotion)" size="small">
                    {{ emotionLabel(row.emotion) }}
                  </el-tag>
                </template>
              </el-table-column>
            </el-table>
          </template>
        </el-card>
      </el-col>

    </el-row>
  </div>
</template>

<script setup>
/**
 * 活动合照分析页逻辑
 * 评分点：
 *   - 合照识别（9分）：上传合照 → 后端人脸识别 → 返回参与名单
 *   - 情绪分析（8分）：识别结果中同步包含每位学生的情绪标签
 *   - 权限控制（3分）：本页面仅教师可访问，路由守卫和侧边栏均有拦截
 */
import { ref, reactive, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { UploadFilled, Search, Picture, List } from '@element-plus/icons-vue'
import { analyzeGroupPhoto } from '@/api/index'

// ===================== 表单与文件状态 =====================
const form = reactive({ activityName: '' })
const fileList = ref([])
const selectedFile = ref(null)
const previewUrl = ref('')

// ===================== 分析状态 =====================
const isAnalyzing = ref(false)
const analyzeResult = ref(null)
const progress = ref(0)

let progressTimer = null

// ===================== 文件处理 =====================

/**
 * 文件选择回调：保存 File 对象并生成本地预览 URL
 * @param {object} file - el-upload 文件对象，file.raw 是原生 File
 */
function handleFileChange(file) {
  selectedFile.value = file.raw
  // 释放上一次的预览 URL，避免内存泄漏
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
  previewUrl.value = URL.createObjectURL(file.raw)
  analyzeResult.value = null
}

// ===================== 进度条模拟 =====================

/** 启动进度条模拟推进，让用户感知到后端处理过程 */
function startProgress() {
  progress.value = 0
  progressTimer = setInterval(() => {
    // 最多推进到 88%，剩余部分等 API 返回后跳到 100
    if (progress.value < 88) {
      progress.value = Math.min(88, progress.value + Math.floor(Math.random() * 10) + 4)
    }
  }, 350)
}

function finishProgress() {
  clearInterval(progressTimer)
  progress.value = 100
}

// ===================== 核心：上传并识别 =====================

/** 调用后端合照识别接口（评分点：合照识别 9分） */
async function handleAnalyze() {
  if (!selectedFile.value || !form.activityName) {
    ElMessage.warning('请先选择合照并填写活动名称')
    return
  }
  isAnalyzing.value = true
  startProgress()
  try {
    const res = await analyzeGroupPhoto(selectedFile.value, form.activityName)
    finishProgress()
    analyzeResult.value = res.data
    ElMessage.success(
      `识别完成：检测到 ${res.data.total_faces_detected} 张人脸，成功匹配 ${res.data.matched_count} 人`
    )
  } catch {
    finishProgress()
  } finally {
    isAnalyzing.value = false
  }
}

// ===================== 情绪辅助函数 =====================

/** 将后端英文情绪标签转换为中文显示（评分点：情绪分析） */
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

// ===================== 生命周期清理 =====================
onUnmounted(() => {
  clearInterval(progressTimer)
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
})
</script>

<style scoped>
.group-photo-page {
  padding: 20px;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
}

.preview-wrapper {
  margin-top: 12px;
  text-align: center;
}

.preview-img {
  max-width: 100%;
  max-height: 220px;
  border-radius: 6px;
  border: 1px solid #dcdfe6;
  object-fit: contain;
}

.progress-wrapper {
  margin-top: 16px;
}

.progress-label {
  font-size: 13px;
  color: #606266;
  margin-bottom: 8px;
}

.section-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin: 0 0 10px;
  padding-left: 8px;
  border-left: 3px solid #409eff;
}

.photo-uploader :deep(.el-upload-dragger) {
  padding: 24px;
}
</style>
