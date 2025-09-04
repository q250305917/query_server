"""
API认证相关的数据模型。

定义API密钥、认证上下文、权限等核心数据结构。
"""

import uuid
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Set, Any
from pydantic import BaseModel, Field, field_validator, model_validator


class APIKeyStatus(str, Enum):
    """API密钥状态枚举。"""
    ACTIVE = "active"       # 活跃状态，可以正常使用
    EXPIRED = "expired"     # 已过期，需要轮换
    REVOKED = "revoked"     # 已撤销，永久禁用
    SUSPENDED = "suspended" # 暂停使用，可以恢复


class Permission(str, Enum):
    """权限枚举。"""
    QUERY_READ = "query:read"         # 查询读取权限
    QUERY_EXECUTE = "query:execute"   # 查询执行权限
    CONFIG_READ = "config:read"       # 配置读取权限  
    CONFIG_WRITE = "config:write"     # 配置写入权限
    ADMIN = "admin"                   # 管理员权限


class RateLimitConfig(BaseModel):
    """速率限制配置模型。"""
    requests_per_minute: int = Field(default=60, ge=1, le=10000, description="每分钟请求限制")
    requests_per_hour: int = Field(default=1000, ge=1, le=100000, description="每小时请求限制")
    requests_per_day: int = Field(default=10000, ge=1, le=1000000, description="每日请求限制")
    burst_limit: int = Field(default=10, ge=1, le=100, description="突发请求限制")
    
    @model_validator(mode='after')
    def validate_limits(self):
        """验证速率限制配置的合理性。"""
        # 确保时间单位之间的限制是合理的
        if self.requests_per_hour < self.requests_per_minute:
            raise ValueError("每小时限制不能小于每分钟限制")
        if self.requests_per_day < self.requests_per_hour:
            raise ValueError("每日限制不能小于每小时限制")
            
        return self


class APIKey(BaseModel):
    """API密钥核心数据模型。"""
    
    # 基本标识信息
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="密钥唯一标识符")
    name: str = Field(..., min_length=1, max_length=100, description="密钥名称，便于管理")
    description: Optional[str] = Field(None, max_length=500, description="密钥用途描述")
    
    # 密钥本身（哈希存储）
    key_hash: str = Field(..., description="密钥哈希值，用于验证")
    key_prefix: str = Field(..., description="密钥前缀，用于日志和识别")
    
    # 状态和有效期
    status: APIKeyStatus = Field(default=APIKeyStatus.ACTIVE, description="密钥状态")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="创建时间")
    expires_at: Optional[datetime] = Field(None, description="过期时间，None表示永不过期")
    last_used_at: Optional[datetime] = Field(None, description="最后使用时间")
    
    # 权限和访问控制
    permissions: Set[Permission] = Field(default_factory=set, description="权限集合")
    allowed_ips: Optional[List[str]] = Field(None, description="允许的IP地址列表，None表示不限制")
    allowed_origins: Optional[List[str]] = Field(None, description="允许的来源域名列表")
    
    # 速率限制
    rate_limit: RateLimitConfig = Field(default_factory=RateLimitConfig, description="速率限制配置")
    
    # 使用统计
    usage_count: int = Field(default=0, ge=0, description="使用次数统计")
    last_ip: Optional[str] = Field(None, description="最后使用的IP地址")
    last_user_agent: Optional[str] = Field(None, description="最后使用的User-Agent")
    
    # 附加元数据
    metadata: Dict[str, Any] = Field(default_factory=dict, description="附加元数据")
    
    @field_validator('expires_at')
    @classmethod
    def validate_expiration(cls, v, info):
        """验证过期时间必须在未来。"""
        if v is not None and info.data and 'created_at' in info.data:
            created_at = info.data['created_at']
            if v <= created_at:
                raise ValueError("过期时间必须在创建时间之后")
        return v
    
    @field_validator('allowed_ips')
    @classmethod
    def validate_ip_addresses(cls, v):
        """验证IP地址格式。"""
        if v is not None:
            import ipaddress
            for ip in v:
                try:
                    ipaddress.ip_address(ip)
                except ValueError:
                    # 也可能是CIDR格式
                    try:
                        ipaddress.ip_network(ip, strict=False)
                    except ValueError:
                        raise ValueError(f"无效的IP地址或网络: {ip}")
        return v
    
    def is_expired(self) -> bool:
        """检查密钥是否已过期。"""
        if self.expires_at is None:
            return False
        return datetime.utcnow() >= self.expires_at
    
    def is_active(self) -> bool:
        """检查密钥是否可用。"""
        return self.status == APIKeyStatus.ACTIVE and not self.is_expired()
    
    def has_permission(self, permission: Permission) -> bool:
        """检查是否拥有指定权限。"""
        return permission in self.permissions or Permission.ADMIN in self.permissions
    
    def can_access_from_ip(self, ip: str) -> bool:
        """检查指定IP是否可以使用此密钥。"""
        if self.allowed_ips is None:
            return True
            
        import ipaddress
        try:
            client_ip = ipaddress.ip_address(ip)
            for allowed in self.allowed_ips:
                try:
                    # 尝试作为单个IP地址匹配
                    if ipaddress.ip_address(allowed) == client_ip:
                        return True
                except ValueError:
                    # 尝试作为网络段匹配
                    try:
                        if client_ip in ipaddress.ip_network(allowed, strict=False):
                            return True
                    except ValueError:
                        continue
            return False
        except ValueError:
            return False
    
    def update_usage(self, ip: str = None, user_agent: str = None):
        """更新使用统计信息。"""
        self.usage_count += 1
        self.last_used_at = datetime.utcnow()
        if ip:
            self.last_ip = ip
        if user_agent:
            self.last_user_agent = user_agent


class APIKeyCreate(BaseModel):
    """创建API密钥的请求模型。"""
    name: str = Field(..., min_length=1, max_length=100, description="密钥名称")
    description: Optional[str] = Field(None, max_length=500, description="密钥描述")
    expires_in_days: Optional[int] = Field(None, ge=1, le=3650, description="有效期天数，None表示永不过期")
    permissions: Set[Permission] = Field(default_factory=lambda: {Permission.QUERY_READ}, description="权限集合")
    allowed_ips: Optional[List[str]] = Field(None, description="允许的IP地址")
    allowed_origins: Optional[List[str]] = Field(None, description="允许的来源域名")
    rate_limit: Optional[RateLimitConfig] = Field(None, description="自定义速率限制")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="附加元数据")


class APIKeyResponse(BaseModel):
    """API密钥响应模型（用于API返回）。"""
    id: str
    name: str
    description: Optional[str]
    key_prefix: str
    status: APIKeyStatus
    created_at: datetime
    expires_at: Optional[datetime]
    last_used_at: Optional[datetime]
    permissions: Set[Permission]
    allowed_ips: Optional[List[str]]
    allowed_origins: Optional[List[str]]
    rate_limit: RateLimitConfig
    usage_count: int
    last_ip: Optional[str]
    metadata: Dict[str, Any]
    
    # 不返回敏感信息
    # key_hash, last_user_agent 等敏感字段不包含在响应中


class APIKeyCreateResponse(APIKeyResponse):
    """创建API密钥后的响应模型，包含原始密钥。"""
    api_key: str = Field(..., description="原始API密钥，只在创建时返回一次")
    
    class Config:
        schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "name": "Production API Key",
                "description": "用于生产环境的API访问",
                "api_key": "uqapi_1234567890abcdef1234567890abcdef12345678",
                "key_prefix": "uqapi_123456",
                "status": "active",
                "created_at": "2024-01-23T10:00:00Z",
                "expires_at": "2025-01-23T10:00:00Z",
                "permissions": ["query:read", "query:execute"],
                "rate_limit": {
                    "requests_per_minute": 100,
                    "requests_per_hour": 1000,
                    "requests_per_day": 10000,
                    "burst_limit": 20
                },
                "usage_count": 0,
                "metadata": {"environment": "production"}
            }
        }


class AuthContext(BaseModel):
    """认证上下文模型，包含当前请求的认证信息。"""
    api_key_id: str = Field(..., description="API密钥ID")
    permissions: Set[Permission] = Field(..., description="权限集合")
    client_ip: str = Field(..., description="客户端IP地址")
    user_agent: Optional[str] = Field(None, description="客户端User-Agent")
    rate_limit: RateLimitConfig = Field(..., description="速率限制配置")
    authenticated_at: datetime = Field(default_factory=datetime.utcnow, description="认证时间")
    
    def has_permission(self, permission: Permission) -> bool:
        """检查是否拥有指定权限。"""
        return permission in self.permissions or Permission.ADMIN in self.permissions


class UsageStats(BaseModel):
    """API使用统计模型。"""
    api_key_id: str
    total_requests: int = Field(default=0, description="总请求数")
    successful_requests: int = Field(default=0, description="成功请求数")
    failed_requests: int = Field(default=0, description="失败请求数")
    last_request_at: Optional[datetime] = Field(None, description="最后请求时间")
    
    # 时间段统计
    requests_today: int = Field(default=0, description="今日请求数")
    requests_this_hour: int = Field(default=0, description="本小时请求数") 
    requests_this_minute: int = Field(default=0, description="本分钟请求数")
    
    # 错误统计
    auth_failures: int = Field(default=0, description="认证失败次数")
    rate_limit_hits: int = Field(default=0, description="速率限制触发次数")
    
    def success_rate(self) -> float:
        """计算成功率。"""
        if self.total_requests == 0:
            return 0.0
        return self.successful_requests / self.total_requests * 100