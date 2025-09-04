"""
流式结果处理

提供流式查询结果处理、分块读取和内存优化功能。
Epic 2 Story 2.4 实现。
"""

import asyncio
import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, AsyncIterator, Iterator, Union
from io import StringIO

from .exceptions import StreamingError


@dataclass
class ResultChunk:
    """结果数据块"""
    chunk_id: int
    data: List[Dict[str, Any]]
    columns: Optional[List[str]] = None
    row_count: int = 0
    is_last: bool = False
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.row_count == 0:
            self.row_count = len(self.data) if self.data else 0
        if self.metadata is None:
            self.metadata = {}
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'chunk_id': self.chunk_id,
            'data': self.data,
            'columns': self.columns,
            'row_count': self.row_count,
            'is_last': self.is_last,
            'metadata': self.metadata
        }
    
    def to_json(self) -> str:
        """转换为JSON字符串"""
        return json.dumps(self.to_dict(), ensure_ascii=False)


class StreamingResult:
    """流式结果处理器"""
    
    def __init__(self, 
                 query_id: str,
                 chunk_size: int = 1000,
                 max_memory_usage: int = 100_000_000):  # 100MB
        self.query_id = query_id
        self.chunk_size = chunk_size
        self.max_memory_usage = max_memory_usage
        
        self._chunks: List[ResultChunk] = []
        self._current_memory_usage = 0
        self._total_rows = 0
        self._is_complete = False
        self._error: Optional[Exception] = None
    
    async def add_data(self, data: List[Dict[str, Any]], columns: Optional[List[str]] = None) -> None:
        """
        添加数据到流式结果
        
        Args:
            data: 数据行列表
            columns: 列名列表
        """
        if not data:
            return
        
        # 分块处理数据
        for i in range(0, len(data), self.chunk_size):
            chunk_data = data[i:i + self.chunk_size]
            chunk_id = len(self._chunks)
            
            chunk = ResultChunk(
                chunk_id=chunk_id,
                data=chunk_data,
                columns=columns,
                row_count=len(chunk_data),
                is_last=False
            )
            
            # 检查内存使用量
            chunk_size = self._estimate_chunk_size(chunk)
            if self._current_memory_usage + chunk_size > self.max_memory_usage:
                # 如果超出内存限制，触发清理或报错
                await self._handle_memory_pressure()
            
            self._chunks.append(chunk)
            self._current_memory_usage += chunk_size
            self._total_rows += len(chunk_data)
    
    async def finalize(self) -> None:
        """完成流式结果处理"""
        if self._chunks:
            # 标记最后一个chunk
            self._chunks[-1].is_last = True
        
        self._is_complete = True
    
    async def set_error(self, error: Exception) -> None:
        """设置错误状态"""
        self._error = error
        self._is_complete = True
    
    async def get_chunks(self) -> AsyncIterator[ResultChunk]:
        """异步获取结果块"""
        for chunk in self._chunks:
            yield chunk
    
    def get_chunks_sync(self) -> Iterator[ResultChunk]:
        """同步获取结果块"""
        for chunk in self._chunks:
            yield chunk
    
    async def get_all_data(self) -> List[Dict[str, Any]]:
        """获取所有数据（小心内存使用）"""
        if not self._is_complete:
            raise StreamingError("流式结果尚未完成")
        
        all_data = []
        for chunk in self._chunks:
            all_data.extend(chunk.data)
        
        return all_data
    
    def get_stats(self) -> Dict[str, Any]:
        """获取流式结果统计信息"""
        return {
            'query_id': self.query_id,
            'total_chunks': len(self._chunks),
            'total_rows': self._total_rows,
            'memory_usage': self._current_memory_usage,
            'is_complete': self._is_complete,
            'has_error': self._error is not None,
            'error_message': str(self._error) if self._error else None
        }
    
    def _estimate_chunk_size(self, chunk: ResultChunk) -> int:
        """估算chunk的内存大小（字节）"""
        # 简单估算：每行大约占用的字节数
        if not chunk.data:
            return 0
        
        # 估算第一行的大小，然后乘以行数
        sample_row = chunk.data[0] if chunk.data else {}
        row_size = len(json.dumps(sample_row, ensure_ascii=False).encode('utf-8'))
        
        return row_size * len(chunk.data)
    
    async def _handle_memory_pressure(self) -> None:
        """处理内存压力"""
        # 这里可以实现内存压力处理策略
        # 例如：写入临时文件、压缩数据等
        raise StreamingError(
            f"流式结果超出内存限制: {self.max_memory_usage} bytes",
            original_error=None
        )


class ResultBuffer:
    """结果缓冲区"""
    
    def __init__(self, chunk_size: int = 1000):
        self.chunk_size = chunk_size
        self._buffer: List[Dict[str, Any]] = []
        self._columns: Optional[List[str]] = None
    
    def add_row(self, row: Dict[str, Any]) -> Optional[ResultChunk]:
        """
        添加一行数据
        
        Args:
            row: 数据行
            
        Returns:
            如果缓冲区满了，返回ResultChunk
        """
        self._buffer.append(row)
        
        if len(self._buffer) >= self.chunk_size:
            return self.flush()
        
        return None
    
    def set_columns(self, columns: List[str]) -> None:
        """设置列名"""
        self._columns = columns
    
    def flush(self) -> Optional[ResultChunk]:
        """清空缓冲区并返回chunk"""
        if not self._buffer:
            return None
        
        chunk = ResultChunk(
            chunk_id=0,  # 将由调用方设置正确的ID
            data=self._buffer.copy(),
            columns=self._columns,
            row_count=len(self._buffer)
        )
        
        self._buffer.clear()
        return chunk
    
    def is_empty(self) -> bool:
        """检查缓冲区是否为空"""
        return len(self._buffer) == 0
    
    def size(self) -> int:
        """获取缓冲区大小"""
        return len(self._buffer)


class StreamProcessor:
    """流式处理器"""
    
    @staticmethod
    async def process_async_iterator(
        data_iterator: AsyncIterator[Any],
        chunk_size: int = 1000,
        transform_func: Optional[callable] = None
    ) -> AsyncIterator[ResultChunk]:
        """
        处理异步数据迭代器
        
        Args:
            data_iterator: 异步数据迭代器
            chunk_size: 分块大小
            transform_func: 数据转换函数
            
        Yields:
            结果数据块
        """
        buffer = ResultBuffer(chunk_size)
        chunk_id = 0
        
        try:
            async for item in data_iterator:
                # 应用转换函数
                if transform_func:
                    item = transform_func(item)
                
                # 添加到缓冲区
                chunk = buffer.add_row(item)
                
                if chunk:
                    chunk.chunk_id = chunk_id
                    chunk_id += 1
                    yield chunk
            
            # 处理剩余数据
            final_chunk = buffer.flush()
            if final_chunk:
                final_chunk.chunk_id = chunk_id
                final_chunk.is_last = True
                yield final_chunk
            
        except Exception as e:
            raise StreamingError(
                f"流式处理失败: {e}",
                original_error=e
            )
    
    @staticmethod
    def process_iterator(
        data_iterator: Iterator[Any],
        chunk_size: int = 1000,
        transform_func: Optional[callable] = None
    ) -> Iterator[ResultChunk]:
        """
        处理同步数据迭代器
        
        Args:
            data_iterator: 同步数据迭代器
            chunk_size: 分块大小
            transform_func: 数据转换函数
            
        Yields:
            结果数据块
        """
        buffer = ResultBuffer(chunk_size)
        chunk_id = 0
        
        try:
            for item in data_iterator:
                # 应用转换函数
                if transform_func:
                    item = transform_func(item)
                
                # 添加到缓冲区
                chunk = buffer.add_row(item)
                
                if chunk:
                    chunk.chunk_id = chunk_id
                    chunk_id += 1
                    yield chunk
            
            # 处理剩余数据
            final_chunk = buffer.flush()
            if final_chunk:
                final_chunk.chunk_id = chunk_id
                final_chunk.is_last = True
                yield final_chunk
            
        except Exception as e:
            raise StreamingError(
                f"流式处理失败: {e}",
                original_error=e
            )