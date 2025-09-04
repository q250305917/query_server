"""
优雅关闭处理模块

实现应用的优雅关闭，确保：
1. 正在处理的请求能够完成
2. 数据库连接正确关闭
3. 缓存连接正确清理
4. 资源正确释放
"""

import asyncio
import signal
import sys
from contextlib import asynccontextmanager
from typing import Optional, Set, Callable
import logging

logger = logging.getLogger(__name__)


class GracefulShutdownHandler:
    """优雅关闭处理器"""
    
    def __init__(self, timeout: int = 30):
        """
        初始化优雅关闭处理器
        
        Args:
            timeout: 关闭超时时间（秒）
        """
        self.timeout = timeout
        self.shutdown_event = asyncio.Event()
        self.cleanup_tasks: Set[Callable] = set()
        self._original_handlers = {}
        
    def register_cleanup_task(self, task: Callable):
        """
        注册清理任务
        
        Args:
            task: 清理任务函数
        """
        self.cleanup_tasks.add(task)
        logger.debug(f"Registered cleanup task: {task.__name__}")
        
    def unregister_cleanup_task(self, task: Callable):
        """
        注销清理任务
        
        Args:
            task: 清理任务函数
        """
        self.cleanup_tasks.discard(task)
        logger.debug(f"Unregistered cleanup task: {task.__name__}")
        
    def _signal_handler(self, signum, frame):
        """
        信号处理函数
        
        Args:
            signum: 信号编号
            frame: 当前栈帧
        """
        signal_name = signal.Signals(signum).name
        logger.info(f"Received signal {signal_name} ({signum})")
        
        # 设置关闭事件
        self.shutdown_event.set()
        
        # 恢复默认信号处理
        self._restore_signal_handlers()
        
    def setup_signal_handlers(self):
        """设置信号处理器"""
        # 保存原始信号处理器
        self._original_handlers[signal.SIGTERM] = signal.signal(
            signal.SIGTERM, self._signal_handler
        )
        self._original_handlers[signal.SIGINT] = signal.signal(
            signal.SIGINT, self._signal_handler
        )
        
        # Windows不支持SIGHUP
        if hasattr(signal, 'SIGHUP'):
            self._original_handlers[signal.SIGHUP] = signal.signal(
                signal.SIGHUP, self._signal_handler
            )
            
        logger.info("Signal handlers configured for graceful shutdown")
        
    def _restore_signal_handlers(self):
        """恢复原始信号处理器"""
        for sig, handler in self._original_handlers.items():
            signal.signal(sig, handler)
            
    async def wait_for_shutdown(self):
        """等待关闭信号"""
        await self.shutdown_event.wait()
        
    async def cleanup(self):
        """
        执行清理任务
        """
        logger.info(f"Starting graceful shutdown (timeout: {self.timeout}s)")
        
        # 创建所有清理任务
        tasks = []
        for cleanup_task in self.cleanup_tasks:
            if asyncio.iscoroutinefunction(cleanup_task):
                tasks.append(asyncio.create_task(cleanup_task()))
            else:
                # 同步函数包装为异步
                async def wrapper(func=cleanup_task):
                    return func()
                tasks.append(asyncio.create_task(wrapper()))
                
        if tasks:
            # 等待所有清理任务完成或超时
            try:
                await asyncio.wait_for(
                    asyncio.gather(*tasks, return_exceptions=True),
                    timeout=self.timeout
                )
                logger.info("All cleanup tasks completed successfully")
            except asyncio.TimeoutError:
                logger.warning(f"Cleanup tasks timed out after {self.timeout}s")
                # 取消未完成的任务
                for task in tasks:
                    if not task.done():
                        task.cancel()
                        
        logger.info("Graceful shutdown completed")


# 全局实例
shutdown_handler = GracefulShutdownHandler()


@asynccontextmanager
async def lifespan_context(app):
    """
    FastAPI生命周期上下文管理器
    
    Args:
        app: FastAPI应用实例
    """
    # 启动时
    logger.info("Application startup")
    shutdown_handler.setup_signal_handlers()
    
    # 注册清理任务（从app中获取）
    if hasattr(app, 'cleanup_tasks'):
        for task in app.cleanup_tasks:
            shutdown_handler.register_cleanup_task(task)
    
    yield
    
    # 关闭时
    logger.info("Application shutdown")
    await shutdown_handler.cleanup()


async def wait_for_shutdown():
    """
    等待关闭信号的便捷函数
    """
    await shutdown_handler.wait_for_shutdown()


def register_cleanup(func: Callable):
    """
    装饰器：注册清理函数
    
    Example:
        @register_cleanup
        async def cleanup_database():
            await db.close()
    """
    shutdown_handler.register_cleanup_task(func)
    return func