"""
API密钥定时任务调度器。

处理密钥过期检查、自动轮换、清理等后台任务。
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional, Callable, List
from dataclasses import dataclass

from .manager import APIKeyManager
from .models import APIKeyStatus
from .exceptions import APIKeyStorageError

# 设置日志
logger = logging.getLogger(__name__)


@dataclass
class ScheduledTask:
    """定时任务配置。"""
    name: str
    func: Callable
    interval: timedelta
    last_run: Optional[datetime] = None
    enabled: bool = True


class APIKeyScheduler:
    """
    API密钥定时任务调度器。
    
    负责执行各种后台任务：
    - 检查和标记过期密钥
    - 清理撤销的密钥
    - 生成使用统计报告
    - 自动轮换即将过期的密钥（可选）
    """
    
    def __init__(self, manager: APIKeyManager):
        """
        初始化调度器。
        
        Args:
            manager: API密钥管理器
        """
        self.manager = manager
        self._running = False
        self._task: Optional[asyncio.Task] = None
        
        # 定义默认任务
        self.tasks: List[ScheduledTask] = [
            ScheduledTask(
                name="cleanup_expired_keys",
                func=self._cleanup_expired_keys,
                interval=timedelta(hours=1)  # 每小时检查一次过期密钥
            ),
            ScheduledTask(
                name="generate_usage_stats", 
                func=self._generate_usage_stats,
                interval=timedelta(hours=6)   # 每6小时生成统计
            ),
            ScheduledTask(
                name="cleanup_old_logs",
                func=self._cleanup_old_logs,
                interval=timedelta(days=1)    # 每天清理旧日志
            )
        ]
    
    async def start(self) -> None:
        """启动调度器。"""
        if self._running:
            logger.warning("Scheduler is already running")
            return
        
        self._running = True
        self._task = asyncio.create_task(self._run_scheduler())
        logger.info("API key scheduler started")
    
    async def stop(self) -> None:
        """停止调度器。"""
        if not self._running:
            return
        
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        
        logger.info("API key scheduler stopped")
    
    async def _run_scheduler(self) -> None:
        """调度器主循环。"""
        logger.info("Starting scheduler main loop")
        
        while self._running:
            try:
                # 检查每个任务是否需要执行
                for task in self.tasks:
                    if not task.enabled:
                        continue
                    
                    now = datetime.utcnow()
                    
                    # 如果任务从未运行过，或者距离上次运行已超过间隔时间
                    if (task.last_run is None or 
                        now - task.last_run >= task.interval):
                        
                        try:
                            logger.debug(f"Running task: {task.name}")
                            await task.func()
                            task.last_run = now
                            logger.debug(f"Task {task.name} completed successfully")
                            
                        except Exception as e:
                            logger.error(f"Task {task.name} failed: {e}")
                
                # 等待一分钟再检查
                await asyncio.sleep(60)
                
            except Exception as e:
                logger.error(f"Scheduler loop error: {e}")
                await asyncio.sleep(60)  # 出错时等待后继续
    
    async def _cleanup_expired_keys(self) -> None:
        """清理过期的密钥任务。"""
        try:
            cleaned_count = await self.manager.cleanup_expired_keys()
            if cleaned_count > 0:
                logger.info(f"Cleaned up {cleaned_count} expired API keys")
        except Exception as e:
            logger.error(f"Failed to cleanup expired keys: {e}")
            raise
    
    async def _generate_usage_stats(self) -> None:
        """生成使用统计任务。"""
        try:
            # 获取所有活跃的API密钥
            keys = await self.manager.list_api_keys(APIKeyStatus.ACTIVE)
            
            total_requests = 0
            total_keys = len(keys)
            
            for key in keys:
                stats = await self.manager.get_usage_stats(key.id)
                if stats:
                    total_requests += stats.total_requests
            
            # 记录统计信息
            logger.info(
                f"Usage stats: {total_keys} active keys, "
                f"{total_requests} total requests"
            )
            
            # 这里可以将统计信息保存到数据库或发送到监控系统
            
        except Exception as e:
            logger.error(f"Failed to generate usage stats: {e}")
            raise
    
    async def _cleanup_old_logs(self) -> None:
        """清理旧日志任务（占位符）。"""
        try:
            # 这里可以实现日志文件清理逻辑
            # 例如删除超过30天的访问日志文件等
            logger.debug("Log cleanup task executed (placeholder)")
            
        except Exception as e:
            logger.error(f"Failed to cleanup old logs: {e}")
            raise
    
    def add_task(self, task: ScheduledTask) -> None:
        """添加自定义任务。"""
        self.tasks.append(task)
        logger.info(f"Added custom task: {task.name}")
    
    def remove_task(self, task_name: str) -> bool:
        """移除任务。"""
        for i, task in enumerate(self.tasks):
            if task.name == task_name:
                del self.tasks[i]
                logger.info(f"Removed task: {task_name}")
                return True
        return False
    
    def enable_task(self, task_name: str) -> bool:
        """启用任务。"""
        for task in self.tasks:
            if task.name == task_name:
                task.enabled = True
                logger.info(f"Enabled task: {task_name}")
                return True
        return False
    
    def disable_task(self, task_name: str) -> bool:
        """禁用任务。"""
        for task in self.tasks:
            if task.name == task_name:
                task.enabled = False
                logger.info(f"Disabled task: {task_name}")
                return True
        return False
    
    def get_task_status(self) -> List[dict]:
        """获取所有任务状态。"""
        status_list = []
        for task in self.tasks:
            status_list.append({
                "name": task.name,
                "enabled": task.enabled,
                "interval": str(task.interval),
                "last_run": task.last_run.isoformat() if task.last_run else None,
                "next_run": (task.last_run + task.interval).isoformat() if task.last_run else "immediate"
            })
        return status_list
    
    async def run_task_now(self, task_name: str) -> bool:
        """立即运行指定任务。"""
        for task in self.tasks:
            if task.name == task_name:
                try:
                    logger.info(f"Manually running task: {task_name}")
                    await task.func()
                    task.last_run = datetime.utcnow()
                    logger.info(f"Task {task_name} completed successfully")
                    return True
                except Exception as e:
                    logger.error(f"Task {task_name} failed: {e}")
                    raise
        return False


class APIKeyRotator:
    """
    API密钥轮换器。
    
    提供自动和手动密钥轮换功能。
    """
    
    def __init__(self, manager: APIKeyManager):
        """
        初始化轮换器。
        
        Args:
            manager: API密钥管理器
        """
        self.manager = manager
    
    async def rotate_key(self, key_id: str, new_expiry_days: int = 365) -> str:
        """
        轮换指定的API密钥。
        
        Args:
            key_id: 要轮换的密钥ID
            new_expiry_days: 新密钥的有效期天数
            
        Returns:
            str: 新生成的API密钥
            
        Raises:
            APIKeyNotFoundError: 密钥不存在
            APIKeyStorageError: 存储操作失败
        """
        # 获取旧密钥
        old_key_response = await self.manager.get_api_key(key_id)
        if not old_key_response:
            from .exceptions import APIKeyNotFoundError
            raise APIKeyNotFoundError(key_id)
        
        # 创建新密钥请求，保持相同的权限和配置
        from .models import APIKeyCreate
        
        create_request = APIKeyCreate(
            name=f"{old_key_response.name}_rotated_{datetime.utcnow().strftime('%Y%m%d')}",
            description=f"Rotated from {old_key_response.name}",
            expires_in_days=new_expiry_days,
            permissions=old_key_response.permissions,
            allowed_ips=old_key_response.allowed_ips,
            allowed_origins=old_key_response.allowed_origins,
            rate_limit=old_key_response.rate_limit,
            metadata={
                **old_key_response.metadata,
                "rotated_from": key_id,
                "rotation_date": datetime.utcnow().isoformat()
            }
        )
        
        # 创建新密钥
        new_key_response = await self.manager.create_api_key(create_request)
        
        # 撤销旧密钥
        await self.manager.revoke_api_key(key_id)
        
        logger.info(f"API key rotated: {key_id} -> {new_key_response.id}")
        
        return new_key_response.api_key
    
    async def auto_rotate_expiring_keys(self, days_before_expiry: int = 7) -> List[dict]:
        """
        自动轮换即将过期的密钥。
        
        Args:
            days_before_expiry: 在过期前多少天进行轮换
            
        Returns:
            List[dict]: 轮换结果列表
        """
        cutoff_date = datetime.utcnow() + timedelta(days=days_before_expiry)
        
        # 获取所有活跃的密钥
        keys = await self.manager.list_api_keys(APIKeyStatus.ACTIVE)
        
        rotation_results = []
        
        for key in keys:
            # 检查是否即将过期
            if key.expires_at and key.expires_at <= cutoff_date:
                try:
                    new_api_key = await self.rotate_key(key.id)
                    
                    rotation_results.append({
                        "old_key_id": key.id,
                        "old_key_name": key.name,
                        "new_api_key": new_api_key[:16] + "...",  # 只显示前缀
                        "status": "success",
                        "rotated_at": datetime.utcnow().isoformat()
                    })
                    
                except Exception as e:
                    rotation_results.append({
                        "old_key_id": key.id,
                        "old_key_name": key.name,
                        "status": "failed",
                        "error": str(e),
                        "attempted_at": datetime.utcnow().isoformat()
                    })
        
        if rotation_results:
            logger.info(f"Auto-rotated {len(rotation_results)} keys")
        
        return rotation_results


# 全局调度器实例
_global_scheduler: Optional[APIKeyScheduler] = None


def get_scheduler() -> Optional[APIKeyScheduler]:
    """获取全局调度器实例。"""
    return _global_scheduler


def initialize_scheduler(manager: APIKeyManager) -> APIKeyScheduler:
    """
    初始化全局调度器。
    
    Args:
        manager: API密钥管理器
        
    Returns:
        APIKeyScheduler: 调度器实例
    """
    global _global_scheduler
    _global_scheduler = APIKeyScheduler(manager)
    return _global_scheduler


async def start_scheduler() -> None:
    """启动全局调度器。"""
    if _global_scheduler:
        await _global_scheduler.start()


async def stop_scheduler() -> None:
    """停止全局调度器。"""
    if _global_scheduler:
        await _global_scheduler.stop()