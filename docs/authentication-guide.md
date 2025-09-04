# Universal Query API 认证使用指南

本指南详细说明Universal Query API的认证机制、权限管理和最佳实践。

## 📋 目录

1. [认证概述](#认证概述)
2. [API密钥管理](#API密钥管理)
3. [权限系统](#权限系统)
4. [使用示例](#使用示例)
5. [安全最佳实践](#安全最佳实践)
6. [故障排除](#故障排除)

---

## 认证概述

Universal Query API使用**API密钥认证**机制，确保只有授权用户才能访问API资源。

### 🔐 认证方式

- **认证类型**: API密钥 (API Key)
- **传递方式**: HTTP请求头
- **头部名称**: `X-API-Key`
- **格式**: `X-API-Key: your-api-key-here`

### 🌐 认证范围

| 端点类型 | 认证要求 | 备注 |
|---------|---------|------|
| 公开端点 | 无需认证 | `/health`, `/version`, `/docs` |
| 查询端点 | 需要认证 | `/api/v1/query`, `/api/v1/stats` |
| 配置端点 | 需要认证 | `/api/v1/config/*` |
| 管理端点 | 需要认证 | `/api/v1/auth/*` |

---

## API密钥管理

### 🔑 密钥格式

API密钥采用以下格式：
```
uqa_{environment}_{timestamp}{random_string}
```

**示例:**
- 开发环境: `uqa_dev_1642951234567abcdef1234567890abcdef`
- 生产环境: `uqa_prod_1642951234567fedcba0987654321fedcba`

### 📝 密钥属性

每个API密钥包含以下属性：

| 属性 | 说明 | 示例 |
|-----|------|------|
| key_id | 密钥唯一标识 | `ak_1642951234567_dev` |
| name | 密钥名称 | `development-key` |
| permissions | 权限列表 | `["QUERY_READ", "QUERY_EXECUTE"]` |
| status | 密钥状态 | `active`, `expired`, `revoked` |
| expires_at | 过期时间 | `2024-02-22T10:30:00Z` |
| created_at | 创建时间 | `2024-01-23T10:30:00Z` |
| last_used_at | 最后使用时间 | `2024-01-23T15:45:00Z` |
| usage_count | 使用次数 | `156` |

### 🆕 创建API密钥

**管理员权限要求**: 需要 `ADMIN` 权限

```http
POST /api/v1/auth/keys
Content-Type: application/json
X-API-Key: admin-api-key-here

{
  "name": "production-app-key",
  "permissions": ["QUERY_READ", "QUERY_EXECUTE"],
  "expires_in_days": 90,
  "description": "生产应用使用的API密钥"
}
```

**响应示例:**
```json
{
  "request_id": "req_auth_789",
  "key_id": "ak_1642951234567_prod",
  "api_key": "uqa_prod_1642951234567abcdef1234567890abcdef",
  "name": "production-app-key",
  "permissions": ["QUERY_READ", "QUERY_EXECUTE"],
  "expires_at": "2024-04-22T10:30:00Z",
  "created_at": "2024-01-23T10:30:00Z",
  "description": "生产应用使用的API密钥",
  "status": "active"
}
```

### 📋 列出API密钥

```http
GET /api/v1/auth/keys
X-API-Key: admin-api-key-here
```

**查询参数:**
- `status`: 过滤状态 (`active`, `expired`, `revoked`)
- `limit`: 限制返回数量 (默认100)
- `offset`: 分页偏移量 (默认0)

### 🗑️ 撤销API密钥

```http
DELETE /api/v1/auth/keys/{key_id}
X-API-Key: admin-api-key-here
```

### 🔄 更新API密钥

```http
PATCH /api/v1/auth/keys/{key_id}
Content-Type: application/json
X-API-Key: admin-api-key-here

{
  "name": "updated-key-name",
  "permissions": ["QUERY_READ"],
  "description": "更新后的描述"
}
```

---

## 权限系统

### 🎯 权限类型

| 权限 | 说明 | 适用端点 |
|------|------|----------|
| `QUERY_READ` | 查询读取权限 | `/api/v1/query` (dryRun, validate) |
| `QUERY_EXECUTE` | 查询执行权限 | `/api/v1/query` (execute模式) |
| `CONFIG_READ` | 配置读取权限 | `/api/v1/stats`, `/api/v1/config/*` |
| `CONFIG_WRITE` | 配置写入权限 | 配置修改端点 |
| `ADMIN` | 管理员权限 | `/api/v1/auth/*`, 所有管理功能 |

### 🔐 权限层级

```
ADMIN (超级管理员)
├── CONFIG_WRITE (配置管理员)
│   └── CONFIG_READ (配置查看者)
├── QUERY_EXECUTE (查询执行者)
│   └── QUERY_READ (查询构建者)
```

### 📊 权限检查

API会根据端点要求检查权限：

1. **最小权限原则**: 每个端点只要求必需的最小权限
2. **累进权限**: 高级权限包含低级权限的所有能力
3. **明确拒绝**: 权限不足时返回403 Forbidden错误

---

## 使用示例

### 1. 基础查询 (QUERY_READ权限)

```bash
# DryRun模式查询
curl -X POST "https://api.example.com/api/v1/query" \
     -H "Content-Type: application/json" \
     -H "X-API-Key: uqa_dev_1642951234567abcdef" \
     -d '{
       "query": {
         "select": {"fields": [{"field": "id"}, {"field": "name"}]},
         "from_clause": {"source": {"table": "users"}}
       },
       "mode": "dryRun",
       "target_dialect": "mysql"
     }'
```

### 2. 查询验证 (QUERY_READ权限)

```bash
# Validate模式验证
curl -X POST "https://api.example.com/api/v1/query" \
     -H "Content-Type: application/json" \
     -H "X-API-Key: uqa_dev_1642951234567abcdef" \
     -d '{
       "query": {
         "select": {"fields": [{"field": "*"}]},
         "from_clause": {"source": {"table": "products"}}
       },
       "mode": "validate",
       "target_dialect": "postgresql"
     }'
```

### 3. 获取统计信息 (CONFIG_READ权限)

```bash
# 服务统计
curl -X GET "https://api.example.com/api/v1/stats" \
     -H "X-API-Key: uqa_prod_1642951234567fedcba"
```

### 4. 管理API密钥 (ADMIN权限)

```bash
# 创建新密钥
curl -X POST "https://api.example.com/api/v1/auth/keys" \
     -H "Content-Type: application/json" \
     -H "X-API-Key: uqa_admin_1642951234567admin" \
     -d '{
       "name": "mobile-app-key",
       "permissions": ["QUERY_READ"],
       "expires_in_days": 30,
       "description": "移动应用API密钥"
     }'
```

---

## 安全最佳实践

### 🔒 密钥安全

1. **安全存储**
   - 使用环境变量存储API密钥
   - 避免在代码中硬编码密钥
   - 使用密钥管理服务 (如AWS Secrets Manager)

2. **定期轮换**
   - 建议每30-90天轮换一次API密钥
   - 在密钥过期前提前生成新密钥
   - 逐步迁移到新密钥

3. **最小权限原则**
   - 只分配必要的最小权限
   - 避免使用过于宽泛的权限
   - 定期审查权限分配

### 🌐 网络安全

1. **HTTPS传输**
   - 始终使用HTTPS传输API密钥
   - 避免在不安全的网络中传输密钥

2. **IP限制**
   - 在防火墙层面限制API访问IP
   - 使用VPN或专用网络

3. **速率限制**
   - 实施API调用速率限制
   - 防止暴力破解攻击

### 📝 审计和监控

1. **访问日志**
   - 记录所有API访问日志
   - 包含请求ID、密钥ID、IP地址、时间戳

2. **异常监控**
   - 监控异常的API使用模式
   - 设置权限错误告警

3. **定期审查**
   - 定期审查API密钥使用情况
   - 清理未使用或过期的密钥

---

## 故障排除

### ❌ 常见错误

#### 1. 401 Unauthorized - 认证失败

**错误示例:**
```json
{
  "request_id": "req_error_001",
  "status": "error",
  "error": {
    "code": "UNAUTHORIZED",
    "message": "无效的API密钥",
    "details": {
      "authentication_type": "api_key",
      "header": "X-API-Key"
    }
  }
}
```

**可能原因:**
- API密钥格式错误
- API密钥已过期
- API密钥已被撤销
- 未提供X-API-Key请求头

**解决方案:**
1. 检查API密钥格式是否正确
2. 验证API密钥是否仍然有效
3. 确认请求头名称为`X-API-Key`
4. 联系管理员获取新的API密钥

#### 2. 403 Forbidden - 权限不足

**错误示例:**
```json
{
  "request_id": "req_error_002",
  "status": "error",
  "error": {
    "code": "FORBIDDEN",
    "message": "Execute模式需要QUERY_EXECUTE权限",
    "details": {
      "required_permission": "QUERY_EXECUTE",
      "user_permissions": ["QUERY_READ"]
    }
  }
}
```

**解决方案:**
1. 检查当前API密钥的权限
2. 联系管理员升级权限
3. 使用具有足够权限的API密钥

#### 3. 429 Too Many Requests - 速率限制

**错误示例:**
```json
{
  "request_id": "req_error_003",
  "status": "error",
  "error": {
    "code": "TOO_MANY_REQUESTS",
    "message": "API调用频率超限",
    "details": {
      "limit": "100 requests per minute",
      "reset_time": "2024-01-23T10:31:00Z"
    }
  }
}
```

**解决方案:**
1. 减少API调用频率
2. 实施客户端速率限制
3. 使用缓存减少重复请求
4. 联系管理员调整速率限制

### 🔧 调试工具

#### 1. 密钥信息查询

```bash
# 查询密钥详情
curl -X GET "https://api.example.com/api/v1/auth/keys/ak_1642951234567_dev" \
     -H "X-API-Key: admin-api-key-here"
```

#### 2. 权限测试

```bash
# 测试权限
curl -X GET "https://api.example.com/api/v1/auth/test" \
     -H "X-API-Key: your-api-key-here"
```

#### 3. 健康检查

```bash
# 无需认证的健康检查
curl -X GET "https://api.example.com/api/v1/health"
```

### 📞 技术支持

如果遇到认证相关问题，请联系技术支持：

- **邮箱**: support@universalqueryapi.com
- **文档**: [https://docs.universalqueryapi.com](https://docs.universalqueryapi.com)
- **GitHub Issue**: [https://github.com/universalqueryapi/api/issues](https://github.com/universalqueryapi/api/issues)

提供以下信息以便快速解决问题：
1. 请求ID (request_id)
2. 错误时间和时区
3. 使用的API密钥ID (不要提供完整密钥)
4. 完整的错误响应
5. 请求的端点和方法

---

## 📚 相关文档

- [API快速入门指南](./quick-start.md)
- [API完整示例集合](./api-examples.md)
- [API变更日志](./changelog.md)
- [在线API文档](https://api.example.com/docs)