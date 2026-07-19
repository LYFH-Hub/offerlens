<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { AlertTriangle, ArrowRight, Check, CheckCircle2, ClipboardCheck, Download, FileText, History, ListChecks, LogOut, ShieldCheck, UploadCloud } from 'lucide-vue-next'

type User = { id: number; name: string; email: string }
type Resume = { id: number; filename: string; content_type: string; parsed_data: any; created_at: string }
type Analysis = { id: number; resume_id: number; job_title: string; company: string; status: string; score: number; evaluation: any; optimization: any; accepted_change_ids: string[]; model_used: string; created_at: string }

const apiBase = import.meta.env.VITE_API_URL || (import.meta.env.DEV ? 'http://127.0.0.1:8000' : '')
const token = ref(localStorage.getItem('offerlens_token') || '')
const user = ref<User | null>(null)
const authMode = ref<'login' | 'register'>('login')
const authForm = ref({ name: '', email: '', password: '' })
const authError = ref('')
const activeTab = ref<'resumes' | 'analyze' | 'records'>('resumes')
const resumes = ref<Resume[]>([])
const analyses = ref<Analysis[]>([])
const activeAnalysis = ref<Analysis | null>(null)
const selectedChanges = ref<string[]>([])
const form = ref({ jobTitle: '', company: '', jdText: '' })
const loading = ref(false)
const uploading = ref(false)
const errorMessage = ref('')
const successMessage = ref('')
const aiConfigured = ref(false)
const headers = computed(() => ({ Authorization: `Bearer ${token.value}` }))
const activeResume = computed(() => resumes.value[0])

async function request(path: string, options: RequestInit = {}) {
  const isForm = options.body instanceof FormData
  const response = await fetch(`${apiBase}${path}`, { ...options, headers: { ...(isForm ? {} : { 'Content-Type': 'application/json' }), ...headers.value, ...(options.headers || {}) } })
  const data = response.status === 204 ? null : await response.json()
  if (!response.ok) throw new Error(data?.detail || '请求失败，请稍后重试')
  return data
}
function flash(message: string, kind: 'success' | 'error' = 'success') {
  if (kind === 'error') errorMessage.value = message; else successMessage.value = message
  window.setTimeout(() => { errorMessage.value = ''; successMessage.value = '' }, 4000)
}
async function submitAuth() {
  authError.value = ''
  try {
    const endpoint = authMode.value === 'login' ? '/api/auth/login' : '/api/auth/register'
    const payload = authMode.value === 'login' ? { email: authForm.value.email, password: authForm.value.password } : authForm.value
    const data = await request(endpoint, { method: 'POST', body: JSON.stringify(payload), headers: {} })
    token.value = data.access_token; localStorage.setItem('offerlens_token', token.value); user.value = data.user; await loadWorkspace()
  } catch (error: any) { authError.value = error.message }
}
function logout() { token.value = ''; user.value = null; activeAnalysis.value = null; localStorage.removeItem('offerlens_token') }
async function loadWorkspace() {
  const [resumeData, analysisData, health] = await Promise.all([request('/api/resumes'), request('/api/analyses'), fetch(`${apiBase}/api/health`).then(r => r.json())])
  resumes.value = resumeData; analyses.value = analysisData; aiConfigured.value = health.ai_configured
  if (!activeAnalysis.value && analysisData.length) activeAnalysis.value = analysisData[0]
}
async function uploadResume(event: Event) {
  const input = event.target as HTMLInputElement; const file = input.files?.[0]; if (!file) return
  uploading.value = true
  try { const body = new FormData(); body.append('file', file); const data = await request('/api/resumes', { method: 'POST', body, headers: {} }); resumes.value.unshift(data); flash('简历已解析') }
  catch (error: any) { flash(error.message, 'error') } finally { uploading.value = false; input.value = '' }
}
async function runAnalysis() {
  if (!activeResume.value) return flash('请先在简历管理中上传简历', 'error')
  if (form.value.jdText.trim().length < 30) return flash('请粘贴至少 30 个字的岗位 JD', 'error')
  loading.value = true
  try {
    const data = await request('/api/analyses', { method: 'POST', body: JSON.stringify({ resume_id: activeResume.value.id, job_title: form.value.jobTitle || '未命名岗位', company: form.value.company, jd_text: form.value.jdText }) })
    activeAnalysis.value = data; analyses.value.unshift(data); selectedChanges.value = []; activeTab.value = 'analyze'; flash(data.model_used === 'rule-engine' ? '分析完成，当前使用规则模式' : '分析完成，请审核优化建议')
  } catch (error: any) { flash(error.message, 'error') } finally { loading.value = false }
}
function toggleChange(id: string) { selectedChanges.value = selectedChanges.value.includes(id) ? selectedChanges.value.filter(item => item !== id) : [...selectedChanges.value, id] }
async function saveChanges() {
  if (!activeAnalysis.value) return
  try { activeAnalysis.value = await request(`/api/analyses/${activeAnalysis.value.id}/changes`, { method: 'PUT', body: JSON.stringify({ accepted_change_ids: selectedChanges.value }) }); flash('修改确认已保存') }
  catch (error: any) { flash(error.message, 'error') }
}
async function download(kind: 'docx' | 'pdf') {
  if (!activeAnalysis.value) return
  await saveChanges(); const response = await fetch(`${apiBase}/api/analyses/${activeAnalysis.value.id}/export.${kind}`, { headers: headers.value })
  if (!response.ok) return flash('导出失败，请重试', 'error')
  const blob = await response.blob(); const url = URL.createObjectURL(blob); const anchor = document.createElement('a'); anchor.href = url; anchor.download = `OfferLens-${activeAnalysis.value.job_title}.${kind}`; anchor.click(); URL.revokeObjectURL(url)
}
function loadAnalysis(item: Analysis) { activeAnalysis.value = item; selectedChanges.value = item.accepted_change_ids || []; activeTab.value = 'analyze' }
onMounted(async () => { if (!token.value) return; try { user.value = await request('/api/auth/me'); await loadWorkspace() } catch { logout() } })
</script>

<template>
  <div v-if="!user" class="auth-shell">
    <div class="auth-panel"><div class="brand-mark">OL</div><div class="eyebrow">OFFERLENS / 求职工作台</div><h1>先看清岗位，再决定改哪里。</h1><p class="auth-intro">上传简历，放入目标岗位 JD，得到一份有依据、可审核的匹配报告。</p><form class="auth-form" @submit.prevent="submitAuth"><label v-if="authMode === 'register'">姓名<input v-model="authForm.name" required placeholder="你的称呼" /></label><label>邮箱<input v-model="authForm.email" type="email" required placeholder="name@example.com" /></label><label>密码<input v-model="authForm.password" type="password" minlength="8" required placeholder="至少 8 位" /></label><p v-if="authError" class="form-error">{{ authError }}</p><button class="primary-button full" type="submit">{{ authMode === 'login' ? '登录 OfferLens' : '创建账号' }} <ArrowRight :size="17" /></button></form><button class="text-button" @click="authMode = authMode === 'login' ? 'register' : 'login'">{{ authMode === 'login' ? '还没有账号？创建一个' : '已有账号？直接登录' }}</button></div>
    <div class="auth-side"><div class="side-kicker"><ShieldCheck :size="16" /> 可审核的简历优化</div><h2>把岗位要求，变成你的证据。</h2><p>每项建议都保留原文、优化结果和修改理由。教育经历与证书始终保持原样。</p><div class="mini-proof"><span>01</span><div><strong>匹配分析</strong><small>看清技能、经历和关键词覆盖</small></div></div><div class="mini-proof"><span>02</span><div><strong>人工确认</strong><small>只导出你确认真实的修改</small></div></div><div class="mini-proof"><span>03</span><div><strong>标准导出</strong><small>生成适合 ATS 阅读的 DOCX / PDF</small></div></div></div>
  </div>

  <div v-else class="app-shell">
    <aside class="sidebar"><div class="sidebar-brand"><span class="brand-mark small">OL</span><span>OfferLens</span></div><p class="sidebar-caption">岗位匹配分析</p><nav class="section-nav"><button :class="['nav-item', { active: activeTab === 'resumes' }]" @click="activeTab = 'resumes'"><FileText :size="18" /><span>简历管理</span><small>上传与查看</small></button><button :class="['nav-item', { active: activeTab === 'analyze' }]" @click="activeTab = 'analyze'"><ClipboardCheck :size="18" /><span>岗位分析</span><small>填写 JD 并分析</small></button><button :class="['nav-item', { active: activeTab === 'records' }]" @click="activeTab = 'records'"><History :size="18" /><span>分析记录</span><small>报告与简历</small></button></nav><div class="sidebar-bottom"><div class="model-status"><span :class="['status-dot', { on: aiConfigured }]" /><span>{{ aiConfigured ? '千问已连接' : '规则评分模式' }}</span></div><button class="nav-item logout-item" @click="logout"><LogOut :size="18" /><span>退出登录</span></button></div></aside>
    <main class="main-content"><header class="topbar"><div><p class="eyebrow">{{ activeTab === 'resumes' ? 'RESUME LIBRARY' : activeTab === 'analyze' ? 'JOB REVIEW' : 'RECORDS' }}</p><h1>{{ activeTab === 'resumes' ? '简历管理' : activeTab === 'analyze' ? '岗位分析' : '分析记录' }}</h1></div><div class="topbar-user"><span class="avatar">{{ user.name.slice(0, 1) }}</span><span>{{ user.name }}</span></div></header><div v-if="successMessage" class="toast success"><CheckCircle2 :size="17" /> {{ successMessage }}</div><div v-if="errorMessage" class="toast error"><AlertTriangle :size="17" /> {{ errorMessage }}</div>

      <template v-if="activeTab === 'resumes'"><section class="section-intro"><div><h2>你的简历文件</h2><p>上传后系统会提取经历、技能和基础信息，供后续岗位分析使用。</p></div><label class="primary-button upload-action"><UploadCloud :size="16" /> {{ uploading ? '解析中...' : '上传简历' }}<input type="file" accept=".pdf,.docx,.txt" @change="uploadResume" /></label></section><section class="resume-layout"><article class="panel resume-upload-panel"><div class="upload-box"><UploadCloud :size="32" /><strong>拖入或选择简历文件</strong><span>支持 PDF、DOCX、TXT，单个文件最大 10MB</span><label class="secondary-button">选择文件<input type="file" accept=".pdf,.docx,.txt" @change="uploadResume" /></label></div></article><article class="panel resume-inspect"><div class="panel-title"><div><span class="step-label">CURRENT FILE</span><h2>{{ activeResume ? activeResume.filename : '尚未选择简历' }}</h2></div><CheckCircle2 v-if="activeResume" class="check-icon" :size="20" /></div><div v-if="activeResume" class="inspect-grid"><div><small>解析字符</small><strong>{{ activeResume.parsed_data.text_length }}</strong></div><div><small>识别技能</small><strong>{{ activeResume.parsed_data.skills?.length || 0 }}</strong></div><div><small>上传时间</small><strong>{{ new Date(activeResume.created_at).toLocaleDateString('zh-CN') }}</strong></div></div><p v-if="activeResume" class="inspect-note">教育经历和证书将在优化过程中保持原样。你可以在岗位分析页选择这份简历。</p><div v-else class="empty-inline">还没有简历，请先上传一份。</div></article></section><section class="panel resume-table"><div class="panel-title"><div><span class="step-label">FILES</span><h2>已上传简历</h2></div><span class="count-label">{{ resumes.length }} 份</span></div><div v-if="!resumes.length" class="empty-inline">暂无文件记录</div><div v-for="resume in resumes" :key="resume.id" :class="['file-row', { selected: activeResume?.id === resume.id }]" @click="resumes = [resume, ...resumes.filter(r => r.id !== resume.id)]"><div class="file-icon"><FileText :size="19" /></div><div><strong>{{ resume.filename }}</strong><small>{{ resume.parsed_data.text_length }} 字 · {{ new Date(resume.created_at).toLocaleString('zh-CN') }}</small></div><ArrowRight :size="17" /></div></section></template>

      <template v-else-if="activeTab === 'analyze'"><section class="section-intro"><div><h2>把岗位要求放在简历旁边</h2><p>先选一份简历，再粘贴目标岗位 JD。分析结果会保存在记录中。</p></div><button class="secondary-button" @click="activeTab = 'resumes'"><FileText :size="16" /> 管理简历</button></section><section class="analysis-form-grid"><article class="panel selected-resume-card"><div class="panel-title"><div><span class="step-label">RESUME</span><h2>当前简历</h2></div><FileText class="panel-icon" :size="21" /></div><div v-if="activeResume" class="resume-selected"><div class="file-icon"><FileText :size="22" /></div><div class="file-meta"><strong>{{ activeResume.filename }}</strong><span>{{ activeResume.parsed_data.text_length }} 字 · 已解析</span></div><CheckCircle2 :size="18" class="check-icon" /></div><button class="text-button" @click="activeTab = 'resumes'">更换简历 <ArrowRight :size="14" /></button></article><article class="panel jd-panel"><div class="panel-title"><div><span class="step-label">JOB DESCRIPTION</span><h2>岗位 JD</h2></div><ClipboardCheck :size="21" class="panel-icon" /></div><div class="field-row"><label>岗位名称<input v-model="form.jobTitle" placeholder="例如：Python 后端实习生" /></label><label>公司（可选）<input v-model="form.company" placeholder="例如：某某科技" /></label></div><label class="jd-label">岗位描述<textarea v-model="form.jdText" rows="9" placeholder="粘贴岗位职责、任职要求和技术栈..."></textarea></label><div class="jd-footer"><span>{{ form.jdText.length }} / 30000</span><button class="primary-button" :disabled="loading" @click="runAnalysis">{{ loading ? '分析中...' : '开始分析' }} <ArrowRight :size="17" /></button></div></article></section><section v-if="activeAnalysis" class="results-section"><div class="results-header"><div><span class="step-label">REPORT</span><h2>匹配报告</h2><p>{{ activeAnalysis.job_title }}<span v-if="activeAnalysis.company"> · {{ activeAnalysis.company }}</span> · {{ activeAnalysis.model_used === 'rule-engine' ? '规则分析' : '千问分析' }}</p></div><div class="export-actions"><button class="secondary-button" @click="download('docx')"><Download :size="16" /> DOCX</button><button class="secondary-button" @click="download('pdf')"><Download :size="16" /> PDF</button></div></div><div class="result-grid"><article class="panel score-panel"><div class="score-number">{{ activeAnalysis.score }}<small>/100</small></div><strong>综合匹配度</strong><p>{{ activeAnalysis.evaluation.summary }}</p><div class="breakdown"><div v-for="item in activeAnalysis.evaluation.breakdown" :key="item.key" class="breakdown-row"><div><span>{{ item.label }}</span><b>{{ item.score }}</b></div><div class="progress"><i :style="{ width: `${item.score}%` }" /></div></div></div></article><article class="panel insight-panel"><div class="insight-block"><h3><CheckCircle2 :size="17" /> 已匹配</h3><div class="tag-list"><span v-for="item in activeAnalysis.evaluation.matched_skills" :key="item" class="tag positive">{{ item }}</span><span v-if="!activeAnalysis.evaluation.matched_skills?.length" class="muted">暂未识别到明确匹配项</span></div></div><div class="insight-block"><h3><AlertTriangle :size="17" /> 待补强</h3><div class="tag-list"><span v-for="item in activeAnalysis.evaluation.missing_skills" :key="item" class="tag warning">{{ item }}</span><span v-if="!activeAnalysis.evaluation.missing_skills?.length" class="muted">没有明显缺口</span></div></div><div class="risk-note"><strong>面试准备</strong><span>{{ (activeAnalysis.evaluation.interview_focus || []).join('、') || '围绕已有项目准备可量化成果。' }}</span></div></article></div><article class="panel changes-panel"><div class="changes-header"><div><h3><ListChecks :size="18" /> 优化建议</h3><p>只选择你确认真实的修改，教育经历和证书不会被改写。</p></div><button class="primary-button" :disabled="!activeAnalysis.optimization.changes?.length" @click="saveChanges"><Check :size="16" /> 保存 {{ selectedChanges.length }} 项</button></div><div v-if="!activeAnalysis.optimization.changes?.length" class="no-changes">当前没有需要确认的修改。</div><div v-for="change in activeAnalysis.optimization.changes" :key="change.id" :class="['change-row', { chosen: selectedChanges.includes(change.id) }]" @click="toggleChange(change.id)"><div :class="['change-check', { selected: selectedChanges.includes(change.id) }]"> <Check v-if="selectedChanges.includes(change.id)" :size="14" /></div><div class="change-content"><div class="change-meta"><span>{{ change.section }}</span><em v-if="change.requires_confirmation">需要确认</em></div><div class="diff-columns"><div><small>原文</small><p>{{ change.original }}</p></div><ArrowRight :size="17" /><div><small>建议</small><p>{{ change.optimized }}</p></div></div><div class="change-reason"><ShieldCheck :size="14" /> {{ change.reason }} · {{ change.fact_basis }}</div></div></div></article></section><section v-else class="empty-state"><div class="empty-illustration"><ClipboardCheck :size="42" /></div><h2>填写一个目标岗位开始分析</h2><p>分析报告会在完成后出现在这里，并同步到分析记录。</p></section></template>

      <template v-else><section class="section-intro"><div><h2>分析记录</h2><p>这里保存每次岗位分析报告和你上传过的简历。</p></div><button class="secondary-button" @click="activeTab = 'resumes'"><FileText :size="16" /> 查看简历</button></section><section class="records-grid"><article class="panel"><div class="panel-title"><div><span class="step-label">ANALYSIS REPORTS</span><h2>岗位分析</h2></div><span class="count-label">{{ analyses.length }} 条</span></div><div v-if="!analyses.length" class="empty-inline">还没有分析记录。</div><button v-for="item in analyses" :key="item.id" class="history-row" @click="loadAnalysis(item)"><div class="history-score">{{ item.score }}</div><div class="history-main"><strong>{{ item.job_title }}</strong><span>{{ item.company || '未填写公司' }} · {{ new Date(item.created_at).toLocaleDateString('zh-CN') }}</span></div><ArrowRight :size="18" /></button></article><article class="panel"><div class="panel-title"><div><span class="step-label">RESUME FILES</span><h2>已上传简历</h2></div><span class="count-label">{{ resumes.length }} 份</span></div><div v-if="!resumes.length" class="empty-inline">还没有上传简历。</div><div v-for="resume in resumes" :key="resume.id" class="file-row"><div class="file-icon"><FileText :size="19" /></div><div><strong>{{ resume.filename }}</strong><small>{{ new Date(resume.created_at).toLocaleDateString('zh-CN') }}</small></div></div></article></section></template>
    </main>
  </div>
</template>
