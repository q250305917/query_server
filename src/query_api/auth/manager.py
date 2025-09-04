"""
API密钥管理器模块。

提供API密钥的创建、存储、验证、更新、删除等管理功能。
"""

import asyncio
import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set
from pathlib import Path

try:
    import aiofiles
except ImportError:
    aiofiles = None

from .models import (
    APIKey, APIKeyCreate, APIKeyResponse, APIKeyCreateResponse,
    APIKeyStatus, Permission, UsageStats, RateLimitConfig
)
from .generator import APIKeyGenerator
from .exceptions import (
    APIKeyNotFoundError, DuplicateAPIKeyNameError, 
    APIKeyStorageError, InvalidAPIKeyError,
    ExpiredAPIKeyError, RevokedAPIKeyError
)


class APIKeyStorage:
    """API密钥存储抽象基类。"""
    
    async def save_key(self, api_key: APIKey) -> None:
        """保存API密钥。"""
        raise NotImplementedError
    
    async def get_key_by_id(self, key_id: str) -> Optional[APIKey]:
        """根据ID获取API密钥。"""
        raise NotImplementedError
    
    async def get_key_by_hash(self, key_hash: str) -> Optional[APIKey]:
        """根据哈希获取API密钥。"""
        raise NotImplementedError
    
    async def get_keys_by_name(self, name: str) -> List[APIKey]:
        """根据名称获取API密钥列表。"""
        raise NotImplementedError
    
    async def list_keys(self, status: Optional[APIKeyStatus] = None) -> List[APIKey]:
        """列出所有API密钥。"""
        raise NotImplementedError
    
    async def update_key(self, key_id: str, updates: Dict) -> None:
        """更新API密钥。"""
        raise NotImplementedError
    
    async def delete_key(self, key_id: str) -> None:
        """删除API密钥。"""
        raise NotImplementedError


class FileAPIKeyStorage(APIKeyStorage):
    """基于文件的API密钥存储实现。"""
    
    def __init__(self, storage_dir: str = "data/api_keys"):
        """
        初始化文件存储。
        
        Args:
            storage_dir: 存储目录路径
        """
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self._lock = asyncio.Lock()  # 文件操作锁
    
    def _get_key_file_path(self, key_id: str) -> Path:
        """获取密钥文件路径。"""
        return self.storage_dir / f"{key_id}.json"
    
    def _get_index_file_path(self) -> Path:
        """获取索引文件路径。"""
        return self.storage_dir / "index.json"
    
    async def _load_index(self) -> Dict:
        """加载索引文件。"""
        index_file = self._get_index_file_path()
        if not index_file.exists():
            return {"by_hash": {}, "by_name": {}}
        
        try:
            with open(index_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            raise APIKeyStorageError(f"Failed to load index: {e}")
    
    async def _save_index(self, index: Dict) -> None:
        """保存索引文件。"""
        try:
            index_file = self._get_index_file_path()
            with open(index_file, 'w', encoding='utf-8') as f:
                json.dump(index, f, indent=2, ensure_ascii=False)
        except Exception as e:
            raise APIKeyStorageError(f"Failed to save index: {e}")
    
    async def save_key(self, api_key: APIKey) -> None:
        """保存API密钥到文件。"""
        async with self._lock:
            await self._save_key_unlocked(api_key)
    
    async def _save_key_unlocked(self, api_key: APIKey) -> None:
        """内部方法：不获取锁直接保存密钥。"""
        try:
            # 保存密钥文件
            key_file = self._get_key_file_path(api_key.id)
            
            # 准备序列化数据
            data = api_key.dict()
            
            # 将权限集合转换为列表进行序列化
            if 'permissions' in data and isinstance(data['permissions'], set):
                data['permissions'] = [p.value if hasattr(p, 'value') else str(p) for p in data['permissions']]
            
            # 处理datetime字段
            for field in ['created_at', 'expires_at', 'last_used_at']:
                if data.get(field) and hasattr(data[field], 'isoformat'):
                    data[field] = data[field].isoformat()
            
            with open(key_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            # 更新索引
            index = await self._load_index()
            
            # 哈希索引
            index["by_hash"][api_key.key_hash] = api_key.id
            
            # 名称索引
            if api_key.name not in index["by_name"]:
                index["by_name"][api_key.name] = []
            if api_key.id not in index["by_name"][api_key.name]:
                index["by_name"][api_key.name].append(api_key.id)
            
            await self._save_index(index)
            
        except Exception as e:
            raise APIKeyStorageError(f"Failed to save API key: {e}")
    
    async def get_key_by_id(self, key_id: str) -> Optional[APIKey]:
        """根据ID获取API密钥。"""
        async with self._lock:  # 使用异步锁保护文件访问
            return await self._get_key_by_id_unlocked(key_id)
    
    async def _get_key_by_id_unlocked(self, key_id: str) -> Optional[APIKey]:
        """内部方法：不获取锁直接读取密钥。"""
        try:
            key_file = self._get_key_file_path(key_id)
            if not key_file.exists():
                return None
            
            with open(key_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 处理datetime字段
            for field in ['created_at', 'expires_at', 'last_used_at']:
                if data.get(field):
                    if isinstance(data[field], str):
                        data[field] = datetime.fromisoformat(data[field].replace('Z', '+00:00'))
            
            # 处理permissions字段
            if 'permissions' in data:
                data['permissions'] = self._parse_permissions(data['permissions'])
            
            return APIKey(**data)
            
        except Exception as e:
            raise APIKeyStorageError(f"Failed to load API key: {e}")
    
    async def get_key_by_hash(self, key_hash: str) -> Optional[APIKey]:
        """根据哈希获取API密钥。"""
        try:
            index = await self._load_index()
            key_id = index["by_hash"].get(key_hash)
            if not key_id:
                return None
            
            return await self.get_key_by_id(key_id)
            
        except Exception as e:
            raise APIKeyStorageError(f"Failed to get key by hash: {e}")
    
    async def get_keys_by_name(self, name: str) -> List[APIKey]:
        """根据名称获取API密钥列表。"""
        try:
            index = await self._load_index()
            key_ids = index["by_name"].get(name, [])
            
            keys = []
            for key_id in key_ids:
                key = await self.get_key_by_id(key_id)
                if key:
                    keys.append(key)
            
            return keys
            
        except Exception as e:
            raise APIKeyStorageError(f"Failed to get keys by name: {e}")
    
    async def list_keys(self, status: Optional[APIKeyStatus] = None) -> List[APIKey]:
        """列出所有API密钥。"""
        try:
            keys = []
            
            # 使用内部方法直接读取文件，避免重复获取锁
            for key_file in self.storage_dir.glob("*.json"):
                if key_file.name == "index.json":
                    continue
                    
                try:
                    with open(key_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    # 处理datetime字段
                    for field in ['created_at', 'expires_at', 'last_used_at']:
                        if data.get(field):
                            if isinstance(data[field], str):
                                data[field] = datetime.fromisoformat(data[field].replace('Z', '+00:00'))
                    
                    # 处理permissions字段
                    if 'permissions' in data:
                        data['permissions'] = self._parse_permissions(data['permissions'])
                    
                    key = APIKey(**data)
                    if status is None or key.status == status:
                        keys.append(key)
                        
                except Exception:
                    # 忽略无法解析的文件
                    continue
            
            return sorted(keys, key=lambda k: k.created_at, reverse=True)
            
        except Exception as e:
            raise APIKeyStorageError(f"Failed to list keys: {e}")
    
    def _parse_permissions(self, permissions_data) -> Set[Permission]:
        """解析权限数据为权限集合。"""
        permissions = set()
        
        if isinstance(permissions_data, list):
            # 从数组转换为枚举集合
            for perm in permissions_data:
                if isinstance(perm, str):
                    try:
                        permissions.add(Permission(perm))
                    except ValueError:
                        continue
                else:
                    permissions.add(perm)
                    
        elif isinstance(permissions_data, str):
            # 处理旧格式的字符串权限（兼容性）
            perm_str = permissions_data.strip('{}')
            if perm_str:
                import re
                matches = re.findall(r"'([^']+)'", perm_str)
                for match in matches:
                    try:
                        permissions.add(Permission(match))
                    except ValueError:
                        continue
                        
        elif isinstance(permissions_data, set):
            # 已经是集合，但需要确保是Permission枚举
            for perm in permissions_data:
                if isinstance(perm, str):
                    try:
                        permissions.add(Permission(perm))
                    except ValueError:
                        continue
                else:
                    permissions.add(perm)
                    
        return permissions
    
    async def update_key(self, key_id: str, updates: Dict) -> None:
        """更新API密钥。"""
        async with self._lock:
            try:
                # 使用无锁版本避免死锁
                key = await self._get_key_by_id_unlocked(key_id)
                if not key:
                    raise APIKeyNotFoundError(key_id)
                
                # 应用更新
                for field, value in updates.items():
                    setattr(key, field, value)
                
                # 使用内部无锁保存方法
                await self._save_key_unlocked(key)
                
            except APIKeyNotFoundError:
                raise
            except Exception as e:
                raise APIKeyStorageError(f"Failed to update key: {e}")
    
    async def delete_key(self, key_id: str) -> None:
        """删除API密钥。"""
        async with self._lock:
            try:
                # 检查密钥是否存在
                key = await self.get_key_by_id(key_id)
                if not key:
                    raise APIKeyNotFoundError(key_id)
                
                # 删除密钥文件
                key_file = self._get_key_file_path(key_id)
                key_file.unlink()
                
                # 更新索引
                index = await self._load_index()
                
                # 删除哈希索引
                if key.key_hash in index["by_hash"]:
                    del index["by_hash"][key.key_hash]
                
                # 删除名称索引
                if key.name in index["by_name"]:
                    if key_id in index["by_name"][key.name]:
                        index["by_name"][key.name].remove(key_id)
                    if not index["by_name"][key.name]:
                        del index["by_name"][key.name]
                
                await self._save_index(index)
                
            except APIKeyNotFoundError:
                raise
            except Exception as e:
                raise APIKeyStorageError(f"Failed to delete key: {e}")


class APIKeyManager:
    """API密钥管理器，提供完整的密钥管理功能。"""
    
    def __init__(
        self, 
        storage: APIKeyStorage = None,
        generator: APIKeyGenerator = None
    ):
        """
        初始化API密钥管理器。
        
        Args:
            storage: 密钥存储实现
            generator: 密钥生成器
        """
        self.storage = storage or FileAPIKeyStorage()
        self.generator = generator or APIKeyGenerator()
        self._usage_stats: Dict[str, UsageStats] = {}
    
    async def create_api_key(self, request: APIKeyCreate) -> APIKeyCreateResponse:
        """
        创建新的API密钥。
        
        Args:
            request: 创建请求
            
        Returns:
            APIKeyCreateResponse: 创建响应，包含原始密钥
        """
        # 检查名称是否重复
        existing_keys = await self.storage.get_keys_by_name(request.name)
        if existing_keys:
            raise DuplicateAPIKeyNameError(request.name)
        
        # 生成API密钥
        api_key, key_hash, key_prefix = self.generator.generate_api_key()
        
        # 计算过期时间
        expires_at = None
        if request.expires_in_days:
            expires_at = datetime.utcnow() + timedelta(days=request.expires_in_days)
        
        # 创建API密钥对象
        key_obj = APIKey(
            name=request.name,
            description=request.description,
            key_hash=key_hash,
            key_prefix=key_prefix,
            expires_at=expires_at,
            permissions=request.permissions,
            allowed_ips=request.allowed_ips,
            allowed_origins=request.allowed_origins,
            rate_limit=request.rate_limit or RateLimitConfig(),
            metadata=request.metadata
        )
        
        # 保存密钥
        await self.storage.save_key(key_obj)
        
        # 初始化使用统计
        self._usage_stats[key_obj.id] = UsageStats(api_key_id=key_obj.id)
        
        # 返回响应（包含原始密钥）
        return APIKeyCreateResponse(
            api_key=api_key,  # 只有在创建时才返回原始密钥
            **key_obj.dict(exclude={'key_hash', 'last_user_agent'})
        )
    
    async def verify_api_key(self, api_key: str) -> Optional[APIKey]:
        """
        验证API密钥并返回密钥对象。
        
        Args:
            api_key: 原始API密钥
            
        Returns:
            Optional[APIKey]: 验证成功返回密钥对象，否则返回None
        """
        if not self.generator.validate_key_format(api_key):
            raise InvalidAPIKeyError("Invalid API key format")
        
        # 遍历所有密钥进行验证（在生产环境中应该优化为哈希查找）
        keys = await self.storage.list_keys(APIKeyStatus.ACTIVE)
        
        for key in keys:
            if self.generator.verify_api_key(api_key, key.key_hash):
                # 检查密钥状态
                if key.status != APIKeyStatus.ACTIVE:
                    if key.status == APIKeyStatus.EXPIRED or key.is_expired():
                        raise ExpiredAPIKeyError(
                            expires_at=key.expires_at.isoformat() if key.expires_at else None,
                            key_prefix=key.key_prefix
                        )
                    elif key.status == APIKeyStatus.REVOKED:
                        raise RevokedAPIKeyError(key_prefix=key.key_prefix)
                
                return key
        
        return None
    
    async def get_api_key(self, key_id: str) -> Optional[APIKeyResponse]:
        """
        获取API密钥信息（不包含敏感数据）。
        
        Args:
            key_id: 密钥ID
            
        Returns:
            Optional[APIKeyResponse]: 密钥信息
        """
        key = await self.storage.get_key_by_id(key_id)
        if not key:
            return None
        
        return APIKeyResponse(**key.dict(exclude={'key_hash', 'last_user_agent'}))
    
    async def list_api_keys(
        self, 
        status: Optional[APIKeyStatus] = None
    ) -> List[APIKeyResponse]:
        """
        列出API密钥。
        
        Args:
            status: 可选的状态过滤
            
        Returns:
            List[APIKeyResponse]: 密钥列表
        """
        keys = await self.storage.list_keys(status)
        return [
            APIKeyResponse(**key.dict(exclude={'key_hash', 'last_user_agent'}))
            for key in keys
        ]
    
    async def revoke_api_key(self, key_id: str) -> None:
        """
        撤销API密钥。
        
        Args:
            key_id: 密钥ID
        """
        await self.storage.update_key(key_id, {
            'status': APIKeyStatus.REVOKED,
            'last_used_at': datetime.utcnow()
        })
    
    async def update_usage(
        self, 
        key_id: str, 
        ip: str = None, 
        user_agent: str = None,
        success: bool = True
    ) -> None:
        """
        更新密钥使用统计。
        
        Args:
            key_id: 密钥ID
            ip: 客户端IP
            user_agent: 用户代理
            success: 请求是否成功
        """
        # 更新存储中的密钥
        updates = {
            'last_used_at': datetime.utcnow(),
            'usage_count': await self._get_current_usage_count(key_id) + 1
        }
        
        if ip:
            updates['last_ip'] = ip
        if user_agent:
            updates['last_user_agent'] = user_agent
        
        await self.storage.update_key(key_id, updates)
        
        # 更新内存中的统计
        if key_id in self._usage_stats:
            stats = self._usage_stats[key_id]
            if success:
                stats.successful_requests += 1
            else:
                stats.failed_requests += 1
            stats.total_requests += 1
            stats.last_used_at = datetime.utcnow()
            if ip:
                stats.last_ip = ip
    
    async def update_usage_with_count(
        self, 
        key_id: str, 
        current_count: int,
        ip: str = None, 
        user_agent: str = None,
        success: bool = True
    ) -> None:
        """
        使用提供的当前计数更新密钥使用统计，避免重复获取锁。
        
        Args:
            key_id: 密钥ID
            current_count: 当前使用次数
            ip: 客户端IP
            user_agent: 用户代理
            success: 请求是否成功
        """
        # 更新存储中的密钥
        updates = {
            'last_used_at': datetime.utcnow(),
            'usage_count': current_count + 1
        }
        
        if ip:
            updates['last_ip'] = ip
        if user_agent:
            updates['last_user_agent'] = user_agent
        
        await self.storage.update_key(key_id, updates)
        
        # 更新内存中的统计
        if key_id not in self._usage_stats:
            self._usage_stats[key_id] = UsageStats(api_key_id=key_id)
        
        stats = self._usage_stats[key_id]
        stats.total_requests += 1
        stats.last_request_at = datetime.utcnow()
        
        if success:
            stats.successful_requests += 1
        else:
            stats.failed_requests += 1
    
    async def _get_current_usage_count(self, key_id: str) -> int:
        """获取当前使用次数。"""
        key = await self.storage.get_key_by_id(key_id)
        return key.usage_count if key else 0
    
    async def get_usage_stats(self, key_id: str) -> Optional[UsageStats]:
        """获取使用统计。"""
        return self._usage_stats.get(key_id)
    
    async def cleanup_expired_keys(self) -> int:
        """
        清理过期的密钥。
        
        Returns:
            int: 清理的密钥数量
        """
        keys = await self.storage.list_keys()
        cleaned = 0
        
        for key in keys:
            if key.is_expired() and key.status != APIKeyStatus.EXPIRED:
                await self.storage.update_key(key.id, {'status': APIKeyStatus.EXPIRED})
                cleaned += 1
        
        return cleaned