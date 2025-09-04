"""
配置安全处理

提供配置加密、敏感信息保护等安全功能。
Epic 2 Story 2.1 实现。
"""

import os
import base64
import hashlib
from typing import Dict, Any, Optional, List

# 使cryptography成为可选依赖
try:
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    HAS_CRYPTOGRAPHY = True
except ImportError:
    Fernet = None
    hashes = None
    PBKDF2HMAC = None
    HAS_CRYPTOGRAPHY = False

from ..exceptions import SecurityError


class ConfigSecurity:
    """配置安全管理器"""
    
    # 需要加密的敏感字段
    SENSITIVE_FIELDS = [
        'password',
        'secret',
        'token',
        'key',
        'credential'
    ]
    
    def __init__(self, enabled: bool = False, encryption_key: Optional[str] = None):
        """
        初始化安全管理器
        
        Args:
            enabled: 是否启用加密
            encryption_key: 加密密钥
        """
        self.enabled = enabled
        self._fernet = None
        
        if enabled:
            if not HAS_CRYPTOGRAPHY:
                raise SecurityError("启用加密功能需要安装cryptography包: pip install cryptography")
            
            if not encryption_key:
                encryption_key = os.getenv('QUERY_API_ENCRYPTION_KEY')
            
            if not encryption_key:
                raise SecurityError("启用加密时必须提供加密密钥")
            
            self._fernet = self._create_fernet(encryption_key)
    
    def _create_fernet(self, password: str) -> Fernet:
        """从密码创建Fernet加密器"""
        if not HAS_CRYPTOGRAPHY:
            raise SecurityError("cryptography包未安装")
        
        # 使用密码生成密钥
        password_bytes = password.encode()
        salt = hashlib.sha256(password_bytes).digest()[:16]  # 使用密码的hash作为盐值
        
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        
        key = base64.urlsafe_b64encode(kdf.derive(password_bytes))
        return Fernet(key)
    
    def encrypt_value(self, value: str) -> str:
        """加密单个值"""
        if not self.enabled or not self._fernet:
            return value
        
        try:
            encrypted = self._fernet.encrypt(value.encode())
            return f"enc:{base64.urlsafe_b64encode(encrypted).decode()}"
        except Exception as e:
            raise SecurityError(f"加密失败: {e}")
    
    def decrypt_value(self, value: str) -> str:
        """解密单个值"""
        if not self.enabled or not self._fernet:
            return value
        
        if not value.startswith('enc:'):
            return value  # 未加密的值
        
        try:
            encrypted_data = base64.urlsafe_b64decode(value[4:].encode())
            decrypted = self._fernet.decrypt(encrypted_data)
            return decrypted.decode()
        except Exception as e:
            raise SecurityError(f"解密失败: {e}")
    
    def encrypt_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """加密配置中的敏感信息"""
        if not self.enabled:
            return config
        
        return self._process_config_recursive(config, self.encrypt_value)
    
    def decrypt_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """解密配置中的敏感信息"""
        if not self.enabled:
            return config
        
        return self._process_config_recursive(config, self.decrypt_value)
    
    def _process_config_recursive(self, data: Any, processor) -> Any:
        """递归处理配置数据"""
        if isinstance(data, dict):
            result = {}
            for key, value in data.items():
                if self._is_sensitive_field(key) and isinstance(value, str):
                    result[key] = processor(value)
                else:
                    result[key] = self._process_config_recursive(value, processor)
            return result
        elif isinstance(data, list):
            return [self._process_config_recursive(item, processor) for item in data]
        else:
            return data
    
    def _is_sensitive_field(self, field_name: str) -> bool:
        """判断字段是否为敏感字段"""
        field_name_lower = field_name.lower()
        return any(sensitive in field_name_lower for sensitive in self.SENSITIVE_FIELDS)
    
    def mask_sensitive_data(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """掩码敏感数据用于日志输出"""
        return self._mask_config_recursive(config)
    
    def _mask_config_recursive(self, data: Any) -> Any:
        """递归掩码配置数据"""
        if isinstance(data, dict):
            result = {}
            for key, value in data.items():
                if self._is_sensitive_field(key):
                    if isinstance(value, str) and value:
                        # 显示前2位和后2位，中间用*替代
                        if len(value) > 4:
                            result[key] = f"{value[:2]}{'*' * (len(value) - 4)}{value[-2:]}"
                        else:
                            result[key] = "*" * len(value)
                    else:
                        result[key] = "***"
                else:
                    result[key] = self._mask_config_recursive(value)
            return result
        elif isinstance(data, list):
            return [self._mask_config_recursive(item) for item in data]
        else:
            return data
    
    def validate_encryption_key(self, key: Optional[str] = None) -> bool:
        """验证加密密钥强度"""
        if not key:
            key = os.getenv('QUERY_API_ENCRYPTION_KEY')
        
        if not key:
            return False
        
        # 密钥强度要求
        if len(key) < 16:
            return False
        
        # 检查复杂性
        has_upper = any(c.isupper() for c in key)
        has_lower = any(c.islower() for c in key)
        has_digit = any(c.isdigit() for c in key)
        has_special = any(c in '!@#$%^&*()_+-=[]{}|;:,.<>?' for c in key)
        
        complexity_score = sum([has_upper, has_lower, has_digit, has_special])
        return complexity_score >= 3
    
    def generate_encryption_key(self) -> str:
        """生成强加密密钥"""
        import secrets
        import string
        
        # 生成包含各种字符类型的密钥
        alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
        key = ''.join(secrets.choice(alphabet) for _ in range(32))
        return key
    
    def get_security_recommendations(self) -> List[str]:
        """获取安全建议"""
        recommendations = []
        
        if not self.enabled:
            recommendations.append("建议启用配置加密保护敏感信息")
        
        if self.enabled:
            if not self.validate_encryption_key():
                recommendations.append("当前加密密钥强度不足，建议使用更复杂的密钥")
        
        # 检查环境变量
        env_vars_to_check = [
            'QUERY_API_DATASOURCE_MAIN_PASSWORD',
            'QUERY_API_DATASOURCE_CLICKHOUSE_PASSWORD'
        ]
        
        for env_var in env_vars_to_check:
            if os.getenv(env_var):
                recommendations.append(f"检测到敏感环境变量 {env_var}，确保在生产环境中妥善保护")
        
        return recommendations