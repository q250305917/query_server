# API认证与授权指南

Universal Query API v2.0 提供了完整的API密钥认证和授权系统，确保只有经过授权的用户才能访问API资源。

## 目录

- [快速开始](#快速开始)
- [API密钥管理](#api密钥管理)
- [认证方式](#认证方式)
- [权限系统](#权限系统)
- [速率限制](#速率限制)
- [错误处理](#错误处理)
- [最佳实践](#最佳实践)
- [管理员功能](#管理员功能)
- [安全注意事项](#安全注意事项)

## 快速开始

### 1. 获取API密钥

首先需要联系管理员为您创建API密钥，或者通过管理员接口创建：

```bash
curl -X POST "http://localhost:8000/auth/keys" \
     -H "X-API-Key: YOUR_ADMIN_KEY" \
     -H "Content-Type: application/json" \
     -d '{
       "name": "My API Key",
       "description": "用于查询功能的API密钥",
       "permissions": ["query:read", "query:execute"],
       "expires_in_days": 365
     }'
```

响应示例：
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "name": "My API Key",
  "api_key": "uqapi_1234567890abcdef1234567890abcdef12345678",
  "key_prefix": "uqapi_123456",
  "status": "active",
  "created_at": "2024-01-23T10:00:00Z",
  "expires_at": "2025-01-23T10:00:00Z",
  "permissions": ["query:read", "query:execute"],
  "rate_limit": {
    "requests_per_minute": 60,
    "requests_per_hour": 1000,
    "requests_per_day": 10000
  }
}
```

⚠️ **重要**：API密钥只在创建时显示一次，请妥善保存！

### 2. 使用API密钥

有两种方式使用API密钥进行认证：

**方式1：X-API-Key 头部（推荐）**
```bash
curl -X POST "http://localhost:8000/api/v1/query" \
     -H "X-API-Key: uqapi_1234567890abcdef1234567890abcdef12345678" \
     -H "Content-Type: application/json" \
     -d '{
       "query": {
         "select": {"fields": [{"field": "id"}, {"field": "name"}]},
         "from_clause": {"source": {"table": "users"}}
       },
       "mode": "dryRun",
       "target_dialect": "mysql"
     }'
```

**方式2：Authorization Bearer 头部**
```bash
curl -X POST "http://localhost:8000/api/v1/query" \
     -H "Authorization: Bearer uqapi_1234567890abcdef1234567890abcdef12345678" \
     -H "Content-Type: application/json" \
     -d '{...}'
```

## API密钥管理

### 密钥格式

API密钥采用以下格式：
- 前缀：`uqapi_`（Universal Query API的缩写）
- 长度：约40-50个字符
- 字符集：Base64 URL安全字符（A-Z, a-z, 0-9, -, _）

示例：`uqapi_1234567890abcdef1234567890abcdef12345678`

### 密钥状态

API密钥有以下状态：

| 状态 | 描述 | 可以使用 |
|------|------|---------|
| `active` | 活跃状态 | ✅ |
| `expired` | 已过期 | ❌ |
| `revoked` | 已撤销 | ❌ |
| `suspended` | 已暂停 | ❌ |

### 查看密钥信息

```bash
# 查看当前密钥信息
curl -X GET "http://localhost:8000/auth/me" \
     -H "X-API-Key: YOUR_API_KEY"

# 查看密钥使用统计
curl -X GET "http://localhost:8000/auth/me/stats" \
     -H "X-API-Key: YOUR_API_KEY"
```

## 认证方式

### 支持的头部格式

1. **X-API-Key 头部**（推荐）
   ```
   X-API-Key: uqapi_your_key_here
   ```

2. **Authorization Bearer 头部**
   ```
   Authorization: Bearer uqapi_your_key_here
   ```

### 认证流程

1. 客户端在请求中包含API密钥
2. 服务器验证密钥格式和有效性
3. 检查密钥状态（未过期、未撤销）
4. 验证IP访问权限（如有限制）
5. 检查所需权限
6. 更新使用统计和速率限制

## 权限系统

### 权限类型

| 权限 | 描述 | 适用端点 |
|------|------|---------|
| `query:read` | 查询读取权限 | `/api/v1/query`（dryRun, validate） |
| `query:execute` | 查询执行权限 | `/api/v1/query`（execute模式） |
| `config:read` | 配置读取权限 | `/api/v1/stats`, `/api/v1/config/*` |
| `config:write` | 配置写入权限 | 配置修改接口 |
| `admin` | 管理员权限 | 所有管理功能 |

### 权限检查

不同的API端点需要不同的权限：

```bash
# 需要 query:read 权限
curl -X POST "http://localhost:8000/api/v1/query" \
     -H "X-API-Key: YOUR_KEY" \
     -d '{"mode": "dryRun", ...}'

# 需要 query:execute 权限
curl -X POST "http://localhost:8000/api/v1/query" \
     -H "X-API-Key: YOUR_KEY" \
     -d '{"mode": "execute", ...}'

# 需要 config:read 权限
curl -X GET "http://localhost:8000/api/v1/stats" \
     -H "X-API-Key: YOUR_KEY"

# 需要 admin 权限
curl -X GET "http://localhost:8000/auth/keys" \
     -H "X-API-Key: YOUR_ADMIN_KEY"
```

**注意**：`admin` 权限包含所有其他权限。

## 速率限制

每个API密钥都有独立的速率限制配置：

### 默认限制

- **每分钟**：60个请求
- **每小时**：1000个请求
- **每天**：10000个请求
- **突发限制**：10个请求

### 速率限制头部

服务器会在响应中包含速率限制信息：

```http
X-RateLimit-Limit-Minute: 60
X-RateLimit-Remaining-Minute: 45
X-RateLimit-Reset-Minute: 1640995200

X-RateLimit-Limit-Hour: 1000
X-RateLimit-Remaining-Hour: 850
X-RateLimit-Reset-Hour: 1640998800

X-RateLimit-Limit-Day: 10000
X-RateLimit-Remaining-Day: 8500
X-RateLimit-Reset-Day: 1641081600
```

### 超出限制

当超出速率限制时，服务器返回 `429 Too Many Requests`：

```json
{
  "error": "RATE_LIMIT_EXCEEDED",
  "message": "Rate limit exceeded. requests_per_minute: 61/60",
  "details": {
    "limit_type": "requests_per_minute",
    "limit_value": 60,
    "current_usage": 61,
    "reset_time": "2024-01-23T10:01:00Z"
  }
}
```

## 错误处理

### 常见认证错误

#### 1. 缺少API密钥
```json
{
  "error": "API_KEY_REQUIRED",
  "message": "Provide your API key in the X-API-Key header or Authorization header",
  "code": "API_KEY_REQUIRED"
}
```

#### 2. 无效的API密钥
```json
{
  "error": "INVALID_API_KEY",
  "message": "Invalid API key"
}
```

#### 3. 过期的API密钥
```json
{
  "error": "EXPIRED_API_KEY",
  "message": "API key has expired",
  "details": {
    "expires_at": "2024-01-22T10:00:00Z",
    "key_prefix": "uqapi_123456"
  }
}
```

#### 4. 已撤销的API密钥
```json
{
  "error": "REVOKED_API_KEY", 
  "message": "API key has been revoked",
  "details": {
    "key_prefix": "uqapi_123456"
  }
}
```

#### 5. 权限不足
```json
{
  "error": "INSUFFICIENT_PERMISSION",
  "message": "This operation requires 'query:execute' permission",
  "required_permission": "query:execute"
}
```

#### 6. IP地址被阻止
```json
{
  "error": "IP_ADDRESS_BLOCKED",
  "message": "Access denied from IP address: 192.168.1.100",
  "details": {
    "client_ip": "192.168.1.100"
  }
}
```

## 最佳实践

### 1. 密钥管理

- ✅ **安全存储**：将API密钥存储在环境变量或安全的配置文件中
- ✅ **定期轮换**：定期更换API密钥，特别是长期使用的密钥
- ✅ **最小权限**：只分配必要的权限
- ❌ **避免硬编码**：不要将API密钥直接写在代码中
- ❌ **避免日志记录**：不要在日志中记录完整的API密钥

### 2. 网络安全

- ✅ **使用HTTPS**：在生产环境中始终使用HTTPS传输
- ✅ **IP限制**：为敏感操作设置IP访问限制
- ✅ **网络隔离**：在可能的情况下使用VPN或私有网络

### 3. 错误处理

```python
import requests

def query_api(api_key, query_data):
    headers = {"X-API-Key": api_key}
    
    try:
        response = requests.post(
            "http://localhost:8000/api/v1/query",
            json=query_data,
            headers=headers,
            timeout=30
        )
        
        if response.status_code == 401:
            print("认证失败：请检查API密钥")
        elif response.status_code == 403:
            print("权限不足：请联系管理员分配必要权限")
        elif response.status_code == 429:
            print("速率限制：请稍后重试")
        elif response.status_code == 200:
            return response.json()
        else:
            print(f"请求失败：{response.status_code}")
            
    except requests.exceptions.Timeout:
        print("请求超时")
    except requests.exceptions.ConnectionError:
        print("连接失败")
```

### 4. 监控和日志

- 监控API密钥的使用情况
- 设置异常访问告警
- 定期审查密钥权限和使用统计

## 管理员功能

### 创建API密钥

```bash
curl -X POST "http://localhost:8000/auth/keys" \
     -H "X-API-Key: YOUR_ADMIN_KEY" \
     -H "Content-Type: application/json" \
     -d '{
       "name": "Production API Key",
       "description": "生产环境API密钥",
       "expires_in_days": 365,
       "permissions": ["query:read", "query:execute"],
       "allowed_ips": ["192.168.1.0/24", "10.0.0.100"],
       "rate_limit": {
         "requests_per_minute": 100,
         "requests_per_hour": 5000,
         "requests_per_day": 50000
       },
       "metadata": {
         "environment": "production",
         "team": "data-team"
       }
     }'
```

### 列出所有密钥

```bash
curl -X GET "http://localhost:8000/auth/keys" \
     -H "X-API-Key: YOUR_ADMIN_KEY"

# 按状态过滤
curl -X GET "http://localhost:8000/auth/keys?status_filter=active" \
     -H "X-API-Key: YOUR_ADMIN_KEY"
```

### 查看密钥详情

```bash
curl -X GET "http://localhost:8000/auth/keys/{key_id}" \
     -H "X-API-Key: YOUR_ADMIN_KEY"
```

### 撤销密钥

```bash
curl -X DELETE "http://localhost:8000/auth/keys/{key_id}" \
     -H "X-API-Key: YOUR_ADMIN_KEY"
```

### 查看使用统计

```bash
curl -X GET "http://localhost:8000/auth/keys/{key_id}/stats" \
     -H "X-API-Key: YOUR_ADMIN_KEY"
```

### 清理过期密钥

```bash
curl -X POST "http://localhost:8000/auth/cleanup" \
     -H "X-API-Key: YOUR_ADMIN_KEY"
```

### 系统健康检查

```bash
curl -X GET "http://localhost:8000/auth/health"
```

## 安全注意事项

### 1. API密钥保护

- **环境变量**：使用环境变量存储API密钥
  ```bash
  export QUERY_API_KEY="uqapi_your_key_here"
  ```

- **配置文件**：使用安全的配置文件（不要提交到版本控制）
  ```yaml
  # config.yaml
  api:
    key: "uqapi_your_key_here"
  ```

- **密钥管理服务**：使用AWS Secrets Manager、Azure Key Vault等服务

### 2. 网络安全

- 在生产环境中使用HTTPS
- 设置防火墙规则限制访问
- 使用VPN或私有网络连接

### 3. 监控和审计

- 启用访问日志记录
- 监控异常访问模式
- 定期审查API密钥使用情况
- 设置安全告警

### 4. 应急响应

- 建立密钥泄露应急流程
- 准备快速撤销和轮换程序
- 维护应急联系信息

## 故障排除

### 常见问题

1. **Q: API密钥不工作**
   - 检查密钥格式是否正确
   - 确认密钥状态是否为active
   - 验证权限是否足够

2. **Q: 收到IP访问拒绝错误**
   - 检查当前IP是否在允许列表中
   - 联系管理员更新IP限制

3. **Q: 速率限制过于严格**
   - 查看当前限制配置
   - 联系管理员调整限制

4. **Q: 权限不足**
   - 确认所需权限类型
   - 联系管理员分配权限

### 获取帮助

- 查看API文档：`http://localhost:8000/docs`
- 检查系统健康：`http://localhost:8000/auth/health`
- 联系技术支持：support@universalqueryapi.com

---

**版本**: v1.0.0  
**更新日期**: 2024-01-23  
**相关文档**: [API使用指南](api-usage-guide.md), [部署指南](deployment-guide.md)