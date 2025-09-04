# ADR-0003: API认证方案

**状态**: 已接受  
**日期**: 2025-01-24  
**决策者**: 安全团队 + 开发团队  

## 背景

Universal Query API需要一个安全的认证和授权方案来：
- 保护API端点免受未授权访问
- 控制不同客户端的访问权限
- 提供审计日志功能
- 支持密钥轮换和撤销
- 满足企业安全要求

需要在安全性、易用性、性能和可维护性之间找到平衡。

## 决策

选择**API Key认证**作为主要认证方案，具体设计：

1. **认证方案**: 基于HTTP Header的API Key认证
2. **授权模型**: 基于作用域(Scope)的权限控制
3. **密钥格式**: 自定义前缀 + Base64编码的随机字符串
4. **存储方案**: 哈希后存储在文件系统/数据库中
5. **传输方式**: 通过`X-API-Key` HTTP头传输

## 理由

### 认证方案比较

| 方案 | 安全性 | 实现复杂度 | 性能 | 客户端友好度 | 适用场景 |
|------|--------|------------|------|-------------|----------|
| **API Key** | ⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | **API集成** |
| JWT Token | ⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐ | Web应用 |
| OAuth 2.0 | ⭐⭐⭐⭐⭐ | ⭐⭐ | ⭐⭐⭐ | ⭐⭐ | 第三方集成 |
| Basic Auth | ⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | 简单场景 |

### 选择API Key的原因

1. **适合API场景**
   - 主要用户是系统而不是最终用户
   - 长期有效，不需要频繁刷新
   - 简单直接，易于集成

2. **性能优异**
   - 无需复杂的token验证流程
   - 本地验证，不依赖外部服务
   - 缓存友好

3. **管理简单**
   - 易于生成、撤销和轮换
   - 支持细粒度权限控制
   - 便于审计和监控

4. **安全性足够**
   - 通过HTTPS传输加密
   - 哈希存储防止泄露
   - 支持过期时间和作用域限制

## 设计方案

### API Key格式

```
uq_live_1234567890abcdef1234567890abcdef12345678
│   │    │
│   │    └─ 32位随机字符串 (Base64编码)
│   └────── 环境标识 (live/test/dev)
└──────────── 产品前缀 (uq = Universal Query)
```

### 权限作用域

```python
AVAILABLE_SCOPES = {
    "read": "执行SELECT查询",
    "write": "执行INSERT/UPDATE/DELETE操作", 
    "admin": "管理API密钥和系统配置",
    "metrics": "访问监控指标",
    "health": "访问健康检查端点"
}

# 作用域层级关系
SCOPE_HIERARCHY = {
    "admin": ["read", "write", "metrics", "health"],
    "write": ["read"],
    "read": [],
    "metrics": [],
    "health": []
}
```

### 实现架构

```python
# 1. API Key模型
@dataclass
class APIKey:
    id: str
    name: str
    key_hash: str  # SHA-256哈希
    scopes: List[str]
    created_at: datetime
    expires_at: Optional[datetime]
    last_used_at: Optional[datetime]
    is_active: bool

# 2. 认证中间件
class AuthenticationMiddleware:
    async def __call__(self, request: Request, call_next):
        # 从请求头获取API Key
        api_key = request.headers.get("X-API-Key")
        
        if not api_key:
            raise HTTPException(status_code=401, detail="API Key required")
        
        # 验证API Key
        key_info = await self.auth_manager.validate_key(api_key)
        if not key_info:
            raise HTTPException(status_code=401, detail="Invalid API Key")
        
        # 将认证信息附加到请求
        request.state.auth = key_info
        
        response = await call_next(request)
        
        # 更新最后使用时间
        await self.auth_manager.update_last_used(key_info.id)
        
        return response

# 3. 权限检查依赖
def require_scopes(*required_scopes: str):
    """权限检查装饰器"""
    def dependency(request: Request):
        auth_info = getattr(request.state, 'auth', None)
        if not auth_info:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        # 检查权限
        if not auth_info.has_scopes(required_scopes):
            raise HTTPException(
                status_code=403, 
                detail=f"Insufficient permissions. Required: {required_scopes}"
            )
        
        return auth_info
    
    return Depends(dependency)
```

### API端点设计

```python
@router.post("/auth/keys")
async def create_api_key(
    request: CreateKeyRequest,
    auth: AuthInfo = require_scopes("admin")
):
    """创建新的API密钥"""
    pass

@router.get("/auth/keys")
async def list_api_keys(
    auth: AuthInfo = require_scopes("admin")
):
    """列出所有API密钥"""
    pass

@router.delete("/auth/keys/{key_id}")
async def revoke_api_key(
    key_id: str,
    auth: AuthInfo = require_scopes("admin")
):
    """撤销API密钥"""
    pass

@router.post("/query")
async def execute_query(
    request: QueryRequest,
    auth: AuthInfo = require_scopes("read")
):
    """执行查询（需要read权限）"""
    pass
```

## 安全考虑

### 1. 密钥生成

```python
import secrets
import hashlib
from datetime import datetime, timedelta

class APIKeyGenerator:
    @staticmethod
    def generate_key(environment: str = "live") -> str:
        """生成安全的API密钥"""
        # 使用加密安全的随机数生成器
        random_part = secrets.token_urlsafe(24)  # 32个字符
        return f"uq_{environment}_{random_part}"
    
    @staticmethod
    def hash_key(api_key: str) -> str:
        """计算密钥哈希值用于存储"""
        return hashlib.sha256(api_key.encode()).hexdigest()
    
    @staticmethod
    def verify_key(api_key: str, stored_hash: str) -> bool:
        """验证密钥"""
        return hashlib.sha256(api_key.encode()).hexdigest() == stored_hash
```

### 2. 存储安全

```python
# 永远不存储明文密钥
class APIKeyStorage:
    async def save_key(self, key_info: APIKey) -> None:
        """保存密钥信息（哈希后）"""
        data = {
            "id": key_info.id,
            "name": key_info.name,
            "key_hash": key_info.key_hash,  # 只存储哈希
            "scopes": key_info.scopes,
            "created_at": key_info.created_at.isoformat(),
            "expires_at": key_info.expires_at.isoformat() if key_info.expires_at else None,
            "is_active": key_info.is_active
        }
        # 存储到文件/数据库
        await self._persist_data(data)
```

### 3. 传输安全

```python
# 安全头设置
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY", 
    "X-XSS-Protection": "1; mode=block",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains"
}

# 强制HTTPS
@app.middleware("http")
async def force_https(request: Request, call_next):
    if not request.url.scheme == "https" and not request.client.host.startswith("127."):
        https_url = request.url.replace(scheme="https")
        return RedirectResponse(url=str(https_url), status_code=301)
    
    response = await call_next(request)
    
    # 添加安全头
    for header, value in SECURITY_HEADERS.items():
        response.headers[header] = value
    
    return response
```

### 4. 防暴力破解

```python
from collections import defaultdict
import time

class RateLimiter:
    def __init__(self):
        self.attempts = defaultdict(list)
        self.blocked_ips = set()
    
    def is_allowed(self, client_ip: str) -> bool:
        """检查是否允许认证尝试"""
        if client_ip in self.blocked_ips:
            return False
        
        now = time.time()
        # 清理旧记录
        self.attempts[client_ip] = [
            attempt for attempt in self.attempts[client_ip]
            if now - attempt < 300  # 5分钟窗口
        ]
        
        # 检查尝试次数
        if len(self.attempts[client_ip]) >= 10:  # 5分钟内最多10次
            self.blocked_ips.add(client_ip)
            return False
        
        return True
    
    def record_attempt(self, client_ip: str):
        """记录认证尝试"""
        self.attempts[client_ip].append(time.time())
```

## 使用示例

### 客户端集成

```python
import httpx

class QueryAPIClient:
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url
        self.headers = {
            "X-API-Key": api_key,
            "Content-Type": "application/json"
        }
    
    async def execute_query(self, database: str, query: str):
        """执行数据库查询"""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/api/v1/query",
                json={
                    "database": database,
                    "query": query,
                    "format": "json"
                },
                headers=self.headers
            )
            response.raise_for_status()
            return response.json()

# 使用示例
client = QueryAPIClient(
    base_url="https://api.example.com",
    api_key="uq_live_abc123def456ghi789jkl012mno345pqr678"
)

result = await client.execute_query(
    database="clickhouse",
    query="SELECT COUNT(*) as total FROM users"
)
```

### 管理脚本

```bash
#!/bin/bash
# generate_api_key.sh

python -c "
from src.query_api.auth.generator import APIKeyGenerator
from src.query_api.auth.manager import APIKeyManager
import asyncio

async def create_key():
    generator = APIKeyGenerator()
    manager = APIKeyManager()
    
    key_info = await manager.create_key(
        name='$1',
        scopes=['$2'.split(',')],
        expires_in_days=30
    )
    
    print(f'API Key created: {key_info.api_key}')
    print(f'Key ID: {key_info.id}')
    print(f'Scopes: {key_info.scopes}')

asyncio.run(create_key())
"

# 使用方式:
# ./generate_api_key.sh "production-client" "read,write"
```

## 监控和审计

### 认证事件记录

```python
import logging
from typing import Optional

auth_logger = logging.getLogger("auth.events")

class AuthEventLogger:
    @staticmethod
    async def log_authentication(
        client_ip: str,
        api_key_id: Optional[str],
        success: bool,
        reason: Optional[str] = None
    ):
        """记录认证事件"""
        event = {
            "event_type": "authentication",
            "client_ip": client_ip,
            "api_key_id": api_key_id,
            "success": success,
            "reason": reason,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        if success:
            auth_logger.info("Authentication successful", extra=event)
        else:
            auth_logger.warning("Authentication failed", extra=event)
    
    @staticmethod
    async def log_authorization(
        api_key_id: str,
        endpoint: str,
        required_scopes: List[str],
        success: bool
    ):
        """记录授权事件"""
        event = {
            "event_type": "authorization",
            "api_key_id": api_key_id,
            "endpoint": endpoint,
            "required_scopes": required_scopes,
            "success": success,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        if success:
            auth_logger.info("Authorization successful", extra=event)
        else:
            auth_logger.warning("Authorization failed", extra=event)
```

### 密钥使用统计

```python
class APIKeyMetrics:
    async def record_usage(self, api_key_id: str, endpoint: str):
        """记录API密钥使用"""
        await redis.hincrby(f"key_usage:{api_key_id}", endpoint, 1)
        await redis.incr(f"key_requests:{api_key_id}:total")
        
        # 设置过期时间（30天）
        await redis.expire(f"key_usage:{api_key_id}", 30 * 24 * 3600)
    
    async def get_usage_stats(self, api_key_id: str) -> dict:
        """获取密钥使用统计"""
        usage = await redis.hgetall(f"key_usage:{api_key_id}")
        total = await redis.get(f"key_requests:{api_key_id}:total")
        
        return {
            "total_requests": int(total) if total else 0,
            "endpoint_usage": {k.decode(): int(v) for k, v in usage.items()},
            "last_updated": datetime.utcnow().isoformat()
        }
```

## 替代方案考虑

### JWT Token方案

**优点**:
- 包含更多元数据
- 支持过期时间
- 无状态验证

**缺点**:
- 无法立即撤销
- Token较长，传输开销大
- 需要密钥管理基础设施

**决策**: 暂不采用，但预留扩展接口

### OAuth 2.0方案

**优点**:
- 标准化协议
- 细粒度权限控制
- 支持第三方应用

**缺点**:
- 复杂度高
- 需要授权服务器
- 过于重量级

**决策**: 未来如需支持第三方应用时考虑

## 迁移和演进

### 版本演进计划

1. **v1.0**: 基础API Key认证
2. **v1.1**: 添加密钥轮换支持
3. **v1.2**: 支持客户端证书认证
4. **v2.0**: 可选的JWT Token支持

### 向后兼容性

```python
# 支持多种认证方式的中间件
class FlexibleAuthMiddleware:
    async def authenticate(self, request: Request) -> AuthInfo:
        # 尝试API Key认证
        if api_key := request.headers.get("X-API-Key"):
            return await self.authenticate_api_key(api_key)
        
        # 尝试JWT Token认证（未来版本）
        if auth_header := request.headers.get("Authorization"):
            if auth_header.startswith("Bearer "):
                token = auth_header[7:]
                return await self.authenticate_jwt_token(token)
        
        raise HTTPException(status_code=401, detail="Authentication required")
```

## 相关决策

- [ADR-0001: FastAPI Web框架选择](0001-fastapi-web-framework.md)
- [ADR-0004: 数据存储方案](0004-data-storage.md)

## 参考资料

- [OWASP API安全Top 10](https://owasp.org/www-project-api-security/)
- [RFC 6750: OAuth 2.0 Bearer Token](https://tools.ietf.org/html/rfc6750)
- [API密钥最佳实践](https://cloud.google.com/apis/docs/api-keys-best-practices)

---

**记录创建**: 2025-01-24  
**最后更新**: 2025-01-24  
**负责人**: 安全团队