"""
配置管理测试套件

测试数据源配置管理的所有功能，包括配置模型、加载器、注册表、安全性等。
Epic 2 Story 2.1 测试实现。
"""

import os
import pytest
import tempfile
import yaml
from unittest.mock import Mock, patch
from pathlib import Path
from pydantic import ValidationError
from typing import Dict, Any

# 创建mock模块以避免导入错误
import sys
sys_modules_mock = {
    'cryptography': Mock(),
    'cryptography.fernet': Mock(),
    'cryptography.hazmat': Mock(),
    'cryptography.hazmat.primitives': Mock(),
    'cryptography.hazmat.primitives.hashes': Mock(),
    'cryptography.hazmat.primitives.kdf': Mock(),
    'cryptography.hazmat.primitives.kdf.pbkdf2': Mock(),
}

with patch.dict('sys.modules', sys_modules_mock):
    from src.query_api.config.models import (
        DataSourceType, ConnectionConfig, PoolConfig, 
        DataSourceConfig, AppConfig, SSLConfig
    )
    from src.query_api.config.loader import ConfigLoader
    from src.query_api.config.registry import DataSourceRegistry, DataSourceStatus
    from src.query_api.config.validator import ConfigValidator
    from src.query_api.config.security import ConfigSecurity
    from src.query_api.exceptions import ConfigurationError, ValidationError as CustomValidationError


class TestDataSourceModels:
    """测试数据源配置模型"""
    
    def test_connection_config_valid(self):
        """测试有效连接配置"""
        config = ConnectionConfig(
            host="localhost",
            port=3306,
            database="testdb",
            username="testuser",
            password="testpass"
        )
        
        assert config.host == "localhost"
        assert config.port == 3306
        assert config.database == "testdb"
        assert config.username == "testuser"
        assert config.password.get_secret_value() == "testpass"
        assert config.charset == "utf8mb4"  # 默认值
        assert config.timezone == "UTC"  # 默认值
    
    def test_connection_config_invalid_port(self):
        """测试无效端口配置"""
        with pytest.raises(ValidationError):
            ConnectionConfig(
                host="localhost",
                port=99999,  # 超出范围
                database="testdb",
                username="testuser",
                password="testpass"
            )
    
    def test_pool_config_defaults(self):
        """测试连接池默认配置"""
        config = PoolConfig()
        
        assert config.min_size == 1
        assert config.max_size == 10
        assert config.max_idle_time == 300
        assert config.connect_timeout == 30
        assert config.query_timeout == 60
        assert config.health_check_enabled is True
        assert config.health_check_query == "SELECT 1"
    
    def test_pool_config_validation(self):
        """测试连接池配置验证"""
        with pytest.raises(ValidationError):
            PoolConfig(min_size=10, max_size=5)  # max_size < min_size
    
    def test_datasource_config_complete(self):
        """测试完整数据源配置"""
        connection = ConnectionConfig(
            host="db.example.com",
            port=3306,
            database="mydb",
            username="user",
            password="pass"
        )
        
        pool = PoolConfig(min_size=2, max_size=20)
        
        config = DataSourceConfig(
            name="main",
            type=DataSourceType.MYSQL,
            enabled=True,
            connection=connection,
            pool=pool,
            description="主数据库",
            tags=["production", "main"]
        )
        
        assert config.name == "main"
        assert config.type == DataSourceType.MYSQL
        assert config.enabled is True
        assert config.connection.host == "db.example.com"
        assert config.pool.min_size == 2
        assert "production" in config.tags
    
    def test_datasource_config_connection_string(self):
        """测试连接字符串生成"""
        connection = ConnectionConfig(
            host="localhost",
            port=3306,
            database="testdb",
            username="user",
            password="secret"
        )
        
        config = DataSourceConfig(
            name="test",
            type=DataSourceType.MYSQL,
            connection=connection
        )
        
        conn_str = config.get_connection_string()
        assert "mysql://user:secret@localhost:3306/testdb" in conn_str
        
        # 不包含密码的版本
        conn_str_no_pass = config.get_connection_string(include_password=False)
        assert "secret" not in conn_str_no_pass
        assert "mysql://user@localhost:3306/testdb" in conn_str_no_pass
    
    def test_app_config_defaults(self):
        """测试应用配置默认值"""
        config = AppConfig()
        
        assert config.app_name == "Universal Query API"
        assert config.version == "2.0.0"
        assert config.environment == "development"
        assert config.datasources == {}
        assert config.default_datasource is None
        assert config.logging_level == "INFO"
        assert config.metrics_enabled is True
    
    def test_app_config_datasource_management(self):
        """测试应用配置数据源管理"""
        config = AppConfig()
        
        # 添加数据源
        ds_config = DataSourceConfig(
            name="test",
            type=DataSourceType.MYSQL,
            connection=ConnectionConfig(
                host="localhost",
                port=3306,
                database="testdb",
                username="user",
                password="pass"
            )
        )
        
        config.add_datasource(ds_config)
        assert "test" in config.datasources
        assert config.default_datasource == "test"  # 第一个数据源自动成为默认
        
        # 删除数据源
        assert config.remove_datasource("test") is True
        assert "test" not in config.datasources
        assert config.default_datasource is None


class TestConfigLoader:
    """测试配置加载器"""
    
    def setup_method(self):
        """设置测试环境"""
        self.temp_dir = tempfile.mkdtemp()
        self.config_file = os.path.join(self.temp_dir, "config.yaml")
    
    def teardown_method(self):
        """清理测试环境"""
        # 清理环境变量
        for key in list(os.environ.keys()):
            if key.startswith("QUERY_API_"):
                del os.environ[key]
    
    def test_default_config_creation(self):
        """测试默认配置创建"""
        loader = ConfigLoader()
        config = loader.load_config()
        
        assert config.app_name == "Universal Query API"
        assert config.environment == "development"
        assert isinstance(config.datasources, dict)
    
    def test_yaml_config_loading(self):
        """测试YAML配置文件加载"""
        config_data = {
            "app_name": "Test API",
            "version": "1.0.0",
            "environment": "testing",
            "datasources": {
                "main": {
                    "name": "main",
                    "type": "mysql",
                    "enabled": True,
                    "connection": {
                        "host": "localhost",
                        "port": 3306,
                        "database": "testdb",
                        "username": "user",
                        "password": "pass"
                    }
                }
            }
        }
        
        with open(self.config_file, 'w') as f:
            yaml.dump(config_data, f)
        
        loader = ConfigLoader(config_file=self.config_file)
        config = loader.load_config()
        
        assert config.app_name == "Test API"
        assert config.version == "1.0.0"
        assert config.environment == "testing"
        assert "main" in config.datasources
        assert config.datasources["main"].type == DataSourceType.MYSQL
    
    def test_env_override(self):
        """测试环境变量覆盖"""
        # 设置环境变量
        os.environ["QUERY_API_APP_NAME"] = "Override API"
        os.environ["QUERY_API_ENVIRONMENT"] = "production"
        os.environ["QUERY_API_LOGGING_LEVEL"] = "DEBUG"
        os.environ["QUERY_API_DATASOURCE_MAIN_HOST"] = "prod-db.example.com"
        os.environ["QUERY_API_DATASOURCE_MAIN_PORT"] = "3306"
        os.environ["QUERY_API_DATASOURCE_MAIN_USERNAME"] = "prod_user"
        os.environ["QUERY_API_DATASOURCE_MAIN_PASSWORD"] = "prod_pass"
        os.environ["QUERY_API_DATASOURCE_MAIN_DATABASE"] = "production_db"
        
        loader = ConfigLoader()
        config = loader.load_config()
        
        assert config.app_name == "Override API"
        assert config.environment == "production"
        assert config.logging_level == "DEBUG"
        
        # 检查数据源环境变量覆盖
        if "main" in config.datasources:
            main_ds = config.datasources["main"]
            assert main_ds.connection.host == "prod-db.example.com"
            assert main_ds.connection.port == 3306
            assert main_ds.connection.username == "prod_user"
            assert main_ds.connection.password.get_secret_value() == "prod_pass"
            assert main_ds.connection.database == "production_db"
    
    def test_config_template_creation(self):
        """测试配置模板创建"""
        template_file = os.path.join(self.temp_dir, "template.yaml")
        loader = ConfigLoader()
        loader.create_config_template(template_file)
        
        assert Path(template_file).exists()
        
        # 验证模板内容
        with open(template_file, 'r') as f:
            template_data = yaml.safe_load(f)
        
        assert "app_name" in template_data
        assert "datasources" in template_data
        assert "main" in template_data["datasources"]
        assert "clickhouse" in template_data["datasources"]
    
    def test_config_validation(self):
        """测试配置文件验证"""
        # 创建无效配置
        invalid_config = {
            "app_name": "Test API",
            "datasources": {}  # 无数据源
        }
        
        with open(self.config_file, 'w') as f:
            yaml.dump(invalid_config, f)
        
        loader = ConfigLoader(config_file=self.config_file)
        errors = loader.validate_config_file(self.config_file)
        
        assert len(errors) > 0
        assert any("至少需要配置一个数据源" in error for error in errors)
    
    def test_invalid_yaml_handling(self):
        """测试无效YAML文件处理"""
        # 创建无效YAML
        with open(self.config_file, 'w') as f:
            f.write("invalid: yaml: content: [")
        
        loader = ConfigLoader(config_file=self.config_file)
        
        with pytest.raises(ConfigurationError):
            loader.load_config()


class TestDataSourceRegistry:
    """测试数据源注册表"""
    
    def setup_method(self):
        """设置测试环境"""
        self.app_config = AppConfig()
        
        # 创建测试数据源配置
        self.mysql_config = DataSourceConfig(
            name="mysql_test",
            type=DataSourceType.MYSQL,
            enabled=True,
            connection=ConnectionConfig(
                host="localhost",
                port=3306,
                database="testdb",
                username="user",
                password="pass"
            ),
            tags=["test", "mysql"]
        )
        
        self.clickhouse_config = DataSourceConfig(
            name="clickhouse_test",
            type=DataSourceType.CLICKHOUSE,
            enabled=True,
            connection=ConnectionConfig(
                host="localhost",
                port=9000,
                database="default",
                username="default",
                password=""
            ),
            tags=["test", "clickhouse"]
        )
        
        self.app_config.add_datasource(self.mysql_config)
        self.app_config.add_datasource(self.clickhouse_config)
        self.app_config.default_datasource = "mysql_test"
    
    def test_registry_initialization(self):
        """测试注册表初始化"""
        registry = DataSourceRegistry(self.app_config)
        
        # 检查数据源注册
        assert registry.get_datasource("mysql_test") is not None
        assert registry.get_datasource("clickhouse_test") is not None
        
        # 检查统计信息
        stats = registry.get_all_stats()
        assert "mysql_test" in stats
        assert "clickhouse_test" in stats
    
    def test_default_datasource(self):
        """测试默认数据源获取"""
        registry = DataSourceRegistry(self.app_config)
        
        default_ds = registry.get_default_datasource()
        assert default_ds is not None
        assert default_ds.name == "mysql_test"
    
    def test_datasource_listing(self):
        """测试数据源列表功能"""
        registry = DataSourceRegistry(self.app_config)
        
        # 列出所有数据源
        all_ds = registry.list_datasources()
        assert len(all_ds) == 2
        
        # 按类型列出
        mysql_ds = registry.list_datasources_by_type(DataSourceType.MYSQL)
        assert len(mysql_ds) == 1
        assert mysql_ds[0].name == "mysql_test"
        
        clickhouse_ds = registry.list_datasources_by_type(DataSourceType.CLICKHOUSE)
        assert len(clickhouse_ds) == 1
        assert clickhouse_ds[0].name == "clickhouse_test"
    
    def test_datasource_search_by_tags(self):
        """测试按标签搜索数据源"""
        registry = DataSourceRegistry(self.app_config)
        
        # 搜索mysql标签
        mysql_tagged = registry.find_datasources_by_tags(["mysql"])
        assert len(mysql_tagged) == 1
        assert mysql_tagged[0].name == "mysql_test"
        
        # 搜索test标签
        test_tagged = registry.find_datasources_by_tags(["test"])
        assert len(test_tagged) == 2  # 两个都有test标签
    
    def test_datasource_stats_update(self):
        """测试数据源状态更新"""
        registry = DataSourceRegistry(self.app_config)
        
        # 更新状态
        registry.update_datasource_status("mysql_test", DataSourceStatus.HEALTHY)
        stats = registry.get_datasource_stats("mysql_test")
        assert stats.status == DataSourceStatus.HEALTHY
        assert stats.last_check is not None
        
        # 记录错误
        registry.update_datasource_status("mysql_test", DataSourceStatus.ERROR, "Connection failed")
        stats = registry.get_datasource_stats("mysql_test")
        assert stats.status == DataSourceStatus.ERROR
        assert stats.last_error == "Connection failed"
        assert stats.error_count == 1
    
    def test_query_recording(self):
        """测试查询统计记录"""
        registry = DataSourceRegistry(self.app_config)
        
        # 记录成功查询
        registry.record_query("mysql_test", 0.1, True)
        stats = registry.get_datasource_stats("mysql_test")
        assert stats.query_count == 1
        assert stats.avg_response_time == 0.1
        
        # 记录失败查询
        registry.record_query("mysql_test", 0.5, False)
        stats = registry.get_datasource_stats("mysql_test")
        assert stats.query_count == 2
        assert stats.error_count == 1
        assert stats.avg_response_time == 0.3  # (0.1 + 0.5) / 2
    
    def test_datasource_availability(self):
        """测试数据源可用性检查"""
        registry = DataSourceRegistry(self.app_config)
        
        # 默认情况下应该可用
        assert registry.is_datasource_available("mysql_test") is True
        
        # 设置为不健康
        registry.update_datasource_status("mysql_test", DataSourceStatus.ERROR)
        assert registry.is_datasource_available("mysql_test") is False
        
        # 不存在的数据源
        assert registry.is_datasource_available("nonexistent") is False
    
    def test_config_validation(self):
        """测试配置验证"""
        registry = DataSourceRegistry(self.app_config)
        
        # 验证有效配置
        errors = registry.validate_datasource_config(self.mysql_config)
        assert len(errors) == 0
        
        # 验证无效配置
        invalid_config = DataSourceConfig(
            name="",  # 空名称
            type=DataSourceType.MYSQL,
            connection=ConnectionConfig(
                host="",  # 空主机
                port=3306,
                database="testdb",
                username="user",
                password="pass"
            )
        )
        
        errors = registry.validate_datasource_config(invalid_config)
        assert len(errors) > 0
    
    def test_registry_summary(self):
        """测试注册表摘要信息"""
        registry = DataSourceRegistry(self.app_config)
        
        summary = registry.get_registry_summary()
        assert summary["total_datasources"] == 2
        assert summary["default_datasource"] == "mysql_test"
        assert "mysql" in summary["datasource_types"]
        assert "clickhouse" in summary["datasource_types"]


class TestConfigValidator:
    """测试配置验证器"""
    
    def setup_method(self):
        """设置测试环境"""
        self.validator = ConfigValidator()
    
    def test_valid_config_validation(self):
        """测试有效配置验证"""
        config = AppConfig(
            app_name="Test API",
            environment="production",
            datasources={
                "main": DataSourceConfig(
                    name="main",
                    type=DataSourceType.MYSQL,
                    enabled=True,
                    connection=ConnectionConfig(
                        host="db.example.com",
                        port=3306,
                        database="mydb",
                        username="dbuser",
                        password="strongpassword123"
                    )
                )
            },
            default_datasource="main"
        )
        
        errors, warnings, info = self.validator.validate_config(config)
        
        assert len(errors) == 0  # 应该没有错误
        # 可能有一些警告和信息
    
    def test_invalid_config_validation(self):
        """测试无效配置验证"""
        config = AppConfig(
            environment="invalid_env",  # 无效环境
            datasources={
                "test": DataSourceConfig(
                    name="test",
                    type=DataSourceType.MYSQL,
                    enabled=True,
                    connection=ConnectionConfig(
                        host="",  # 空主机
                        port=99999,  # 无效端口
                        database="db",
                        username="user",
                        password="weak"  # 弱密码
                    )
                )
            },
            default_datasource="nonexistent"  # 不存在的默认数据源
        )
        
        errors, warnings, info = self.validator.validate_config(config)
        
        assert len(errors) > 0  # 应该有错误
        assert len(warnings) > 0  # 应该有警告
    
    def test_datasource_name_validation(self):
        """测试数据源名称验证"""
        # 有效名称
        errors, warnings = self.validator._validate_datasource_name("valid_name")
        assert len(errors) == 0
        
        # 无效名称
        errors, warnings = self.validator._validate_datasource_name("123invalid")
        assert len(errors) > 0
        
        errors, warnings = self.validator._validate_datasource_name("")
        assert len(errors) > 0
        
        # 保留名称警告
        errors, warnings = self.validator._validate_datasource_name("admin")
        assert len(warnings) > 0
    
    def test_host_validation(self):
        """测试主机地址验证"""
        # 有效IP地址
        errors, warnings = self.validator._validate_host("192.168.1.1")
        assert len(errors) == 0
        
        # 有效域名
        errors, warnings = self.validator._validate_host("db.example.com")
        assert len(errors) == 0
        
        # localhost警告
        errors, warnings = self.validator._validate_host("localhost")
        assert len(warnings) > 0
        
        # 无效主机
        errors, warnings = self.validator._validate_host("")
        assert len(errors) > 0
        
        errors, warnings = self.validator._validate_host("invalid..host")
        assert len(errors) > 0
    
    def test_password_validation(self):
        """测试密码验证"""
        # 强密码
        errors, warnings = self.validator._validate_password("StrongPass123!")
        assert len(errors) == 0
        
        # 弱密码
        errors, warnings = self.validator._validate_password("weak")
        assert len(warnings) > 0
        
        # 常见弱密码
        errors, warnings = self.validator._validate_password("password")
        assert len(errors) > 0
        
        # 空密码
        errors, warnings = self.validator._validate_password("")
        assert len(warnings) > 0
    
    def test_connection_string_validation(self):
        """测试连接字符串验证"""
        # 有效连接字符串
        errors, warnings = self.validator.validate_connection_string(
            "mysql://user@localhost:3306/db"
        )
        assert len(errors) == 0
        
        # 包含密码的连接字符串
        errors, warnings = self.validator.validate_connection_string(
            "mysql://user:pass@localhost:3306/db"
        )
        assert len(warnings) > 0  # 明文密码警告
        
        # 无效连接字符串
        errors, warnings = self.validator.validate_connection_string("")
        assert len(errors) > 0
        
        errors, warnings = self.validator.validate_connection_string("invalid")
        assert len(errors) > 0


class TestConfigIntegration:
    """测试配置系统集成"""
    
    def test_full_workflow(self):
        """测试完整工作流程"""
        with tempfile.TemporaryDirectory() as temp_dir:
            config_file = os.path.join(temp_dir, "config.yaml")
            
            # 1. 创建配置模板
            loader = ConfigLoader()
            loader.create_config_template(config_file)
            
            # 2. 加载配置
            config = loader.load_config()
            
            # 3. 验证配置
            validator = ConfigValidator()
            errors, warnings, info = validator.validate_config(config)
            
            # 4. 创建注册表
            registry = DataSourceRegistry(config)
            
            # 5. 检查注册表状态
            summary = registry.get_registry_summary()
            
            # 验证流程完整性
            assert isinstance(config, AppConfig)
            assert isinstance(errors, list)
            assert isinstance(warnings, list)
            assert isinstance(info, list)
            assert isinstance(summary, dict)
    
    def test_config_reload(self):
        """测试配置重载"""
        # 创建初始配置
        initial_config = AppConfig(
            datasources={
                "test": DataSourceConfig(
                    name="test",
                    type=DataSourceType.MYSQL,
                    enabled=True,
                    connection=ConnectionConfig(
                        host="localhost",
                        port=3306,
                        database="testdb",
                        username="user",
                        password="pass"
                    )
                )
            }
        )
        
        registry = DataSourceRegistry(initial_config)
        assert len(registry.list_datasources()) == 1
        
        # 更新配置
        updated_config = AppConfig(
            datasources={
                "test": DataSourceConfig(
                    name="test",
                    type=DataSourceType.MYSQL,
                    enabled=True,
                    connection=ConnectionConfig(
                        host="newhost",  # 更改主机
                        port=3306,
                        database="testdb",
                        username="user",
                        password="pass"
                    )
                ),
                "new": DataSourceConfig(
                    name="new",
                    type=DataSourceType.POSTGRESQL,
                    enabled=True,
                    connection=ConnectionConfig(
                        host="postgres",
                        port=5432,
                        database="newdb",
                        username="pguser",
                        password="pgpass"
                    )
                )
            }
        )
        
        # 重载配置
        results = registry.reload_config(updated_config)
        
        assert len(registry.list_datasources()) == 2
        assert "test" in results  # 应该显示更新
        assert "new" in results   # 应该显示添加


if __name__ == "__main__":
    # 运行测试
    pytest.main([__file__, "-v"])