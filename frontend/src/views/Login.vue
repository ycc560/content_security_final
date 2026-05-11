<template>
  <div class="login-container">
    <div class="login-overlay"></div>

    <el-card class="login-card" shadow="never">
      <div class="login-header">
        <h1 class="platform-title">人脸考勤与情绪识别</h1>
        <div class="title-underline"></div>
      </div>

      <el-form
        ref="loginFormRef"
        :model="loginForm"
        :rules="rules"
        label-position="top"
        class="login-form"
        @keyup.enter="handleLogin"
      >
        <el-form-item label="用户名 / 学号" prop="username">
          <el-input
            v-model="loginForm.username"
            placeholder="请输入用户名或学号"
            :prefix-icon="User"
            size="large"
            clearable
          />
        </el-form-item>

        <el-form-item label="密码" prop="password">
          <el-input
            v-model="loginForm.password"
            type="password"
            placeholder="请输入密码"
            :prefix-icon="Lock"
            size="large"
            show-password
          />
        </el-form-item>

        <div class="form-options">
          <el-checkbox v-model="rememberMe">记住我</el-checkbox>
          <el-text type="info">教师/学生默认密码：123456</el-text>
        </div>

        <el-button
          type="primary"
          :loading="isLoading"
          class="login-submit-btn"
          @click="handleLogin"
        >
          开始登录
        </el-button>
      </el-form>

      <div class="login-footer">
        <p>© 2026 内容安全实验第 1 小组</p>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { User, Lock } from '@element-plus/icons-vue'
import { login } from '@/api/index'

const router = useRouter()
const loginFormRef = ref(null)
const isLoading = ref(false)
const rememberMe = ref(false)
const loginForm = reactive({ username: '', password: '' })

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

async function handleLogin() {
  await loginFormRef.value.validate()
  isLoading.value = true

  try {
    const res = await login(loginForm.username, loginForm.password)
    localStorage.setItem('token', res.data.token)
    localStorage.setItem('userInfo', JSON.stringify(res.data.user_info))
    localStorage.setItem('role', res.data.role)

    if (rememberMe.value) {
      localStorage.setItem('rememberedUsername', loginForm.username)
    } else {
      localStorage.removeItem('rememberedUsername')
    }

    ElMessage.success(`欢迎回来，${res.data.user_info.name}`)
    router.replace('/')
  } finally {
    isLoading.value = false
  }
}
</script>

<style scoped>
.login-container {
  display: flex;
  height: 100vh;
  width: 100vw;
  overflow: hidden;
  background-image: url('@/assets/bg.jpg');
  background-size: cover;
  background-position: center;
  background-repeat: no-repeat;
  align-items: center;
  justify-content: flex-end;
  position: relative;
}

.login-overlay {
  position: absolute;
  inset: 0;
  background: linear-gradient(to right, rgba(255, 255, 255, 0) 50%, rgba(255, 182, 193, 0.2) 100%);
  z-index: 1;
}

.login-card {
  position: relative;
  z-index: 2;
  width: 520px;
  min-height: 680px;
  padding: 60px 45px;
  border-radius: 40px;
  background: rgba(255, 255, 255, 0.45);
  border: 1px solid rgba(255, 255, 255, 0.5);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  box-shadow: 0 25px 50px rgba(0, 0, 0, 0.1);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.login-header {
  text-align: center;
  margin-bottom: 50px;
}

.platform-title {
  font-size: 38px;
  font-weight: 900;
  color: #d9759d;
  letter-spacing: 4px;
  margin-bottom: 15px;
  text-shadow:
    2px 2px 0 rgba(255, 255, 255, 0.9),
    -1px -1px 0 rgba(255, 255, 255, 0.9),
    0 8px 15px rgba(207, 80, 131, 0.3);
  transform: skew(-5deg);
  transition: all 0.3s ease;
}

.platform-title:hover {
  transform: skew(-5deg) scale(1.05);
}

.title-underline {
  width: 80px;
  height: 6px;
  background: linear-gradient(90deg, #fff, #db7093);
  margin: 10px auto 0;
  border-radius: 3px;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
}

.login-form {
  margin-bottom: 20px;
}

:deep(.el-form-item) {
  margin-bottom: 35px;
}

:deep(.el-input__wrapper) {
  border-radius: 15px;
  background: rgba(255, 255, 255, 0.7) !important;
  border: 1px solid rgba(219, 112, 147, 0.2);
}

.form-options {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 30px;
}

.login-submit-btn {
  width: 100%;
  height: 55px;
  font-size: 18px;
  font-weight: bold;
  border-radius: 18px;
  background: linear-gradient(135deg, #db7093, #ffb6c1);
  border: none;
  color: white;
  box-shadow: 0 10px 20px rgba(219, 112, 147, 0.3);
  cursor: pointer;
}

.login-submit-btn:hover {
  filter: brightness(1.1);
  box-shadow: 0 15px 30px rgba(219, 112, 147, 0.4);
}

.login-footer {
  text-align: center;
  border-top: 1px solid rgba(255, 255, 255, 0.3);
  padding-top: 25px;
  color: #666;
  font-size: 13px;
}
</style>
