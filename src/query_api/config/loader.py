"""
配置文件加载器

支持YAML配置文件解析、环境变量覆盖、配置合并等功能。
Epic 2 Story 2.1 实现。
"""

import os
import yaml
from typing import Dict, Any, Optional, List, Union
from pathlib import Path
from pydantic import ValidationError

from .models import AppConfig, DataSourceConfig, DataSourceType
from .security import ConfigSecurity
from ..exceptions import ConfigurationError


class ConfigLoader:
    """配置加载器"""
    
    def __init__(self, 
                 config_file: Optional[str] = None,
                 env_prefix: str = "QUERY_API",
                 encryption_enabled: bool = False,
                 encryption_key: Optional[str] = None):
        """
        初始化配置加载器
        
        Args:
            config_file: 配置文件路径
            env_prefix: 环境变量前缀
            encryption_enabled: 是否启用加密
            encryption_key: 加密密钥
        """
        self.config_file = config_file or self._find_default_config_file()
        self.env_prefix = env_prefix
        self.security = ConfigSecurity(encryption_enabled, encryption_key) if encryption_enabled else None
        
    def _find_default_config_file(self) -> Optional[str]:
        """查找默认配置文件"""
        # 查找优先级：
        # 1. 环境变量指定
        # 2. 当前目录下的config.yaml
        # 3. config/目录下的config.yaml
        # 4. /etc/query-api/config.yaml (生产环境)
        
        env_config = os.getenv('QUERY_API_CONFIG_FILE')
        if env_config and Path(env_config).exists():
            return env_config
            
        default_paths = [
            'config.yaml',
            'config/config.yaml', 
            'src/config/config.yaml',
            '/etc/query-api/config.yaml'
        ]
        
        for path in default_paths:
            if Path(path).exists():
                return path
                
        return None
    
    def load_config(self) -> AppConfig:
        """加载完整配置"""
        # 1. 加载基础配置
        base_config = self._load_base_config()
        
        # 2. 应用环境变量覆盖
        config_dict = self._apply_env_overrides(base_config)
        
        # 3. 处理敏感信息解密
        if self.security:
            config_dict = self.security.decrypt_config(config_dict)
        
        # 4. 验证并创建配置对象
        try:
            return AppConfig(**config_dict)
        except ValidationError as e:
            raise ConfigurationError(f"配置验证失败: {e}")
    
    def _load_base_config(self) -> Dict[str, Any]:
        """加载基础YAML配置"""
        if not self.config_file or not Path(self.config_file).exists():
            # 返回默认配置
            return self._get_default_config()
        
        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f) or {}
            return config
        except yaml.YAMLError as e:
            raise ConfigurationError(f"YAML文件解析失败: {e}")
        except Exception as e:
            raise ConfigurationError(f"配置文件读取失败: {e}")
    
    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            "app_name": "Universal Query API",
            "version": "2.0.0", 
            "environment": "development",
            "datasources": {},
            "logging_level": "INFO",
            "metrics_enabled": True
        }
    
    def _apply_env_overrides(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """应用环境变量覆盖"""
        # 应用级环境变量
        app_overrides = {
            f"{self.env_prefix}_APP_NAME": "app_name",
            f"{self.env_prefix}_VERSION": "version",
            f"{self.env_prefix}_ENVIRONMENT": "environment",
            f"{self.env_prefix}_DEFAULT_DATASOURCE": "default_datasource",
            f"{self.env_prefix}_LOGGING_LEVEL": "logging_level",
            f"{self.env_prefix}_METRICS_ENABLED": "metrics_enabled",
            f"{self.env_prefix}_CONFIG_ENCRYPTION_ENABLED": "config_encryption_enabled"
        }
        
        for env_key, config_key in app_overrides.items():
            value = os.getenv(env_key)
            if value is not None:
                # 类型转换
                if config_key in ["metrics_enabled", "config_encryption_enabled"]:
                    config[config_key] = value.lower() in ('true', '1', 'yes', 'on')
                else:
                    config[config_key] = value
        
        # 数据源环境变量覆盖
        config = self._apply_datasource_env_overrides(config)
        
        return config
    
    def _apply_datasource_env_overrides(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """应用数据源环境变量覆盖"""
        # 扫描所有数据源相关的环境变量
        datasource_envs = {}
        for key, value in os.environ.items():
            if key.startswith(f"{self.env_prefix}_DATASOURCE_"):
                parts = key[len(f"{self.env_prefix}_DATASOURCE_"):].split("_")
                if len(parts) >= 2:
                    ds_name = parts[0].lower()
                    field_path = "_".join(parts[1:]).lower()
                    
                    if ds_name not in datasource_envs:
                        datasource_envs[ds_name] = {}
                    
                    datasource_envs[ds_name][field_path] = value
        
        # 应用到配置
        if "datasources" not in config:
            config["datasources"] = {}
        
        for ds_name, overrides in datasource_envs.items():
            if ds_name not in config["datasources"]:
                config["datasources"][ds_name] = {"name": ds_name}
            
            ds_config = config["datasources"][ds_name]
            
            # 应用覆盖
            for field_path, value in overrides.items():
                self._set_nested_value(ds_config, field_path, value)
        
        return config
    
    def _set_nested_value(self, config: Dict[str, Any], path: str, value: str) -> None:
        """设置嵌套配置值"""
        # 字段映射
        field_mapping = {
            "type": "type",
            "enabled": "enabled",
            "host": "connection.host",
            "port": "connection.port", 
            "database": "connection.database",
            "username": "connection.username",
            "password": "connection.password",
            "charset": "connection.charset",
            "timezone": "connection.timezone",
            "min_size": "pool.min_size",
            "max_size": "pool.max_size",
            "max_idle_time": "pool.max_idle_time",
            "connect_timeout": "pool.connect_timeout",
            "query_timeout": "pool.query_timeout"
        }
        
        # 获取真实字段路径
        real_path = field_mapping.get(path, path)
        path_parts = real_path.split(".")
        
        # 创建嵌套结构
        current = config
        for part in path_parts[:-1]:
            if part not in current:
                current[part] = {}
            current = current[part]
        
        # 设置值，进行类型转换
        final_key = path_parts[-1]
        if final_key in ["port", "min_size", "max_size", "max_idle_time", "connect_timeout", "query_timeout"]:
            current[final_key] = int(value)
        elif final_key in ["enabled"]:
            current[final_key] = value.lower() in ('true', '1', 'yes', 'on')
        else:
            current[final_key] = value
    
    def create_config_template(self, output_file: str) -> None:
        """创建配置文件模板"""
        template = {
            "app_name": "Universal Query API",
            "version": "2.0.0",
            "environment": "development",
            "default_datasource": "main",
            "logging_level": "INFO",
            "metrics_enabled": True,
            "config_encryption_enabled": False,
            
            "datasources": {
                "main": {
                    "name": "main",
                    "type": "mysql",
                    "enabled": True,
                    "description": "主数据库",
                    "connection": {
                        "host": "localhost",
                        "port": 3306,
                        "database": "mydb",
                        "username": "user",
                        "password": "password",
                        "charset": "utf8mb4",
                        "timezone": "UTC"
                    },
                    "pool": {
                        "min_size": 1,
                        "max_size": 10,
                        "max_idle_time": 300,
                        "connect_timeout": 30,
                        "query_timeout": 60,
                        "retry_attempts": 3,
                        "retry_delay": 1.0,
                        "health_check_enabled": True,
                        "health_check_interval": 30,
                        "health_check_query": "SELECT 1"
                    }
                },
                
                "clickhouse": {
                    "name": "clickhouse",
                    "type": "clickhouse", 
                    "enabled": False,
                    "description": "ClickHouse分析数据库",
                    "connection": {
                        "host": "localhost",
                        "port": 9000,
                        "database": "default",
                        "username": "default",
                        "password": "",
                        "charset": "utf8",
                        "timezone": "UTC"
                    },
                    "pool": {
                        "min_size": 1,
                        "max_size": 5,
                        "max_idle_time": 600,
                        "connect_timeout": 10,
                        "query_timeout": 120
                    },
                    "dialect_options": {
                        "use_native_protocol": True,
                        "compression": True
                    }
                }
            }
        }
        
        with open(output_file, 'w', encoding='utf-8') as f:
            yaml.dump(template, f, default_flow_style=False, allow_unicode=True, indent=2)
    
    def validate_config_file(self, config_file: Optional[str] = None) -> List[str]:
        """验证配置文件"""
        file_path = config_file or self.config_file
        errors = []
        
        if not file_path:
            errors.append("未指定配置文件")
            return errors
        
        if not Path(file_path).exists():
            errors.append(f"配置文件不存在: {file_path}")
            return errors
        
        try:
            # 尝试加载配置
            old_config_file = self.config_file
            self.config_file = file_path
            config = self.load_config()
            self.config_file = old_config_file
            
            # 基本验证
            if not config.datasources:
                errors.append("至少需要配置一个数据源")
            
            # 验证默认数据源
            if config.default_datasource and config.default_datasource not in config.datasources:
                errors.append(f"默认数据源 '{config.default_datasource}' 未定义")
            
        except Exception as e:
            errors.append(f"配置验证失败: {e}")
        
        return errors
    
    def get_env_var_examples(self) -> Dict[str, str]:
        """获取环境变量示例"""
        return {
            f"{self.env_prefix}_ENVIRONMENT": "production",
            f"{self.env_prefix}_DEFAULT_DATASOURCE": "main",
            f"{self.env_prefix}_LOGGING_LEVEL": "INFO",
            f"{self.env_prefix}_DATASOURCE_MAIN_HOST": "db.example.com",
            f"{self.env_prefix}_DATASOURCE_MAIN_PORT": "3306",
            f"{self.env_prefix}_DATASOURCE_MAIN_USERNAME": "api_user",
            f"{self.env_prefix}_DATASOURCE_MAIN_PASSWORD": "secret_password",
            f"{self.env_prefix}_DATASOURCE_MAIN_DATABASE": "production_db",
            f"{self.env_PREFIX}_DATASOURCE_MAIN_MAX_SIZE": "20"
        }