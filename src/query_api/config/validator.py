"""
配置验证器

提供配置完整性验证、依赖检查、安全验证等功能。
Epic 2 Story 2.1 实现。
"""

import re
from typing import List, Dict, Any, Optional, Tuple
from ipaddress import IPv4Address, IPv6Address, AddressValueError
from urllib.parse import urlparse

from .models import AppConfig, DataSourceConfig, DataSourceType, ConnectionConfig, PoolConfig
from .security import ConfigSecurity
from ..exceptions import ValidationError


class ConfigValidator:
    """配置验证器"""
    
    # 数据源名称正则
    DATASOURCE_NAME_PATTERN = re.compile(r'^[a-zA-Z][a-zA-Z0-9_-]*$')
    
    # 危险配置模式
    DANGEROUS_PATTERNS = [
        r'(?i)(drop\s+table|truncate|delete\s+from)',  # 危险SQL
        r'(?i)(exec|eval|system)',                      # 代码执行
        r'(?i)(password.*=.*[\'"].*[\'"])',            # 明文密码
    ]
    
    def __init__(self, security: Optional[ConfigSecurity] = None):
        """
        初始化配置验证器
        
        Args:
            security: 安全管理器
        """
        self.security = security
        self._validation_rules = self._init_validation_rules()
    
    def _init_validation_rules(self) -> Dict[str, Any]:
        """初始化验证规则"""
        return {
            "min_password_length": 8,
            "max_connection_pool_size": 100,
            "min_connection_timeout": 1,
            "max_connection_timeout": 300,
            "allowed_environments": ["development", "testing", "staging", "production"],
            "required_datasource_fields": ["name", "type", "connection"],
            "port_ranges": {
                DataSourceType.MYSQL: (1, 65535),
                DataSourceType.CLICKHOUSE: (1, 65535),
                DataSourceType.POSTGRESQL: (1, 65535),
                DataSourceType.DORIS: (1, 65535)
            }
        }
    
    def validate_config(self, config: AppConfig) -> Tuple[List[str], List[str], List[str]]:
        """
        完整配置验证
        
        Returns:
            Tuple of (errors, warnings, info)
        """
        errors = []
        warnings = []
        info = []
        
        # 应用级验证
        app_errors, app_warnings, app_info = self._validate_app_config(config)
        errors.extend(app_errors)
        warnings.extend(app_warnings)
        info.extend(app_info)
        
        # 数据源验证
        for name, ds_config in config.datasources.items():
            ds_errors, ds_warnings, ds_info = self._validate_datasource_config(ds_config)
            
            # 添加数据源前缀
            errors.extend([f"数据源 '{name}': {error}" for error in ds_errors])
            warnings.extend([f"数据源 '{name}': {warning}" for warning in ds_warnings])
            info.extend([f"数据源 '{name}': {item}" for item in ds_info])
        
        # 跨数据源验证
        cross_errors, cross_warnings, cross_info = self._validate_cross_datasource(config)
        errors.extend(cross_errors)
        warnings.extend(cross_warnings)
        info.extend(cross_info)
        
        # 安全验证
        if self.security:
            sec_errors, sec_warnings, sec_info = self._validate_security(config)
            errors.extend(sec_errors)
            warnings.extend(sec_warnings)
            info.extend(sec_info)
        
        return errors, warnings, info
    
    def _validate_app_config(self, config: AppConfig) -> Tuple[List[str], List[str], List[str]]:
        """验证应用级配置"""
        errors = []
        warnings = []
        info = []
        
        # 环境验证
        if config.environment not in self._validation_rules["allowed_environments"]:
            errors.append(f"无效的环境类型: {config.environment}")
        
        # 数据源验证
        if not config.datasources:
            warnings.append("未配置任何数据源")
        
        # 默认数据源验证
        if config.default_datasource:
            if config.default_datasource not in config.datasources:
                errors.append(f"默认数据源 '{config.default_datasource}' 未定义")
            elif not config.datasources[config.default_datasource].enabled:
                warnings.append(f"默认数据源 '{config.default_datasource}' 未启用")
        
        # 版本信息
        if config.version:
            info.append(f"应用版本: {config.version}")
        
        return errors, warnings, info
    
    def _validate_datasource_config(self, config: DataSourceConfig) -> Tuple[List[str], List[str], List[str]]:
        """验证数据源配置"""
        errors = []
        warnings = []
        info = []
        
        # 名称验证
        name_errors, name_warnings = self._validate_datasource_name(config.name)
        errors.extend(name_errors)
        warnings.extend(name_warnings)
        
        # 连接配置验证
        conn_errors, conn_warnings, conn_info = self._validate_connection_config(config.connection, config.type)
        errors.extend(conn_errors)
        warnings.extend(conn_warnings)
        info.extend(conn_info)
        
        # 连接池配置验证
        pool_errors, pool_warnings = self._validate_pool_config(config.pool)
        errors.extend(pool_errors)
        warnings.extend(pool_warnings)
        
        # 类型特定验证
        type_errors, type_warnings = self._validate_datasource_type_specific(config)
        errors.extend(type_errors)
        warnings.extend(type_warnings)
        
        # 启用状态
        if not config.enabled:
            info.append("数据源已禁用")
        
        return errors, warnings, info
    
    def _validate_datasource_name(self, name: str) -> Tuple[List[str], List[str]]:
        """验证数据源名称"""
        errors = []
        warnings = []
        
        if not name:
            errors.append("数据源名称不能为空")
            return errors, warnings
        
        if not self.DATASOURCE_NAME_PATTERN.match(name):
            errors.append(f"数据源名称 '{name}' 格式不正确，必须以字母开头，只能包含字母、数字、下划线和短横线")
        
        if len(name) > 50:
            warnings.append(f"数据源名称 '{name}' 过长，建议不超过50个字符")
        
        # 检查保留名称
        reserved_names = ['default', 'admin', 'root', 'system', 'config']
        if name.lower() in reserved_names:
            warnings.append(f"数据源名称 '{name}' 是保留名称，可能导致冲突")
        
        return errors, warnings
    
    def _validate_connection_config(self, config: ConnectionConfig, ds_type: DataSourceType) -> Tuple[List[str], List[str], List[str]]:
        """验证连接配置"""
        errors = []
        warnings = []
        info = []
        
        # 主机验证
        host_errors, host_warnings = self._validate_host(config.host)
        errors.extend(host_errors)
        warnings.extend(host_warnings)
        
        # 端口验证
        port_errors, port_warnings = self._validate_port(config.port, ds_type)
        errors.extend(port_errors)
        warnings.extend(port_warnings)
        
        # 数据库名称验证
        if not config.database:
            errors.append("数据库名称不能为空")
        elif len(config.database) > 64:
            warnings.append("数据库名称过长，某些数据库系统可能不支持")
        
        # 用户名验证
        if not config.username:
            errors.append("用户名不能为空")
        elif len(config.username) > 32:
            warnings.append("用户名过长，某些数据库系统可能不支持")
        
        # 密码验证
        password_errors, password_warnings = self._validate_password(config.password.get_secret_value())
        errors.extend(password_errors)
        warnings.extend(password_warnings)
        
        # 字符集验证
        charset_warnings = self._validate_charset(config.charset, ds_type)
        warnings.extend(charset_warnings)
        
        # SSL配置验证
        if config.ssl and config.ssl.enabled:
            ssl_errors, ssl_warnings = self._validate_ssl_config(config.ssl)
            errors.extend(ssl_errors)
            warnings.extend(ssl_warnings)
            info.append("SSL已启用")
        
        return errors, warnings, info
    
    def _validate_host(self, host: str) -> Tuple[List[str], List[str]]:
        """验证主机地址"""
        errors = []
        warnings = []
        
        if not host:
            errors.append("主机地址不能为空")
            return errors, warnings
        
        # 检查是否为IP地址
        try:
            IPv4Address(host)
            return errors, warnings  # 有效的IPv4地址
        except AddressValueError:
            pass
        
        try:
            IPv6Address(host)
            return errors, warnings  # 有效的IPv6地址
        except AddressValueError:
            pass
        
        # 检查域名格式
        if not re.match(r'^[a-zA-Z0-9]([a-zA-Z0-9\-]*[a-zA-Z0-9])?(\.[a-zA-Z0-9]([a-zA-Z0-9\-]*[a-zA-Z0-9])?)*$', host):
            errors.append(f"主机地址 '{host}' 格式不正确")
        
        # 检查localhost使用
        if host in ['localhost', '127.0.0.1']:
            warnings.append("使用localhost可能在生产环境中出现问题")
        
        return errors, warnings
    
    def _validate_port(self, port: int, ds_type: DataSourceType) -> Tuple[List[str], List[str]]:
        """验证端口号"""
        errors = []
        warnings = []
        
        min_port, max_port = self._validation_rules["port_ranges"].get(ds_type, (1, 65535))
        
        if not min_port <= port <= max_port:
            errors.append(f"端口 {port} 超出有效范围 {min_port}-{max_port}")
        
        # 检查常见端口
        common_ports = {
            DataSourceType.MYSQL: 3306,
            DataSourceType.POSTGRESQL: 5432,
            DataSourceType.CLICKHOUSE: 9000,
        }
        
        if ds_type in common_ports and port != common_ports[ds_type]:
            warnings.append(f"端口 {port} 不是 {ds_type.value} 的标准端口 ({common_ports[ds_type]})")
        
        return errors, warnings
    
    def _validate_password(self, password: str) -> Tuple[List[str], List[str]]:
        """验证密码强度"""
        errors = []
        warnings = []
        
        if not password:
            warnings.append("密码为空，可能存在安全风险")
            return errors, warnings
        
        min_length = self._validation_rules["min_password_length"]
        if len(password) < min_length:
            warnings.append(f"密码长度少于 {min_length} 个字符，建议使用更强的密码")
        
        # 检查密码复杂性
        has_upper = any(c.isupper() for c in password)
        has_lower = any(c.islower() for c in password)
        has_digit = any(c.isdigit() for c in password)
        has_special = any(c in '!@#$%^&*()_+-=[]{}|;:,.<>?' for c in password)
        
        complexity_score = sum([has_upper, has_lower, has_digit, has_special])
        
        if complexity_score < 2:
            warnings.append("密码复杂度较低，建议包含大小写字母、数字和特殊字符")
        
        # 检查常见弱密码
        weak_passwords = [
            'password', '123456', 'admin', 'root', 'test', 
            'password123', 'admin123', '12345678'
        ]
        
        if password.lower() in weak_passwords:
            errors.append("使用了常见弱密码，存在严重安全风险")
        
        return errors, warnings
    
    def _validate_charset(self, charset: str, ds_type: DataSourceType) -> List[str]:
        """验证字符集"""
        warnings = []
        
        # 数据库类型特定的字符集建议
        charset_recommendations = {
            DataSourceType.MYSQL: ['utf8mb4', 'utf8'],
            DataSourceType.POSTGRESQL: ['UTF8'],
        }
        
        if ds_type in charset_recommendations:
            recommended = charset_recommendations[ds_type]
            if charset not in recommended:
                warnings.append(f"字符集 '{charset}' 不是 {ds_type.value} 推荐的字符集，推荐使用: {', '.join(recommended)}")
        
        return warnings
    
    def _validate_ssl_config(self, ssl_config) -> Tuple[List[str], List[str]]:
        """验证SSL配置"""
        errors = []
        warnings = []
        
        if ssl_config.cert_file and not ssl_config.key_file:
            errors.append("指定了证书文件但未指定密钥文件")
        
        if ssl_config.key_file and not ssl_config.cert_file:
            errors.append("指定了密钥文件但未指定证书文件")
        
        if ssl_config.verify_mode and ssl_config.verify_mode not in ['CERT_NONE', 'CERT_OPTIONAL', 'CERT_REQUIRED']:
            warnings.append(f"SSL验证模式 '{ssl_config.verify_mode}' 可能不被支持")
        
        return errors, warnings
    
    def _validate_pool_config(self, config: PoolConfig) -> Tuple[List[str], List[str]]:
        """验证连接池配置"""
        errors = []
        warnings = []
        
        # 连接数验证
        if config.min_size < 0:
            errors.append("最小连接数不能为负数")
        
        if config.max_size <= 0:
            errors.append("最大连接数必须大于0")
        
        if config.max_size < config.min_size:
            errors.append("最大连接数必须大于等于最小连接数")
        
        max_pool_size = self._validation_rules["max_connection_pool_size"]
        if config.max_size > max_pool_size:
            warnings.append(f"连接池大小 {config.max_size} 可能过大，建议不超过 {max_pool_size}")
        
        # 超时时间验证
        min_timeout = self._validation_rules["min_connection_timeout"]
        max_timeout = self._validation_rules["max_connection_timeout"]
        
        if not min_timeout <= config.connect_timeout <= max_timeout:
            warnings.append(f"连接超时 {config.connect_timeout}s 可能不合适，建议范围: {min_timeout}-{max_timeout}s")
        
        if config.query_timeout < config.connect_timeout:
            warnings.append("查询超时时间小于连接超时时间，可能导致问题")
        
        # 健康检查验证
        if config.health_check_enabled:
            if config.health_check_interval <= 0:
                errors.append("健康检查间隔必须大于0")
            
            if not config.health_check_query:
                warnings.append("未设置健康检查查询语句")
        
        return errors, warnings
    
    def _validate_datasource_type_specific(self, config: DataSourceConfig) -> Tuple[List[str], List[str]]:
        """数据源类型特定验证"""
        errors = []
        warnings = []
        
        if config.type == DataSourceType.CLICKHOUSE:
            # ClickHouse特定验证
            if config.connection.port == 8123:
                warnings.append("使用HTTP端口8123，建议在生产环境使用原生端口9000")
        
        elif config.type == DataSourceType.MYSQL:
            # MySQL特定验证
            if config.connection.charset not in ['utf8mb4', 'utf8']:
                warnings.append("MySQL建议使用utf8mb4字符集以获得完整Unicode支持")
        
        elif config.type == DataSourceType.POSTGRESQL:
            # PostgreSQL特定验证
            if config.connection.port != 5432:
                warnings.append(f"端口 {config.connection.port} 不是PostgreSQL默认端口5432")
        
        return errors, warnings
    
    def _validate_cross_datasource(self, config: AppConfig) -> Tuple[List[str], List[str], List[str]]:
        """跨数据源验证"""
        errors = []
        warnings = []
        info = []
        
        # 检查重复连接
        connections = {}
        for name, ds_config in config.datasources.items():
            if not ds_config.enabled:
                continue
            
            conn_key = f"{ds_config.connection.host}:{ds_config.connection.port}/{ds_config.connection.database}"
            if conn_key in connections:
                warnings.append(f"数据源 '{name}' 和 '{connections[conn_key]}' 连接到同一个数据库")
            else:
                connections[conn_key] = name
        
        # 检查名称冲突
        names = [name.lower() for name in config.datasources.keys()]
        if len(names) != len(set(names)):
            errors.append("存在重复的数据源名称（不区分大小写）")
        
        # 统计信息
        enabled_count = sum(1 for ds in config.datasources.values() if ds.enabled)
        type_counts = {}
        for ds in config.datasources.values():
            if ds.enabled:
                type_counts[ds.type.value] = type_counts.get(ds.type.value, 0) + 1
        
        info.append(f"已启用 {enabled_count} 个数据源")
        for ds_type, count in type_counts.items():
            info.append(f"{ds_type}: {count} 个")
        
        return errors, warnings, info
    
    def _validate_security(self, config: AppConfig) -> Tuple[List[str], List[str], List[str]]:
        """安全验证"""
        errors = []
        warnings = []
        info = []
        
        if not self.security:
            return errors, warnings, info
        
        # 加密配置验证
        if config.config_encryption_enabled:
            if not self.security.validate_encryption_key():
                errors.append("配置加密密钥强度不足")
            else:
                info.append("配置加密已启用且密钥强度满足要求")
        else:
            warnings.append("配置加密未启用，敏感信息可能存在泄露风险")
        
        # 检查配置中的危险模式
        config_str = str(config.dict())
        for pattern in self.DANGEROUS_PATTERNS:
            if re.search(pattern, config_str):
                warnings.append(f"检测到潜在危险配置模式")
                break
        
        # 安全建议
        recommendations = self.security.get_security_recommendations()
        warnings.extend(recommendations)
        
        return errors, warnings, info
    
    def validate_connection_string(self, connection_string: str) -> Tuple[List[str], List[str]]:
        """验证连接字符串"""
        errors = []
        warnings = []
        
        if not connection_string:
            errors.append("连接字符串不能为空")
            return errors, warnings
        
        try:
            parsed = urlparse(connection_string)
            
            if not parsed.scheme:
                errors.append("连接字符串缺少协议部分")
            
            if not parsed.hostname:
                errors.append("连接字符串缺少主机名")
            
            if parsed.password:
                warnings.append("连接字符串中包含明文密码，存在安全风险")
            
        except Exception as e:
            errors.append(f"连接字符串格式错误: {e}")
        
        return errors, warnings
    
    def get_validation_summary(self, errors: List[str], warnings: List[str], info: List[str]) -> Dict[str, Any]:
        """获取验证摘要"""
        return {
            "validation_passed": len(errors) == 0,
            "error_count": len(errors),
            "warning_count": len(warnings),
            "info_count": len(info),
            "errors": errors,
            "warnings": warnings,
            "info": info,
            "severity": "error" if errors else ("warning" if warnings else "info")
        }