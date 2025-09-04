"""
API密钥生成器模块。

提供安全的API密钥生成、哈希、验证等功能。
"""

import secrets
import hashlib
import hmac
import base64
from datetime import datetime, timedelta
from typing import Tuple, Optional

from .exceptions import APIKeyGenerationError


class APIKeyGenerator:
    """API密钥生成器类，负责生成和验证API密钥。"""
    
    # 密钥配置
    KEY_PREFIX = "uqapi"  # Universal Query API的缩写
    KEY_LENGTH = 32       # 密钥长度（字节）
    PREFIX_LENGTH = 6     # 前缀显示长度
    
    def __init__(self, secret_key: str = None):
        """
        初始化密钥生成器。
        
        Args:
            secret_key: 用于HMAC签名的密钥，如果不提供则生成随机密钥
        """
        self.secret_key = secret_key or self._generate_secret_key()
    
    def _generate_secret_key(self) -> str:
        """生成用于HMAC的密钥。"""
        return secrets.token_urlsafe(32)
    
    def generate_api_key(self) -> Tuple[str, str, str]:
        """
        生成新的API密钥。
        
        Returns:
            Tuple[str, str, str]: (原始密钥, 哈希值, 前缀)
        """
        try:
            # 生成随机字节
            random_bytes = secrets.token_bytes(self.KEY_LENGTH)
            
            # 添加时间戳（防止重复）
            timestamp = int(datetime.utcnow().timestamp()).to_bytes(4, 'big')
            
            # 组合数据
            key_data = random_bytes + timestamp
            
            # 生成HMAC签名
            signature = hmac.new(
                self.secret_key.encode(),
                key_data,
                hashlib.sha256
            ).digest()[:8]  # 取前8字节作为签名
            
            # 组合最终密钥数据
            final_key_data = key_data + signature
            
            # Base64编码生成可读的密钥
            encoded_key = base64.urlsafe_b64encode(final_key_data).decode('ascii').rstrip('=')
            
            # 添加前缀
            api_key = f"{self.KEY_PREFIX}_{encoded_key}"
            
            # 生成哈希用于存储
            key_hash = self._hash_key(api_key)
            
            # 生成前缀用于日志和显示
            key_prefix = self._create_prefix(api_key)
            
            return api_key, key_hash, key_prefix
            
        except Exception as e:
            raise APIKeyGenerationError(f"Failed to generate API key: {str(e)}")
    
    def _hash_key(self, api_key: str) -> str:
        """
        对API密钥进行哈希处理。
        
        使用bcrypt风格的哈希，包含盐值和多轮迭代。
        
        Args:
            api_key: 原始API密钥
            
        Returns:
            str: 哈希后的密钥
        """
        # 生成盐值
        salt = secrets.token_bytes(16)
        
        # 使用PBKDF2进行密钥派生（更安全的哈希方法）
        key_hash = hashlib.pbkdf2_hmac(
            'sha256',
            api_key.encode('utf-8'),
            salt,
            100000  # 迭代次数
        )
        
        # 组合盐值和哈希值，使用Base64编码
        combined = salt + key_hash
        encoded_hash = base64.b64encode(combined).decode('ascii')
        
        return f"pbkdf2_sha256$100000${encoded_hash}"
    
    def verify_api_key(self, api_key: str, stored_hash: str) -> bool:
        """
        验证API密钥是否匹配存储的哈希。
        
        Args:
            api_key: 待验证的API密钥
            stored_hash: 存储的哈希值
            
        Returns:
            bool: 验证结果
        """
        try:
            # 解析存储的哈希
            parts = stored_hash.split('$')
            if len(parts) != 3 or parts[0] != 'pbkdf2_sha256':
                return False
                
            iterations = int(parts[1])
            combined = base64.b64decode(parts[2])
            
            # 分离盐值和哈希值
            salt = combined[:16]
            stored_key_hash = combined[16:]
            
            # 计算输入密钥的哈希
            computed_hash = hashlib.pbkdf2_hmac(
                'sha256',
                api_key.encode('utf-8'),
                salt,
                iterations
            )
            
            # 使用时间安全的比较
            return hmac.compare_digest(computed_hash, stored_key_hash)
            
        except Exception:
            return False
    
    def _create_prefix(self, api_key: str) -> str:
        """
        创建密钥前缀，用于日志和显示。
        
        Args:
            api_key: 完整的API密钥
            
        Returns:
            str: 密钥前缀
        """
        if not api_key.startswith(f"{self.KEY_PREFIX}_"):
            return f"{self.KEY_PREFIX}_***"
            
        # 提取实际密钥部分
        key_part = api_key[len(self.KEY_PREFIX) + 1:]
        
        # 返回前缀加上前几个字符
        if len(key_part) >= self.PREFIX_LENGTH:
            return f"{self.KEY_PREFIX}_{key_part[:self.PREFIX_LENGTH]}"
        else:
            return f"{self.KEY_PREFIX}_{key_part}"
    
    def validate_key_format(self, api_key: str) -> bool:
        """
        验证API密钥格式是否正确。
        
        Args:
            api_key: 待验证的API密钥
            
        Returns:
            bool: 格式是否正确
        """
        if not api_key or not isinstance(api_key, str):
            return False
            
        # 检查前缀
        if not api_key.startswith(f"{self.KEY_PREFIX}_"):
            return False
            
        # 检查长度（大概长度检查）
        if len(api_key) < 20 or len(api_key) > 100:
            return False
            
        # 检查字符集（Base64 URL safe）
        key_part = api_key[len(self.KEY_PREFIX) + 1:]
        allowed_chars = set('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_')
        
        return all(c in allowed_chars for c in key_part)
    
    def extract_timestamp(self, api_key: str) -> Optional[datetime]:
        """
        从API密钥中提取创建时间戳（如果可能）。
        
        Args:
            api_key: API密钥
            
        Returns:
            Optional[datetime]: 创建时间戳，如果无法提取则返回None
        """
        try:
            if not self.validate_key_format(api_key):
                return None
                
            # 提取密钥部分
            key_part = api_key[len(self.KEY_PREFIX) + 1:]
            
            # 解码
            decoded = base64.urlsafe_b64decode(key_part + '==')  # 添加填充
            
            # 提取时间戳（第33-36字节）
            if len(decoded) >= 36:
                timestamp_bytes = decoded[32:36]
                timestamp = int.from_bytes(timestamp_bytes, 'big')
                return datetime.utcfromtimestamp(timestamp)
                
            return None
            
        except Exception:
            return None
    
    def rotate_secret_key(self) -> str:
        """
        轮换密钥生成器的密钥。
        
        Returns:
            str: 新的密钥
        """
        old_key = self.secret_key
        self.secret_key = self._generate_secret_key()
        return old_key
    
    @classmethod
    def create_development_generator(cls) -> "APIKeyGenerator":
        """创建用于开发环境的生成器（固定密钥，便于测试）。"""
        return cls("dev-secret-key-for-testing-only-do-not-use-in-production")
    
    @classmethod  
    def create_production_generator(cls, secret_key: str = None) -> "APIKeyGenerator":
        """创建用于生产环境的生成器。"""
        if not secret_key:
            raise ValueError("Production environment requires explicit secret key")
        return cls(secret_key)