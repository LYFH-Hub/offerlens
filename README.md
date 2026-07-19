# OfferLens

OfferLens 是一个中文简历与岗位 JD 匹配分析工具。上传简历、粘贴目标岗位描述后，系统会给出可解释的匹配评分、缺口和优化建议，并支持用户确认修改后导出标准 DOCX/PDF 简历。

## 产品边界

- 教育经历和证书始终保留原文。
- 公司、岗位、时间、项目和技能不允许模型凭空编造。
- 没有证据支撑的增强项会标记为“需要确认”，只有用户确认后才进入导出结果。
- 未配置千问 Key 时使用规则评分降级，配置后使用 Qwen 结构化评价与改写。

## 本地运行

```powershell
cd D:\Projects\OfferLens\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```

另开终端运行前端：

```powershell
cd D:\Projects\OfferLens\frontend
npm install
npm run dev
```

打开 <http://localhost:5173>。

## 配置千问

在 `backend/.env` 中填写百炼 DashScope 的兼容 API Key：

```env
QIANWEN_API_KEY=your-key
QIANWEN_MODEL=qwen-plus
```

不要把真实 Key 提交到 Git。

## Docker

在项目根目录创建 `.env`（可选）：

```env
QIANWEN_API_KEY=your-key
```

然后执行：

```powershell
docker compose up --build
```

前端地址为 <http://localhost:4173>，API 文档为 <http://localhost:8000/docs>。

