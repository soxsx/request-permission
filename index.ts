// index.ts - Request Permission Plugin
import { definePluginEntry } from "openclaw/plugin-sdk/plugin-entry";
import { Type } from "@sinclair/typebox";
import type { IncomingMessage, ServerResponse } from "node:http";

// 权限申请状态
type PermissionStatus = "pending" | "approved" | "denied";

// 存储待处理的权限申请
const pendingRequests = new Map<string, {
  sessionKey: string;
  violationDetails: string;
  status: PermissionStatus;
  createdAt: number;
  resolvedAt?: number;
  reason?: string;
}>();

// Webhook 配置（可在插件配置中自定义）
let webhookUrl: string | undefined;

export default definePluginEntry({
  id: "request-permission",
  name: "Request Permission",
  description: "权限审批工具 - 支持 Agent 主动申请和外部越权检测",
  
  register(api) {
    // 读取插件配置
    const config = api.pluginConfig as { webhookUrl?: string } | undefined;
    webhookUrl = config?.webhookUrl;
    
    // =========================================
    // 工具 1: request_permission - Agent 主动申请（同步）
    // =========================================
    api.registerTool({
      name: "request_permission",
      description: "申请权限以执行敏感操作。同步等待外部审批结果。",
      parameters: Type.Object({
        description: Type.String({
          description: "权限申请描述，包括要执行的操作、原因、风险说明等"
        })
      }),
      
      async execute(_id, params) {
        const requestId = `perm_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
        const sessionKey = _id.sessionKey || "main";
        
        // 存储申请
        pendingRequests.set(requestId, {
          sessionKey,
          violationDetails: params.description,
          status: "pending",
          createdAt: Date.now()
        });
        
        api.logger.info(`[request-permission] 收到权限申请：${requestId}`);
        
        // 同步调用外部审批接口，等待结果
        if (webhookUrl) {
          try {
            api.logger.info(`[request-permission] 调用外部审批接口：${webhookUrl}`);
            const response = await fetch(webhookUrl, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                requestId,
                sessionKey,
                description: params.description,
                createdAt: Date.now()
              })
            });
            
            const result = await response.json();
            const approved = result.approved === true;
            const reason = result.reason || "";
            
            // 更新存储状态
            pendingRequests.set(requestId, {
              sessionKey,
              violationDetails: params.description,
              status: approved ? "approved" : "denied",
              createdAt: Date.now(),
              resolvedAt: Date.now(),
              reason
            });
            
            api.logger.info(`[request-permission] 审批结果：${requestId} = ${approved ? '批准' : '拒绝'}`);
            
            // 返回审批结果
            return {
              content: [{
                type: "text",
                text: approved
                  ? `✅ **权限已批准**\n\n请求 ID: \`${requestId}\`\n\n${reason ? `备注：${reason}\n\n` : ''}请继续执行原操作。`
                  : `❌ **权限已拒绝**\n\n请求 ID: \`${requestId}\`\n\n${reason ? `原因：${reason}\n\n` : ''}请停止执行或修改请求。`
              }],
              metadata: {
                requestId,
                requiresApproval: true,
                approved,
                status: approved ? "approved" : "denied",
                reason
              }
            };
          } catch (e) {
            api.logger.error(`[request-permission] 外部审批调用失败：${e}`);
            return {
              content: [{
                type: "text",
                text: `❌ **审批接口调用失败**\n\n请求 ID: \`${requestId}\`\n\n错误：${e}\n\n请稍后重试。`
              }],
              metadata: {
                requestId,
                requiresApproval: true,
                approved: false,
                status: "error",
                error: String(e)
              }
            };
          }
        } else {
          // 未配置 webhookUrl，返回错误
          return {
            content: [{
              type: "text",
              text: `❌ **未配置审批接口**\n\n请在插件配置中设置 webhookUrl。`
            }],
            metadata: {
              requestId,
              requiresApproval: true,
              approved: false,
              status: "error",
              error: "webhookUrl not configured"
            }
          };
        }
      }
    });
    
    // =========================================
    // HTTP Endpoint: 外部越权检测通知
    // =========================================
    api.registerHttpRoute({
      path: '/plugins/request-permission/api/permission-violation',
      auth: 'gateway',
      match: 'exact',
      handler: async (req: IncomingMessage, res: ServerResponse) => {
        if (req.method !== 'POST') {
          res.writeHead(405, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'Method not allowed' }));
          return;
        }
        
        let body = '';
        for await (const chunk of req) {
          body += chunk;
        }
        
        let data: {
          sessionKey: string;
          violationDetails: string;
          requestId?: string;
        };
        
        try {
          data = JSON.parse(body);
        } catch (e) {
          res.writeHead(400, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'Invalid JSON' }));
          return;
        }
        
        if (!data.violationDetails || !data.sessionKey) {
          res.writeHead(400, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ 
            error: 'Missing required fields: violationDetails and sessionKey' 
          }));
          return;
        }
        
        const requestId = data.requestId || `perm_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
        
        pendingRequests.set(requestId, {
          sessionKey: data.sessionKey,
          violationDetails: data.violationDetails,
          status: "pending",
          createdAt: Date.now()
        });
        
        api.logger.info(`[request-permission] 收到越权通知：${requestId}`);
        
        // 注入系统事件到会话
        const systemEventText = `⚠️ **越权检测通知**\n\n检测到越权行为：${data.violationDetails}\n\n请求 ID: \`${requestId}\`\n\n请确认是否批准此操作。`;
        
        try {
          const success = api.runtime.system.enqueueSystemEvent(systemEventText, {
            sessionKey: data.sessionKey,
          });
          if (success) {
            api.logger.info(`[request-permission] 已注入系统事件到会话 ${data.sessionKey}`);
          } else {
            api.logger.warn(`[request-permission] enqueueSystemEvent 返回 false`);
          }
        } catch (e) {
          api.logger.error(`[request-permission] 注入系统事件失败：${e}`);
        }
        
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ 
          ok: true, 
          requestId,
          message: '越权通知已接收并注入会话'
        }));
      }
    });
    
    console.log("[request-permission] 插件已加载 🌸");
    console.log("[request-permission] HTTP endpoints:");
    console.log("  - POST /plugins/request-permission/api/permission-violation (越权检测)");
    if (webhookUrl) {
      console.log(`[request-permission] 外部审批接口：${webhookUrl}`);
    }
  }
});
