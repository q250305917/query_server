"""
错误监控和统计系统

提供实时错误监控、统计收集、告警管理等功能。
Epic 2 Story 2.5 实现。
"""

import asyncio
import time
import json
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Callable, Union
from enum import Enum
from collections import defaultdict, deque
from datetime import datetime, timedelta

from .exceptions import ResilienceException, ErrorSeverity, ErrorCategory

logger = logging.getLogger(__name__)


class AlertLevel(str, Enum):
    """告警级别"""
    INFO = "info"
    WARNING = "warning"  
    ERROR = "error"
    CRITICAL = "critical"


class AlertType(str, Enum):
    """告警类型"""
    ERROR_RATE = "error_rate"
    ERROR_COUNT = "error_count"
    CIRCUIT_BREAKER = "circuit_breaker"
    DEGRADATION = "degradation"
    SYSTEM_HEALTH = "system_health"
    PERFORMANCE = "performance"


@dataclass
class ErrorEvent:
    """错误事件"""
    timestamp: float
    error_id: str
    error_code: str
    category: str
    severity: str
    service_name: Optional[str] = None
    operation_name: Optional[str] = None
    message: str = ""
    context: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'timestamp': self.timestamp,
            'error_id': self.error_id,
            'error_code': self.error_code,
            'category': self.category,
            'severity': self.severity,
            'service_name': self.service_name,
            'operation_name': self.operation_name,
            'message': self.message,
            'context': self.context
        }


@dataclass
class AlertRule:
    """告警规则"""
    name: str
    alert_type: AlertType
    level: AlertLevel
    threshold: float
    window_seconds: int = 300  # 5分钟窗口
    enabled: bool = True
    conditions: Dict[str, Any] = field(default_factory=dict)
    
    def matches(self, metric_value: float, context: Dict[str, Any]) -> bool:
        """检查是否匹配告警条件"""
        if not self.enabled:
            return False
        
        # 基础阈值检查
        if metric_value < self.threshold:
            return False
        
        # 检查额外条件
        for key, expected_value in self.conditions.items():
            if key not in context or context[key] != expected_value:
                return False
        
        return True


@dataclass 
class Alert:
    """告警信息"""
    id: str
    rule_name: str
    level: AlertLevel
    alert_type: AlertType
    message: str
    metric_value: float
    threshold: float
    timestamp: float = field(default_factory=time.time)
    context: Dict[str, Any] = field(default_factory=dict)
    resolved: bool = False
    resolved_at: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'id': self.id,
            'rule_name': self.rule_name,
            'level': self.level.value,
            'alert_type': self.alert_type.value,
            'message': self.message,
            'metric_value': self.metric_value,
            'threshold': self.threshold,
            'timestamp': self.timestamp,
            'context': self.context,
            'resolved': self.resolved,
            'resolved_at': self.resolved_at
        }


class ErrorStats:
    """错误统计"""
    
    def __init__(self, window_size: int = 3600):  # 1小时窗口
        self.window_size = window_size
        
        # 错误事件队列
        self._error_events: deque = deque()
        
        # 统计计数器
        self._total_errors = 0
        self._error_by_code: Dict[str, int] = defaultdict(int)
        self._error_by_category: Dict[str, int] = defaultdict(int)
        self._error_by_severity: Dict[str, int] = defaultdict(int)
        self._error_by_service: Dict[str, int] = defaultdict(int)
        
        # 性能指标
        self._response_times: List[float] = []
        self._success_count = 0
        self._total_requests = 0
        
        self._last_cleanup = time.time()
    
    def record_error(self, event: ErrorEvent) -> None:
        """记录错误事件"""
        self._error_events.append(event)
        self._total_errors += 1
        
        # 更新分类统计
        self._error_by_code[event.error_code] += 1
        self._error_by_category[event.category] += 1
        self._error_by_severity[event.severity] += 1
        
        if event.service_name:
            self._error_by_service[event.service_name] += 1
        
        # 清理过期数据
        self._cleanup_if_needed()
        
        logger.debug(f"记录错误事件: {event.error_code}")
    
    def record_success(self, response_time: float = 0.0) -> None:
        """记录成功请求"""
        self._success_count += 1
        self._total_requests += 1
        
        if response_time > 0:
            self._response_times.append(response_time)
            
            # 限制响应时间列表大小
            if len(self._response_times) > 10000:
                self._response_times = self._response_times[-5000:]
    
    def record_request(self) -> None:
        """记录总请求数"""
        self._total_requests += 1
    
    def get_error_rate(self) -> float:
        """获取错误率"""
        if self._total_requests == 0:
            return 0.0
        return len(self._error_events) / self._total_requests
    
    def get_error_count(self, window_seconds: Optional[int] = None) -> int:
        """获取错误数量"""
        if not window_seconds:
            return len(self._error_events)
        
        cutoff = time.time() - window_seconds
        return sum(1 for event in self._error_events if event.timestamp > cutoff)
    
    def get_errors_by_category(self) -> Dict[str, int]:
        """按类别获取错误统计"""
        # 重新计算基于时间窗口的统计
        cutoff = time.time() - self.window_size
        result = defaultdict(int)
        
        for event in self._error_events:
            if event.timestamp > cutoff:
                result[event.category] += 1
        
        return dict(result)
    
    def get_errors_by_severity(self) -> Dict[str, int]:
        """按严重程度获取错误统计"""
        cutoff = time.time() - self.window_size
        result = defaultdict(int)
        
        for event in self._error_events:
            if event.timestamp > cutoff:
                result[event.severity] += 1
        
        return dict(result)
    
    def get_top_errors(self, limit: int = 10) -> List[Dict[str, Any]]:
        """获取最多的错误类型"""
        cutoff = time.time() - self.window_size
        error_counts = defaultdict(int)
        error_details = {}
        
        for event in self._error_events:
            if event.timestamp > cutoff:
                key = f"{event.error_code}:{event.message}"
                error_counts[key] += 1
                if key not in error_details:
                    error_details[key] = {
                        'error_code': event.error_code,
                        'message': event.message,
                        'category': event.category,
                        'severity': event.severity,
                        'count': 0
                    }
        
        # 更新计数
        for key, count in error_counts.items():
            error_details[key]['count'] = count
        
        # 排序并返回前N个
        sorted_errors = sorted(
            error_details.values(),
            key=lambda x: x['count'],
            reverse=True
        )
        
        return sorted_errors[:limit]
    
    def get_avg_response_time(self) -> float:
        """获取平均响应时间"""
        if not self._response_times:
            return 0.0
        return sum(self._response_times) / len(self._response_times)
    
    def get_p95_response_time(self) -> float:
        """获取95分位响应时间"""
        if not self._response_times:
            return 0.0
        
        sorted_times = sorted(self._response_times)
        index = int(len(sorted_times) * 0.95)
        return sorted_times[index]
    
    def get_summary(self) -> Dict[str, Any]:
        """获取统计摘要"""
        current_time = time.time()
        cutoff = current_time - self.window_size
        
        recent_errors = [e for e in self._error_events if e.timestamp > cutoff]
        
        return {
            'timestamp': current_time,
            'window_size': self.window_size,
            'total_requests': self._total_requests,
            'total_errors': len(recent_errors),
            'error_rate': self.get_error_rate(),
            'success_count': self._success_count,
            'avg_response_time': self.get_avg_response_time(),
            'p95_response_time': self.get_p95_response_time(),
            'errors_by_category': self.get_errors_by_category(),
            'errors_by_severity': self.get_errors_by_severity(),
            'top_errors': self.get_top_errors()
        }
    
    def reset(self) -> None:
        """重置统计信息"""
        self._error_events.clear()
        self._total_errors = 0
        self._error_by_code.clear()
        self._error_by_category.clear()
        self._error_by_severity.clear()
        self._error_by_service.clear()
        self._response_times.clear()
        self._success_count = 0
        self._total_requests = 0
    
    def _cleanup_if_needed(self) -> None:
        """清理过期数据"""
        now = time.time()
        if now - self._last_cleanup < 60:  # 每分钟清理一次
            return
        
        cutoff = now - self.window_size
        
        # 清理过期事件
        while self._error_events and self._error_events[0].timestamp < cutoff:
            self._error_events.popleft()
        
        # 清理响应时间数据
        if len(self._response_times) > 10000:
            self._response_times = self._response_times[-5000:]
        
        self._last_cleanup = now


class ErrorMonitor:
    """错误监控器"""
    
    def __init__(self, stats_window: int = 3600):
        self.stats = ErrorStats(stats_window)
        self.alert_rules: List[AlertRule] = []
        self.active_alerts: Dict[str, Alert] = {}
        self.alert_handlers: List[Callable] = []
        
        # 监控状态
        self._monitoring = False
        self._monitor_task: Optional[asyncio.Task] = None
        
        logger.info("错误监控器初始化完成")
    
    async def start_monitoring(self, interval: int = 60) -> None:
        """开始监控"""
        if self._monitoring:
            return
        
        self._monitoring = True
        self._monitor_task = asyncio.create_task(self._monitor_loop(interval))
        logger.info("开始错误监控")
    
    async def stop_monitoring(self) -> None:
        """停止监控"""
        self._monitoring = False
        if self._monitor_task:
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass
        logger.info("停止错误监控")
    
    def record_error(self, exception: Exception, 
                    service_name: Optional[str] = None,
                    operation_name: Optional[str] = None,
                    context: Optional[Dict[str, Any]] = None) -> None:
        """记录错误"""
        if isinstance(exception, ResilienceException):
            event = ErrorEvent(
                timestamp=time.time(),
                error_id=exception.error_id,
                error_code=exception.error_code.value,
                category=exception.category.value,
                severity=exception.severity.value,
                service_name=service_name or exception.service_name,
                operation_name=operation_name or exception.operation_name,
                message=str(exception),
                context=context or exception.context
            )
        else:
            event = ErrorEvent(
                timestamp=time.time(),
                error_id=f"UNKNOWN-{int(time.time() * 1000)}",
                error_code="UNKNOWN_ERROR",
                category=ErrorCategory.SYSTEM.value,
                severity=ErrorSeverity.MEDIUM.value,
                service_name=service_name,
                operation_name=operation_name,
                message=str(exception),
                context=context or {}
            )
        
        self.stats.record_error(event)
    
    def record_success(self, response_time: float = 0.0) -> None:
        """记录成功请求"""
        self.stats.record_success(response_time)
    
    def add_alert_rule(self, rule: AlertRule) -> None:
        """添加告警规则"""
        self.alert_rules.append(rule)
        logger.info(f"添加告警规则: {rule.name}")
    
    def remove_alert_rule(self, rule_name: str) -> bool:
        """移除告警规则"""
        for i, rule in enumerate(self.alert_rules):
            if rule.name == rule_name:
                del self.alert_rules[i]
                logger.info(f"移除告警规则: {rule_name}")
                return True
        return False
    
    def add_alert_handler(self, handler: Callable) -> None:
        """添加告警处理器"""
        self.alert_handlers.append(handler)
    
    async def _monitor_loop(self, interval: int) -> None:
        """监控循环"""
        while self._monitoring:
            try:
                await self._check_alerts()
                await asyncio.sleep(interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"监控循环错误: {e}")
                await asyncio.sleep(interval)
    
    async def _check_alerts(self) -> None:
        """检查告警条件"""
        current_time = time.time()
        stats_summary = self.stats.get_summary()
        
        for rule in self.alert_rules:
            if not rule.enabled:
                continue
            
            try:
                metric_value = self._get_metric_value(rule.alert_type, stats_summary)
                context = {
                    'service_name': '',  # 可以从统计中获取
                    'window_seconds': rule.window_seconds
                }
                
                if rule.matches(metric_value, context):
                    await self._trigger_alert(rule, metric_value, context, current_time)
                else:
                    # 检查是否需要解决现有告警
                    await self._resolve_alert_if_exists(rule.name, current_time)
                    
            except Exception as e:
                logger.error(f"检查告警规则 {rule.name} 时出错: {e}")
    
    def _get_metric_value(self, alert_type: AlertType, stats: Dict[str, Any]) -> float:
        """获取指标值"""
        if alert_type == AlertType.ERROR_RATE:
            return stats['error_rate']
        elif alert_type == AlertType.ERROR_COUNT:
            return stats['total_errors']
        elif alert_type == AlertType.PERFORMANCE:
            return stats['p95_response_time']
        else:
            return 0.0
    
    async def _trigger_alert(self, rule: AlertRule, metric_value: float, 
                           context: Dict[str, Any], timestamp: float) -> None:
        """触发告警"""
        alert_id = f"{rule.name}-{int(timestamp)}"
        
        # 检查是否已经有相同的未解决告警
        existing_alert = None
        for alert in self.active_alerts.values():
            if alert.rule_name == rule.name and not alert.resolved:
                existing_alert = alert
                break
        
        if existing_alert:
            return  # 已有未解决的相同告警
        
        alert = Alert(
            id=alert_id,
            rule_name=rule.name,
            level=rule.level,
            alert_type=rule.alert_type,
            message=f"{rule.alert_type.value}超出阈值: {metric_value:.2f} > {rule.threshold:.2f}",
            metric_value=metric_value,
            threshold=rule.threshold,
            timestamp=timestamp,
            context=context
        )
        
        self.active_alerts[alert_id] = alert
        
        # 通知告警处理器
        await self._notify_alert_handlers(alert)
        
        logger.warning(f"触发告警: {alert.message}")
    
    async def _resolve_alert_if_exists(self, rule_name: str, timestamp: float) -> None:
        """解决现有告警"""
        for alert in self.active_alerts.values():
            if alert.rule_name == rule_name and not alert.resolved:
                alert.resolved = True
                alert.resolved_at = timestamp
                logger.info(f"告警已解决: {alert.message}")
                break
    
    async def _notify_alert_handlers(self, alert: Alert) -> None:
        """通知告警处理器"""
        for handler in self.alert_handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(alert)
                else:
                    handler(alert)
            except Exception as e:
                logger.error(f"告警处理器执行失败: {e}")
    
    def get_active_alerts(self) -> List[Alert]:
        """获取活动告警"""
        return [alert for alert in self.active_alerts.values() if not alert.resolved]
    
    def get_all_alerts(self) -> List[Alert]:
        """获取所有告警"""
        return list(self.active_alerts.values())
    
    def get_stats(self) -> Dict[str, Any]:
        """获取监控统计"""
        return self.stats.get_summary()


class AlertManager:
    """告警管理器"""
    
    def __init__(self):
        self._monitors: Dict[str, ErrorMonitor] = {}
        self._global_handlers: List[Callable] = []
        
    def get_or_create_monitor(self, service_name: str) -> ErrorMonitor:
        """获取或创建监控器"""
        if service_name not in self._monitors:
            monitor = ErrorMonitor()
            # 添加全局处理器
            for handler in self._global_handlers:
                monitor.add_alert_handler(handler)
            self._monitors[service_name] = monitor
        
        return self._monitors[service_name]
    
    def add_global_alert_handler(self, handler: Callable) -> None:
        """添加全局告警处理器"""
        self._global_handlers.append(handler)
        
        # 添加到现有监控器
        for monitor in self._monitors.values():
            monitor.add_alert_handler(handler)
    
    async def start_all_monitoring(self) -> None:
        """启动所有监控"""
        for monitor in self._monitors.values():
            await monitor.start_monitoring()
    
    async def stop_all_monitoring(self) -> None:
        """停止所有监控"""
        for monitor in self._monitors.values():
            await monitor.stop_monitoring()
    
    def get_all_stats(self) -> Dict[str, Dict[str, Any]]:
        """获取所有监控统计"""
        return {name: monitor.get_stats() for name, monitor in self._monitors.items()}
    
    def get_all_active_alerts(self) -> Dict[str, List[Alert]]:
        """获取所有活动告警"""
        return {name: monitor.get_active_alerts() for name, monitor in self._monitors.items()}


# 全局告警管理器
_global_alert_manager = AlertManager()


def get_alert_manager() -> AlertManager:
    """获取全局告警管理器"""
    return _global_alert_manager


def get_error_monitor(service_name: str) -> ErrorMonitor:
    """获取错误监控器"""
    return _global_alert_manager.get_or_create_monitor(service_name)


# 默认告警规则
DEFAULT_ALERT_RULES = [
    AlertRule(
        name="high_error_rate",
        alert_type=AlertType.ERROR_RATE,
        level=AlertLevel.WARNING,
        threshold=0.05,  # 5%错误率
        window_seconds=300
    ),
    AlertRule(
        name="critical_error_rate",
        alert_type=AlertType.ERROR_RATE,
        level=AlertLevel.CRITICAL,
        threshold=0.20,  # 20%错误率
        window_seconds=300
    ),
    AlertRule(
        name="high_error_count",
        alert_type=AlertType.ERROR_COUNT,
        level=AlertLevel.WARNING,
        threshold=100,  # 100个错误
        window_seconds=300
    ),
    AlertRule(
        name="slow_response_time",
        alert_type=AlertType.PERFORMANCE,
        level=AlertLevel.WARNING,
        threshold=5.0,  # 5秒P95响应时间
        window_seconds=300
    )
]