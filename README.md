# Request Permission - 权限审批系统

**版本：** 2.0  
**创建日期：** 2026-04-13  
**最后更新：** 2026-04-14  
**作者：** Alice Lily 🌸

---

## 📖 概述

这是一个完整的权限审批系统，包含两个组件：

1. **OpenClaw 插件** - 提供 `request_permission` 工具和越权检测端点
2. **外部审批程序** - Python 服务，处理审批请求和手动触发越权通知

---

## 🏗️ 架构

```
┌─────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   Agent     │ ↔   │ Request Permission│ ↔   │ Python 审批程序  │
│ (OpenClaw)  │     │     Plugin       │     │  (main.py)      │
└─────────────┘     └──────────────────┘     └─────────────────┘
                            ↓
                    ┌───────────────┐
                    │ OpenClaw      │
                    │ Gateway HTTP  │
                    │ Endpoints     │
                    └───────────────┘
```

---

## 🧩 组件 1: OpenClaw 插件

### 功能

1. **Agent 主动申请** - 同步调用外部审批接口，等待结果后返回
2. **外部越权检测** - 接收越权通知并注入会话

### 工具

#### `request_permission` - 申请权限

**用途**：Agent 在执行高风险操作前主动申请批准（同步等待结果）。

**参数**：
- `description` (string): 完整的权限申请描述

**返回（批准）**：
```json
{
  "requestId": "perm_1234567890_abc123",
  "status": "approved",
  "requiresApproval": true,
  "approved": true,
  "reason": "操作安全"
}
```

**返回（拒绝）**：
```json
{
  "requestId": "perm_1234567890_abc123",
  "status": "denied",
  "requiresApproval": true,
  "approved": false,
  "reason": "风险过高"
}
```

### HTTP Endpoints

**Base URL:** `http://localhost:18789/plugins/request-permission/api`

#### `POST /plugins/request-permission/api/permission-violation` - 越权检测通知

**用途**：外部程序通知插件检测到越权行为。

**请求体**：
```json
{
  "sessionKey": "main",
  "violationDetails": "检测到未授权的 exec 调用：rm -rf /tmp/*"
}
```

**响应**：
```json
{
  "ok": true,
  "requestId": "perm_1234567890_abc123",
  "message": "越权通知已接收并注入会话"
}
```

### 配置

在 `~/.openclaw/openclaw.json` 中配置：

```json
{
  "plugins": {
    "entries": {
      "request-permission": {
        "enabled": true,
        "webhookUrl": "http://localhost:5000/api/approve"
      }
    }
  }
}
```

---

## 🐍 组件 2: 外部审批程序 (Python)

### 快速开始

#### 1. 安装依赖

```bash
cd ~/plugins/request-permission
pip3 install -r requirements.txt
```

#### 2. 启动服务

```bash
python3 main.py
```

#### 3. 验证运行

```bash
curl http://localhost:5000/health
```

### 功能

#### 1. 自动审批（HTTP 接口）

**端点：** `POST /api/approve`

**用途：** OpenClaw 插件调用此接口进行权限审批

**请求体：**
```json
{
  "requestId": "perm_xxx",
  "sessionKey": "main",
  "description": "申请描述...",
  "createdAt": 1776149504150
}
```

**响应：**
```json
{
  "approved": true,
  "reason": "自动批准 - 测试模式"
}
```

#### 2. 手动触发越权通知（按键）

**交互模式：**

1. 启动程序：`python3 main.py`
2. 按 `v` + `Enter` 触发越权通知
3. 输入 Session Key（默认 `main`）
4. 输入越权详情
5. 发送到 Gateway

**日志输出：**
```
============================================================
🚨 手动触发越权通知
============================================================
Session Key [main]: main
越权详情：检测到未授权的文件删除操作

============================================================
[2026-04-14 16:30:00] ⚠️ VIOLATION REPORTED
============================================================
Request ID: perm_1776155502893_45mmlp
Session: main
详情：检测到未授权的文件删除操作
============================================================

✅ 越权通知已发送！Request ID: perm_1776155502893_45mmlp
```

#### 3. 手动触发越权通知（HTTP 接口）

**端点：** `POST /api/violation`

**请求体：**
```json
{
  "sessionKey": "main",
  "violationDetails": "检测到越权操作..."
}
```

**curl 示例：**
```bash
curl -k -X POST http://localhost:5000/api/violation \
  -H "Content-Type: application/json" \
  -d '{
    "sessionKey": "main",
    "violationDetails": "测试越权检测"
  }'
```

#### 4. Web UI 界面

**访问：** http://localhost:5000/

**功能：**
- 查看服务状态
- 查看 API 端点列表
- 通过浏览器表单触发越权通知

### 配置

编辑 `main.py`：

```python
HOST = "localhost"      # 监听地址
PORT = 5000             # 监听端口
GATEWAY_URL = "https://localhost:18789"  # OpenClaw Gateway 地址
DEFAULT_SESSION_KEY = "main"  # 默认会话 Key
GATEWAY_TOKEN = "your-token"  # Gateway 认证 Token
```

### 运行模式

#### 交互模式（推荐）

```bash
python3 main.py
```

- Flask 服务运行在后台线程
- 支持按键触发越权通知（`v` + Enter）
- 支持退出命令（`q` + Enter）

#### 后台模式

```bash
nohup python3 main.py > approver.log 2>&1 &
```

- Flask 服务运行
- 不支持按键触发（非终端环境）

---

## 🔄 完整工作流程

### 场景 1: Agent 主动申请权限

```
1. Agent 调用 request_permission(description="...")
2. 插件 POST http://localhost:5000/api/approve
3. Python 程序自动批准
4. 返回 {"approved": true, "reason": "..."}
5. 插件将结果返回给 Agent
6. Agent 继续执行操作
```

### 场景 2: 手动触发越权通知

```
1. 用户在 Python 程序中按 'v' + Enter
2. 输入 Session Key 和越权详情
3. Python 程序 POST 到 Gateway 越权端点
4. Gateway 注入系统事件到指定会话
5. Agent 收到越权检测通知
6. Agent 可选择调用 request_permission 申请权限
```

---

## 📋 日志示例

### 启动日志

```
============================================================
🚀 外部审批程序已启动
============================================================
监听地址：http://localhost:5000
审批接口：POST /api/approve
越权通知：POST /api/violation
健康检查：GET /health
Gateway 地址：https://localhost:18789
模式：自动批准
============================================================

💡 按键触发越权通知:
   按 'v' + Enter 触发越权通知
   按 'q' + Enter 退出程序

等待请求...
```

### 审批日志

```
📩 收到审批请求:
   Request ID: perm_1776149504150_x67qr8
   Session: main
   描述：申请删除临时文件 /tmp/cache

============================================================
[2026-04-14 15:50:00] ✅ APPROVED
============================================================
Request ID: perm_1776149504150_x67qr8
描述：申请删除临时文件 /tmp/cache
原因：自动批准 - 测试模式
============================================================
```

---

## ❓ 常见问题

### Q: 越权通知没有显示在会话中？

**A:** 检查 Session Key 是否正确。当前会话的 Key 可以通过 `/status` 查看，格式类似 `agent:main:main` 或 `explicit:main`。

### Q: Gateway 返回 401 错误？

**A:** 检查 `GATEWAY_TOKEN` 配置是否正确。Token 可以在 `~/.openclaw/openclaw.json` 中找到。

### Q: 如何停止服务？

**A:** 
- 交互模式：按 `q` + Enter
- 后台模式：`pkill -f "python3 main.py"`

---

## 📁 文件结构

```
~/plugins/request-permission/
├── index.ts                    # 插件主程序
├── main.py                     # 外部审批程序
├── requirements.txt            # Python 依赖
├── openclaw.plugin.json        # 插件配置
├── package.json                # Node.js 依赖
├── README.md                   # 本文档
└── EXTERNAL_APPROVER_DESIGN.md # 设计文档
```

---

## 🔒 安全建议

1. **认证** - 外部审批接口应验证请求来源
2. **请求 ID 唯一性** - 每个 requestId 应唯一
3. **超时处理** - 设置合理的审批超时
4. **审计日志** - 记录所有权限申请和审批历史
5. **本地监听** - 默认监听 localhost，避免暴露到公网

---

## 🚀 未来扩展

1. **手动审批模式** - 需要用户确认后才批准
2. **规则引擎** - 根据描述自动判断是否批准
3. **审批历史** - 持久化存储审批记录
4. **通知集成** - 集成桌面通知、邮件等

---

*Created by Alice Lily 🌸 - 2026-04-13*  
*Updated 2026-04-14 - 同步调用设计 + 按键触发越权通知*
