"""
数据源注册表

管理所有配置的数据源，提供数据源查找、状态管理等功能。
Epic 2 Story 2.1 实现。
"""

import asyncio
from typing import Dict, List, Optional, Set
from datetime import datetime, timedelta
from enum import Enum
from dataclasses import dataclass

from .models import DataSourceConfig, DataSourceType, AppConfig
from ..exceptions import DataSourceError
from ..database import ConnectionFactory, PoolManager, ConnectionPool


class DataSourceStatus(str, Enum):
    """数据源状态"""
    UNKNOWN = "unknown"          # 未知状态
    HEALTHY = "healthy"          # 健康
    UNHEALTHY = "unhealthy"      # 不健康
    CONNECTING = "connecting"    # 连接中
    DISCONNECTED = "disconnected"  # 已断开
    ERROR = "error"              # 错误


@dataclass
class DataSourceStats:
    """数据源统计信息"""
    name: str
    status: DataSourceStatus
    last_check: Optional[datetime] = None
    last_error: Optional[str] = None
    connection_count: int = 0
    query_count: int = 0
    error_count: int = 0
    avg_response_time: float = 0.0
    uptime_percentage: float = 100.0


class DataSourceRegistry:
    """数据源注册表"""
    
    def __init__(self, app_config: AppConfig):
        """
        初始化数据源注册表
        
        Args:
            app_config: 应用配置
        """
        self.app_config = app_config
        self._datasources: Dict[str, DataSourceConfig] = {}
        self._stats: Dict[str, DataSourceStats] = {}
        self._pool_manager = PoolManager()  # 连接池管理器
        self._health_check_tasks: Dict[str, asyncio.Task] = {}
        
        # 初始化数据源
        self._initialize_datasources()
    
    def _initialize_datasources(self) -> None:
        """初始化数据源注册"""
        for name, config in self.app_config.datasources.items():
            if config.enabled:
                self.register_datasource(config)
    
    def register_datasource(self, config: DataSourceConfig) -> None:
        """注册数据源"""
        if not config.enabled:
            raise DataSourceError(f"数据源 '{config.name}' 未启用")
        
        self._datasources[config.name] = config
        self._stats[config.name] = DataSourceStats(
            name=config.name,
            status=DataSourceStatus.UNKNOWN
        )
        
        # 启动健康检查（如果启用）
        if config.pool.health_check_enabled:
            self._start_health_check(config.name)
    
    async def initialize_pools(self) -> None:
        """初始化所有支持的数据源连接池"""
        for name, config in self._datasources.items():
            try:
                # 只为支持的数据源类型创建连接池
                if ConnectionFactory.is_supported(config.type):
                    await self._pool_manager.create_pool(name, config)
                    self.update_datasource_status(name, DataSourceStatus.HEALTHY)
                else:
                    # 不支持的类型保持未知状态，但仍注册配置
                    self.update_datasource_status(name, DataSourceStatus.UNKNOWN, 
                                                f"数据源类型 {config.type.value} 暂不支持连接池")
            except Exception as e:
                self.update_datasource_status(name, DataSourceStatus.ERROR, str(e))
    
    def get_connection_pool(self, name: str) -> Optional[ConnectionPool]:
        """获取指定数据源的连接池"""
        return self._pool_manager.get_pool(name)
    
    async def execute_query(self, 
                           datasource_name: str, 
                           query: str, 
                           parameters: Optional[Dict] = None,
                           timeout: float = 30.0) -> any:
        """
        通过指定数据源执行查询
        
        Args:
            datasource_name: 数据源名称
            query: SQL查询
            parameters: 查询参数
            timeout: 超时时间
            
        Returns:
            查询结果
        """
        pool = self.get_connection_pool(datasource_name)
        if not pool:
            raise DataSourceError(f"数据源连接池不可用: {datasource_name}")
        
        try:
            result = await pool.execute_query(query, parameters, timeout)
            self.record_query(datasource_name, 0.1, True)  # 记录成功查询
            return result
        except Exception as e:
            self.record_query(datasource_name, 0.0, False)  # 记录失败查询
            raise
    
    def unregister_datasource(self, name: str) -> bool:
        """注销数据源"""
        if name not in self._datasources:
            return False
        
        # 停止健康检查
        self._stop_health_check(name)
        
        # 清理资源
        if name in self._connections:
            # TODO: 在Epic 3中实现连接关闭
            del self._connections[name]
        
        del self._datasources[name]
        del self._stats[name]
        
        return True
    
    def get_datasource(self, name: str) -> Optional[DataSourceConfig]:
        """获取数据源配置"""
        return self._datasources.get(name)
    
    def get_default_datasource(self) -> Optional[DataSourceConfig]:
        """获取默认数据源"""
        default_name = self.app_config.default_datasource
        if default_name:
            return self.get_datasource(default_name)
        
        # 如果没有设置默认数据源，返回第一个启用的数据源
        if self._datasources:
            return next(iter(self._datasources.values()))
        
        return None
    
    def list_datasources(self, enabled_only: bool = True) -> List[DataSourceConfig]:
        """列出所有数据源"""
        datasources = list(self._datasources.values())
        if enabled_only:
            datasources = [ds for ds in datasources if ds.enabled]
        return datasources
    
    def list_datasources_by_type(self, ds_type: DataSourceType) -> List[DataSourceConfig]:
        """按类型列出数据源"""
        return [ds for ds in self._datasources.values() if ds.type == ds_type]
    
    def find_datasources_by_tags(self, tags: List[str]) -> List[DataSourceConfig]:
        """根据标签查找数据源"""
        result = []
        for ds in self._datasources.values():
            if any(tag in ds.tags for tag in tags):
                result.append(ds)
        return result
    
    def get_datasource_stats(self, name: str) -> Optional[DataSourceStats]:
        """获取数据源统计信息"""
        return self._stats.get(name)
    
    def get_all_stats(self) -> Dict[str, DataSourceStats]:
        """获取所有数据源统计信息"""
        return dict(self._stats)
    
    def update_datasource_status(self, name: str, status: DataSourceStatus, error: Optional[str] = None) -> None:
        """更新数据源状态"""
        if name not in self._stats:
            return
        
        stats = self._stats[name]
        stats.status = status
        stats.last_check = datetime.now()
        
        if error:
            stats.last_error = error
            stats.error_count += 1
        
        # 计算可用性百分比（简化版本）
        if status == DataSourceStatus.HEALTHY:
            stats.uptime_percentage = min(100.0, stats.uptime_percentage + 0.1)
        elif status in [DataSourceStatus.UNHEALTHY, DataSourceStatus.ERROR]:
            stats.uptime_percentage = max(0.0, stats.uptime_percentage - 1.0)
    
    def record_query(self, name: str, response_time: float, success: bool = True) -> None:
        """记录查询统计"""
        if name not in self._stats:
            return
        
        stats = self._stats[name]
        stats.query_count += 1
        
        if not success:
            stats.error_count += 1
        
        # 更新平均响应时间（简化版本）
        if stats.query_count == 1:
            stats.avg_response_time = response_time
        else:
            stats.avg_response_time = (stats.avg_response_time + response_time) / 2
    
    def get_healthy_datasources(self) -> List[str]:
        """获取所有健康的数据源名称"""
        return [name for name, stats in self._stats.items() 
                if stats.status == DataSourceStatus.HEALTHY]
    
    def get_unhealthy_datasources(self) -> List[str]:
        """获取所有不健康的数据源名称"""
        return [name for name, stats in self._stats.items() 
                if stats.status in [DataSourceStatus.UNHEALTHY, DataSourceStatus.ERROR]]
    
    def is_datasource_available(self, name: str) -> bool:
        """检查数据源是否可用"""
        if name not in self._datasources:
            return False
        
        config = self._datasources[name]
        if not config.enabled:
            return False
        
        stats = self._stats.get(name)
        if not stats:
            return False
        
        return stats.status in [DataSourceStatus.HEALTHY, DataSourceStatus.UNKNOWN]
    
    def validate_datasource_config(self, config: DataSourceConfig) -> List[str]:
        """验证数据源配置"""
        errors = []
        
        # 基本验证
        if not config.name:
            errors.append("数据源名称不能为空")
        
        if config.name in self._datasources and self._datasources[config.name] != config:
            errors.append(f"数据源名称 '{config.name}' 已存在")
        
        # 连接配置验证
        connection = config.connection
        if not connection.host:
            errors.append("主机地址不能为空")
        
        if not 1 <= connection.port <= 65535:
            errors.append("端口必须在1-65535范围内")
        
        if not connection.database:
            errors.append("数据库名称不能为空")
        
        if not connection.username:
            errors.append("用户名不能为空")
        
        # 连接池配置验证
        pool = config.pool
        if pool.min_size < 0:
            errors.append("最小连接数不能为负数")
        
        if pool.max_size < pool.min_size:
            errors.append("最大连接数必须大于等于最小连接数")
        
        if pool.connect_timeout <= 0:
            errors.append("连接超时时间必须大于0")
        
        if pool.query_timeout <= 0:
            errors.append("查询超时时间必须大于0")
        
        return errors
    
    def reload_config(self, new_config: AppConfig) -> Dict[str, str]:
        """重载配置"""
        results = {}
        
        # 找出需要更新、添加、删除的数据源
        current_names = set(self._datasources.keys())
        new_names = set(name for name, config in new_config.datasources.items() if config.enabled)
        
        # 删除不再存在的数据源
        for name in current_names - new_names:
            if self.unregister_datasource(name):
                results[name] = "已删除"
        
        # 添加新数据源
        for name in new_names - current_names:
            config = new_config.datasources[name]
            try:
                self.register_datasource(config)
                results[name] = "已添加"
            except Exception as e:
                results[name] = f"添加失败: {e}"
        
        # 更新现有数据源
        for name in current_names & new_names:
            old_config = self._datasources[name]
            new_config_ds = new_config.datasources[name]
            
            if old_config != new_config_ds:
                try:
                    self.unregister_datasource(name)
                    self.register_datasource(new_config_ds)
                    results[name] = "已更新"
                except Exception as e:
                    results[name] = f"更新失败: {e}"
        
        # 更新应用配置
        self.app_config = new_config
        
        return results
    
    def _start_health_check(self, name: str) -> None:
        """启动健康检查任务"""
        if name in self._health_check_tasks:
            return
        
        config = self._datasources.get(name)
        if not config or not config.pool.health_check_enabled:
            return
        
        async def health_check_loop():
            """健康检查循环"""
            while name in self._datasources:
                try:
                    # TODO: 在Epic 3中实现真实的健康检查
                    # 目前模拟健康检查结果
                    await asyncio.sleep(config.pool.health_check_interval)
                    
                    # 模拟检查结果
                    import random
                    is_healthy = random.random() > 0.1  # 90%概率健康
                    
                    if is_healthy:
                        self.update_datasource_status(name, DataSourceStatus.HEALTHY)
                    else:
                        self.update_datasource_status(name, DataSourceStatus.UNHEALTHY, "模拟健康检查失败")
                        
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    self.update_datasource_status(name, DataSourceStatus.ERROR, str(e))
                    await asyncio.sleep(30)  # 错误时等待30秒再重试
        
        # 创建并启动任务
        task = asyncio.create_task(health_check_loop())
        self._health_check_tasks[name] = task
    
    def _stop_health_check(self, name: str) -> None:
        """停止健康检查任务"""
        task = self._health_check_tasks.pop(name, None)
        if task and not task.done():
            task.cancel()
    
    def get_registry_summary(self) -> Dict[str, any]:
        """获取注册表摘要信息"""
        total = len(self._datasources)
        healthy = len(self.get_healthy_datasources())
        unhealthy = len(self.get_unhealthy_datasources())
        
        type_counts = {}
        for ds in self._datasources.values():
            type_counts[ds.type.value] = type_counts.get(ds.type.value, 0) + 1
        
        return {
            "total_datasources": total,
            "healthy_datasources": healthy,
            "unhealthy_datasources": unhealthy,
            "datasource_types": type_counts,
            "default_datasource": self.app_config.default_datasource,
            "health_check_enabled": any(ds.pool.health_check_enabled for ds in self._datasources.values())
        }
    
    async def shutdown(self) -> None:
        """关闭注册表，清理所有资源"""
        # 停止所有健康检查任务
        for name in list(self._health_check_tasks.keys()):
            self._stop_health_check(name)
        
        # 等待所有任务完成
        if self._health_check_tasks:
            await asyncio.gather(*self._health_check_tasks.values(), return_exceptions=True)
        
        # 关闭所有连接池
        await self._pool_manager.close_all()
        
        # 清理状态
        self._datasources.clear()
        self._stats.clear()