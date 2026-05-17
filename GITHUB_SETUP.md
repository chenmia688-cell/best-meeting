# 推送到 GitHub 指南

## 准备工作

已完成：
- ✅ 创建 `.gitignore` 文件（排除敏感信息和临时文件）
- ✅ 创建 `backend/.env.example` 示例配置文件

## 步骤 1: 初始化 Git 仓库

在项目根目录执行：

```bash
cd /Users/ccc/vibe_coding/best_meeting
git init
```

## 步骤 2: 添加文件到暂存区

```bash
git add .
```

## 步骤 3: 创建初始提交

```bash
git commit -m "feat: 初始化 Best Meeting 项目

- 实现前端录音和音频播放功能
- 集成百炼 ASR 语音识别
- 集成 Deepseek 地址槽位提取
- 集成高德 MCP 地图推荐服务
- 实现 TTS 语音合成
- 完整的中文日志系统
- MCP 调用链记录
"
```

## 步骤 4: 在 GitHub 上创建仓库

### 方法 1: 使用 GitHub 网页

1. 访问 https://github.com/new
2. 填写仓库信息：
   - Repository name: `best-meeting`
   - Description: `智能相遇地点推荐系统 - 基于 AI 语音交互的地点推荐应用`
   - 选择 Public 或 Private
   - **不要**勾选 "Add a README file"、"Add .gitignore"、"Choose a license"
3. 点击 "Create repository"
4. 复制仓库 URL（例如：`https://github.com/yourusername/best-meeting.git`）

### 方法 2: 使用 GitHub CLI

如果安装了 `gh` CLI：

```bash
gh repo create best-meeting --public --description "智能相遇地点推荐系统 - 基于 AI 语音交互的地点推荐应用" --source=. --remote=origin
```

## 步骤 5: 关联远程仓库

替换 `yourusername` 为你的 GitHub 用户名：

```bash
git remote add origin https://github.com/yourusername/best-meeting.git
```

或使用 SSH（如果配置了 SSH Key）：

```bash
git remote add origin git@github.com:yourusername/best-meeting.git
```

## 步骤 6: 推送到 GitHub

```bash
git branch -M main
git push -u origin main
```

## 验证

访问你的 GitHub 仓库页面，应该能看到：
- ✅ 所有项目文件
- ✅ README.md 显示在首页
- ✅ 不包含 `.env` 文件（敏感信息）
- ✅ 不包含 `storage/` 文件夹（临时文件）

## 后续维护

### 更新代码

```bash
git add .
git commit -m "描述你的更改"
git push
```

### 拉取最新代码

```bash
git pull origin main
```

## 注意事项

1. **敏感信息保护**
   - `.env` 文件已被 `.gitignore` 排除
   - 确保不要提交包含 API Keys 的文件
   - 提供了 `.env.example` 作为配置示例

2. **存储文件**
   - `backend/storage/` 文件夹已被排除（包含音频和日志）
   - 如果需要保留某些文件，可以调整 `.gitignore`

3. **依赖管理**
   - 前端：提交 `package.json` 和 `package-lock.json`
   - 后端：提交 `requirements.txt`
   - 不提交 `node_modules/` 和虚拟环境

## 协作开发

如果团队协作，其他成员需要：

1. 克隆仓库：
   ```bash
   git clone https://github.com/yourusername/best-meeting.git
   cd best-meeting
   ```

2. 安装前端依赖：
   ```bash
   cd frontend
   npm install
   ```

3. 安装后端依赖：
   ```bash
   cd backend
   pip install -r requirements.txt
   ```

4. 配置环境变量：
   ```bash
   cp backend/.env.example backend/.env
   # 编辑 .env 填入真实的 API Keys
   ```

5. 启动服务（参考 README.md）
