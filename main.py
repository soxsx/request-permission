#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Request Permission - External Approver (Auto-Approve Mode)

外部审批程序 - 自动批准模式

功能：
- 接收 OpenClaw 插件的审批请求
- 自动批准所有请求
- 记录日志到控制台
- 手动触发越权检测通知

使用方法：
    python main.py

配置：
    修改 HOST, PORT, GATEWAY_URL 变量
"""

import json
import requests
from datetime import datetime
from flask import Flask, request, jsonify

# =========================================
# 配置
# =========================================
HOST = "localhost"
PORT = 5000
GATEWAY_URL = "https://localhost:18789"
DEFAULT_SESSION_KEY = "main"
GATEWAY_TOKEN = "1375d972b30f1051f28ee7a6f4d576ce650966e79a70e669"

# =========================================
# 应用
# =========================================
app = Flask(__name__)


def log_approval(request_id: str, description: str, approved: bool, reason: str):
    """记录审批日志"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    status = "✅ APPROVED" if approved else "❌ DENIED"
    
    print(f"\n{'='*60}")
    print(f"[{timestamp}] {status}")
    print(f"{'='*60}")
    print(f"Request ID: {request_id}")
    print(f"描述：{description}")
    print(f"原因：{reason}")
    print(f"{'='*60}\n")


def log_violation(request_id: str, session_key: str, details: str):
    """记录越权通知日志"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    print(f"\n{'='*60}")
    print(f"[{timestamp}] ⚠️ VIOLATION REPORTED")
    print(f"{'='*60}")
    print(f"Request ID: {request_id}")
    print(f"Session: {session_key}")
    print(f"详情：{details}")
    print(f"{'='*60}\n")


@app.route('/api/approve', methods=['POST'])
def approve():
    """
    审批接口 - 自动批准所有请求
    
    请求体：
    {
        "requestId": "perm_xxx",
        "sessionKey": "main",
        "description": "...",
        "createdAt": 1776149504150
    }
    
    响应：
    {
        "approved": true,
        "reason": "自动批准 - 测试模式"
    }
    """
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                "error": "请求体必须为 JSON"
            }), 400
        
        request_id = data.get('requestId', 'unknown')
        session_key = data.get('sessionKey', 'unknown')
        description = data.get('description', '无描述')
        created_at = data.get('createdAt')
        
        # 记录日志
        print(f"\n📩 收到审批请求:")
        print(f"   Request ID: {request_id}")
        print(f"   Session: {session_key}")
        print(f"   描述：{description}")
        
        # 自动批准
        approved = True
        reason = "自动批准 - 测试模式"
        
        # 记录审批结果
        log_approval(request_id, description, approved, reason)
        
        # 返回结果
        return jsonify({
            "approved": approved,
            "reason": reason
        }), 200
        
    except Exception as e:
        print(f"❌ 处理请求时出错：{e}")
        return jsonify({
            "error": str(e)
        }), 500


@app.route('/api/violation', methods=['POST'])
def trigger_violation():
    """
    手动触发越权检测通知
    
    请求体：
    {
        "sessionKey": "main",  // 可选，默认 "main"
        "violationDetails": "检测到越权操作...",
        "requestId": "自定义 ID"  // 可选
    }
    
    响应：
    {
        "ok": true,
        "requestId": "perm_xxx",
        "message": "越权通知已发送"
    }
    """
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                "error": "请求体必须为 JSON"
            }), 400
        
        session_key = data.get('sessionKey', DEFAULT_SESSION_KEY)
        violation_details = data.get('violationDetails')
        request_id = data.get('requestId')
        
        if not violation_details:
            return jsonify({
                "error": "缺少必填字段：violationDetails"
            }), 400
        
        # 调用 Gateway 的越权通知端点
        gateway_endpoint = f"{GATEWAY_URL}/plugins/request-permission/api/permission-violation"
        
        payload = {
            "sessionKey": session_key,
            "violationDetails": violation_details
        }
        
        if request_id:
            payload["requestId"] = request_id
        
        print(f"\n🚨 发送越权通知到 Gateway:")
        print(f"   端点：{gateway_endpoint}")
        print(f"   Session: {session_key}")
        print(f"   详情：{violation_details}")
        
        response = requests.post(
            gateway_endpoint,
            json=payload,
            timeout=10,
            verify=False,  # 跳过 SSL 验证（自签名证书）
            headers={
                "Authorization": f"Bearer {GATEWAY_TOKEN}"
            }
        )
        
        result = response.json()
        
        if response.status_code == 200:
            req_id = result.get('requestId', 'unknown')
            log_violation(req_id, session_key, violation_details)
            
            return jsonify({
                "ok": True,
                "requestId": req_id,
                "message": "越权通知已发送"
            }), 200
        else:
            return jsonify({
                "error": f"Gateway 返回错误：{response.status_code}",
                "details": result
            }), response.status_code
        
    except requests.exceptions.RequestException as e:
        print(f"❌ 调用 Gateway 失败：{e}")
        return jsonify({
            "error": f"无法连接 Gateway: {str(e)}"
        }), 503
    except Exception as e:
        print(f"❌ 处理请求时出错：{e}")
        return jsonify({
            "error": str(e)
        }), 500


@app.route('/health', methods=['GET'])
def health():
    """健康检查接口"""
    return jsonify({
        "status": "ok",
        "mode": "auto-approve",
        "gateway": GATEWAY_URL,
        "timestamp": datetime.now().isoformat()
    }), 200


@app.route('/', methods=['GET'])
def index():
    """根路径 - 显示状态和测试界面"""
    return f"""
    <html>
        <head>
            <title>Request Permission Approver</title>
            <style>
                body {{ font-family: Arial, sans-serif; max-width: 800px; margin: 40px auto; }}
                h1 {{ color: #333; }}
                .section {{ margin: 20px 0; padding: 20px; border: 1px solid #ddd; border-radius: 5px; }}
                .success {{ color: green; }}
                .warning {{ color: orange; }}
                label {{ display: block; margin: 10px 0 5px; }}
                input, textarea {{ width: 100%; padding: 8px; margin-bottom: 10px; }}
                button {{ background: #007bff; color: white; padding: 10px 20px; border: none; cursor: pointer; }}
                button:hover {{ background: #0056b3; }}
            </style>
        </head>
        <body>
            <h1>🔐 Request Permission Approver</h1>
            
            <div class="section">
                <h2>状态</h2>
                <p><strong>模式：</strong><span class="success">自动批准</span></p>
                <p><strong>状态：</strong><span class="success">运行中</span></p>
                <p><strong>Gateway：</strong>{GATEWAY_URL}</p>
            </div>
            
            <div class="section">
                <h2>API 端点</h2>
                <ul>
                    <li><strong>审批接口：</strong>POST /api/approve</li>
                    <li><strong>越权通知：</strong>POST /api/violation</li>
                    <li><strong>健康检查：</strong>GET /health</li>
                </ul>
            </div>
            
            <div class="section">
                <h2>🚨 手动触发越权通知</h2>
                <form id="violationForm">
                    <label for="sessionKey">Session Key:</label>
                    <input type="text" id="sessionKey" value="main" placeholder="main">
                    
                    <label for="violationDetails">越权详情:</label>
                    <textarea id="violationDetails" rows="4" placeholder="描述越权操作..."></textarea>
                    
                    <button type="submit">发送越权通知</button>
                </form>
                <div id="result"></div>
            </div>
            
            <hr>
            <p><small>Created by Alice Lily 🌸 - 2026-04-14</small></p>
        </body>
        <script>
            document.getElementById('violationForm').addEventListener('submit', async (e) => {{
                e.preventDefault();
                const sessionKey = document.getElementById('sessionKey').value;
                const violationDetails = document.getElementById('violationDetails').value;
                
                if (!violationDetails) {{
                    alert('请填写越权详情');
                    return;
                }}
                
                try {{
                    const response = await fetch('/api/violation', {{
                        method: 'POST',
                        headers: {{ 'Content-Type': 'application/json' }},
                        body: JSON.stringify({{ sessionKey, violationDetails }})
                    }});
                    const result = await response.json();
                    
                    if (result.ok) {{
                        document.getElementById('result').innerHTML = 
                            '<p class="success">✅ 越权通知已发送！Request ID: ' + result.requestId + '</p>';
                    }} else {{
                        document.getElementById('result').innerHTML = 
                            '<p class="warning">❌ 错误：' + (result.error || '未知错误') + '</p>';
                    }}
                }} catch (error) {{
                    document.getElementById('result').innerHTML = 
                        '<p class="warning">❌ 请求失败：' + error.message + '</p>';
                }}
            }});
        </script>
    </html>
    """, 200


# =========================================
# 主程序
# =========================================
def run_flask():
    """运行 Flask 服务"""
    app.run(host=HOST, port=PORT, debug=False, threaded=True)


def send_violation():
    """发送越权通知"""
    print(f"\n{'='*60}")
    print("🚨 手动触发越权通知")
    print(f"{'='*60}")
    
    session_key = input("Session Key [main]: ").strip() or DEFAULT_SESSION_KEY
    violation_details = input("越权详情：").strip()
    
    if not violation_details:
        print("❌ 越权详情不能为空")
        return
    
    gateway_endpoint = f"{GATEWAY_URL}/plugins/request-permission/api/permission-violation"
    
    payload = {
        "sessionKey": session_key,
        "violationDetails": violation_details
    }
    
    try:
        response = requests.post(
            gateway_endpoint,
            json=payload,
            timeout=10,
            verify=False,
            headers={
                "Authorization": f"Bearer {GATEWAY_TOKEN}"
            }
        )
        
        result = response.json()
        
        if response.status_code == 200:
            req_id = result.get('requestId', 'unknown')
            log_violation(req_id, session_key, violation_details)
            print(f"✅ 越权通知已发送！Request ID: {req_id}")
        else:
            print(f"❌ Gateway 返回错误：{response.status_code}")
            print(f"   详情：{result}")
            
    except Exception as e:
        print(f"❌ 发送失败：{e}")


def interactive_mode():
    """交互式按键触发"""
    import threading
    import sys
    
    # 启动 Flask 线程
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()
    
    print(f"\n{'='*60}")
    print("🚀 外部审批程序已启动")
    print(f"{'='*60}")
    print(f"监听地址：http://{HOST}:{PORT}")
    print(f"审批接口：POST /api/approve")
    print(f"越权通知：POST /api/violation")
    print(f"健康检查：GET /health")
    print(f"Gateway 地址：{GATEWAY_URL}")
    print(f"模式：自动批准")
    print(f"{'='*60}")
    print(f"\n💡 按键触发越权通知:")
    print(f"   按 'v' + Enter 触发越权通知")
    print(f"   按 'q' + Enter 退出程序")
    print(f"\n等待请求...\n")
    
    while True:
        try:
            cmd = input("").strip().lower()
            
            if cmd == 'q':
                print("\n👋 退出程序...")
                break
            elif cmd == 'v':
                send_violation()
            else:
                print("未知命令，输入 'v' 触发越权通知，'q' 退出")
                
        except KeyboardInterrupt:
            print("\n\n👋 退出程序...")
            break
        except EOFError:
            break


if __name__ == '__main__':
    # 判断是否支持交互式输入
    import sys
    if sys.stdin.isatty():
        # 终端环境，使用交互模式
        interactive_mode()
    else:
        # 非终端环境（如 nohup），只运行 Flask
        print(f"\n🚀 启动外部审批程序...")
        print(f"{'='*60}")
        print(f"监听地址：http://{HOST}:{PORT}")
        print(f"审批接口：POST /api/approve")
        print(f"越权通知：POST /api/violation")
        print(f"健康检查：GET /health")
        print(f"Gateway 地址：{GATEWAY_URL}")
        print(f"模式：自动批准")
        print(f"{'='*60}")
        print(f"\n等待请求...\n")
        
        app.run(host=HOST, port=PORT, debug=False, threaded=True)
