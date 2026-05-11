<template>
  <el-container class="main-layout">
    <el-aside width="220px" class="sidebar">
      <div class="logo">
        <el-icon :size="24" color="#db7093"><School /></el-icon>
        <span class="logo-text">人脸考勤与情绪识别</span>
      </div>

      <el-menu
        :default-active="$route.path"
        router
        class="custom-menu"
        background-color="transparent"
        text-color="#606266"
        active-text-color="#db7093"
      >
        <el-menu-item index="/attendance">
          <el-icon><Camera /></el-icon>
          <span>考勤打卡</span>
        </el-menu-item>

        <el-menu-item
          v-if="role === 'teacher'"
          index="/group-photo"
        >
          <el-icon><Picture /></el-icon>
          <span>活动合照分析</span>
        </el-menu-item>

        <el-menu-item index="/records">
          <el-icon><List /></el-icon>
          <span>考勤记录</span>
        </el-menu-item>

        <el-menu-item index="/dashboard">
          <el-icon><DataAnalysis /></el-icon>
          <span>班级数据看板</span>
        </el-menu-item>
      </el-menu>
    </el-aside>

    <el-container class="right-container">
      <el-header class="header">
        <div class="header-left">
          <span class="page-title">{{ $route.meta.title || '系统管理' }}</span>
        </div>

        <div class="user-info">
          <el-avatar :size="32" class="custom-avatar">
            {{ displayName.charAt(0) }}
          </el-avatar>
          <div class="user-detail">
            <span class="username">{{ displayName }}</span>
            <el-tag
              size="small"
              effect="light"
              :type="role === 'teacher' ? 'danger' : 'success'"
              class="role-tag"
            >
              {{ role === 'teacher' ? '教师' : '学生' }}
            </el-tag>
          </div>
          <el-divider direction="vertical" />
          <el-button link class="logout-btn" @click="handleLogout">
            退出系统
          </el-button>
        </div>
      </el-header>

      <el-main class="main-content">
        <div class="content-wrapper">
          <router-view />
        </div>
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { computed, reactive } from 'vue'
import { ElMessageBox } from 'element-plus'
import { Camera, List, DataAnalysis, School, Picture } from '@element-plus/icons-vue'

const role = localStorage.getItem('role') || 'student'

const userInfo = reactive(
  JSON.parse(localStorage.getItem('userInfo') || '{"name":"未知用户"}')
)

const displayName = computed(() => userInfo.name || '未知用户')

async function handleLogout() {
  await ElMessageBox.confirm('确认安全退出系统？', '提示', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'info',
    confirmButtonClass: 'custom-confirm-btn',
  })

  localStorage.clear()
  window.location.href = '/login'
}
</script>

<style scoped>
.main-layout {
  height: 100vh;
  background: linear-gradient(135deg, #fff0f5 0%, #f0f8ff 100%);
}

.sidebar {
  background: rgba(255, 255, 255, 0.4) !important;
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  border-right: 1px solid rgba(219, 112, 147, 0.1);
  display: flex;
  flex-direction: column;
}

.logo {
  height: 70px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  border-bottom: 1px solid rgba(219, 112, 147, 0.05);
}

.logo-text {
  font-size: 18px;
  font-weight: 700;
  color: #db7093;
  letter-spacing: 1px;
}

.custom-menu {
  border-right: none;
  flex: 1;
  padding-top: 10px;
}

:deep(.el-menu-item.is-active) {
  background: rgba(219, 112, 147, 0.1) !important;
  border-right: 4px solid #db7093;
  font-weight: bold;
}

:deep(.el-menu-item:hover) {
  background: rgba(219, 112, 147, 0.05) !important;
}

.header {
  background: rgba(255, 255, 255, 0.6) !important;
  backdrop-filter: blur(8px);
  border-bottom: 1px solid rgba(135, 206, 250, 0.2);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 25px;
  height: 60px;
}

.page-title {
  font-size: 16px;
  color: #555;
  font-weight: 600;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 15px;
}

.custom-avatar {
  background-color: #db7093;
  font-weight: bold;
}

.user-detail {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
}

.username {
  font-size: 14px;
  font-weight: 600;
  color: #333;
}

.role-tag {
  border: none;
  background-color: rgba(219, 112, 147, 0.1);
  color: #db7093;
  font-size: 10px;
  transform: scale(0.9);
  margin-left: -5px;
}

.logout-btn {
  color: #999;
  font-size: 13px;
}

.logout-btn:hover {
  color: #db7093;
}

.main-content {
  padding: 20px;
  overflow-y: auto;
}

.content-wrapper {
  animation: fadeIn 0.5s ease;
}

@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(10px);
  }

  to {
    opacity: 1;
    transform: translateY(0);
  }
}

:deep(.el-card) {
  border-radius: 15px;
  border: 1px solid rgba(255, 255, 255, 0.5);
  background: rgba(255, 255, 255, 0.7) !important;
  box-shadow: 0 8px 30px rgba(135, 206, 250, 0.1) !important;
}
</style>
