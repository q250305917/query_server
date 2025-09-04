"""
增强的方言转换器。

集成语法处理、适配器和验证功能的完整转换器实现。
"""

from typing import List, Optional, Dict, Any
import logging
import time

from .base import DialectTranslator, TranslationResult, DialectConfig, SupportedDialect
from .sqlglot_translator import SQLGlotTranslator
from .adapters import DialectAdapter
from .syntax_handlers import SyntaxProcessor
from .factory import DialectFactory
from .exceptions import DialectTranslationError, TranslationValidationError


class EnhancedDialectTranslator(DialectTranslator):
    """增强的方言转换器，集成所有转换组件。"""
    
    def __init__(self, config: DialectConfig):
        """
        初始化增强转换器。
        
        Args:
            config: 方言转换配置
        """
        super().__init__(config)
        
        # 创建核心组件
        self._init_components()
        
        # 转换统计
        self.translation_stats = {
            "total_translations": 0,
            "successful_translations": 0,
            "failed_translations": 0,
            "average_translation_time": 0.0,
            "total_warnings": 0
        }
    
    def _init_components(self):
        """初始化转换组件。"""
        # 创建工厂实例
        self.factory = DialectFactory()
        
        # 创建核心SQLGlot转换器
        self.core_translator = SQLGlotTranslator(self.config)
        
        # 创建适配器
        self.source_adapter = self.factory.create_adapter(self.config.source_dialect)
        self.target_adapter = self.factory.create_adapter(self.config.target_dialect)
        
        # 创建语法处理器
        self.syntax_processor = SyntaxProcessor(
            self.config.source_dialect,
            self.config.target_dialect
        )
        
        self.logger.info(
            f"Initialized enhanced translator: {self.config.source_dialect} -> {self.config.target_dialect}"
        )
    
    def translate(self, sql: str) -> TranslationResult:
        """
        执行增强的SQL方言转换。
        
        Args:
            sql: 源SQL语句
            
        Returns:
            增强的转换结果
            
        Raises:
            DialectTranslationError: 转换失败时抛出
        """
        start_time = time.time()
        
        try:
            # 更新统计
            self.translation_stats["total_translations"] += 1
            
            # 1. 预处理阶段
            preprocessed_sql = self._preprocess_sql(sql)
            
            # 2. 语法转换阶段
            syntax_transformed_sql, syntax_warnings = self._transform_syntax(preprocessed_sql)
            
            # 3. 核心转换阶段
            core_result = self._core_translate(syntax_transformed_sql)
            
            # 4. 后处理阶段
            postprocessed_sql = self._postprocess_sql(core_result.translated_sql)
            
            # 5. 验证阶段
            validation_warnings = self._validate_result(postprocessed_sql, sql)
            
            # 6. 构建增强结果
            result = self._create_enhanced_result(
                postprocessed_sql,
                core_result,
                syntax_warnings,
                validation_warnings,
                time.time() - start_time
            )
            
            # 7. 记录和统计
            self._update_success_stats(result)
            self._log_translation(sql, result)
            
            return result
            
        except Exception as e:
            self._update_failure_stats()
            if isinstance(e, DialectTranslationError):
                raise
            raise DialectTranslationError(
                f"Enhanced translation failed: {e}",
                source_dialect=self.config.source_dialect.value,
                target_dialect=self.config.target_dialect.value,
                original_sql=sql
            )
    
    def _preprocess_sql(self, sql: str) -> str:
        """
        预处理SQL语句。
        
        Args:
            sql: 原始SQL
            
        Returns:
            预处理后的SQL
        """
        try:
            # 使用源方言适配器预处理
            preprocessed = self.source_adapter.preprocess_sql(sql)
            
            self.logger.debug(f"Preprocessed SQL using {self.source_adapter.__class__.__name__}")
            return preprocessed
            
        except Exception as e:
            self.logger.warning(f"Preprocessing failed: {e}")
            return sql
    
    def _transform_syntax(self, sql: str) -> tuple[str, List[str]]:
        """
        转换特殊语法。
        
        Args:
            sql: 预处理后的SQL
            
        Returns:
            (语法转换后的SQL, 警告列表)
        """
        try:
            transformed_sql, warnings = self.syntax_processor.process(sql)
            
            self.logger.debug(f"Syntax transformation completed with {len(warnings)} warnings")
            return transformed_sql, warnings
            
        except Exception as e:
            self.logger.warning(f"Syntax transformation failed: {e}")
            return sql, [f"Syntax transformation failed: {e}"]
    
    def _core_translate(self, sql: str) -> TranslationResult:
        """
        执行核心SQLGlot转换。
        
        Args:
            sql: 语法转换后的SQL
            
        Returns:
            核心转换结果
        """
        return self.core_translator.translate(sql)
    
    def _postprocess_sql(self, sql: str) -> str:
        """
        后处理SQL语句。
        
        Args:
            sql: 核心转换后的SQL
            
        Returns:
            后处理后的SQL
        """
        try:
            # 使用目标方言适配器后处理
            postprocessed = self.target_adapter.postprocess_sql(sql)
            
            self.logger.debug(f"Postprocessed SQL using {self.target_adapter.__class__.__name__}")
            return postprocessed
            
        except Exception as e:
            self.logger.warning(f"Postprocessing failed: {e}")
            return sql
    
    def _validate_result(self, translated_sql: str, original_sql: str) -> List[str]:
        """
        验证转换结果。
        
        Args:
            translated_sql: 转换后的SQL
            original_sql: 原始SQL
            
        Returns:
            验证警告列表
        """
        warnings = []
        
        try:
            # 使用适配器进行方言特定验证
            adapter_warnings = self.target_adapter.validate_dialect_specific(translated_sql)
            warnings.extend(adapter_warnings)
            
            # 基本语法验证
            if self.config.validate_result:
                is_valid = self.validate_sql(translated_sql, self.config.target_dialect)
                if not is_valid:
                    warnings.append("Translated SQL may contain syntax errors")
            
            return warnings
            
        except Exception as e:
            self.logger.error(f"Validation failed: {e}")
            return [f"Validation failed: {e}"]
    
    def _create_enhanced_result(
        self,
        translated_sql: str,
        core_result: TranslationResult,
        syntax_warnings: List[str],
        validation_warnings: List[str],
        total_time: float
    ) -> TranslationResult:
        """创建增强的转换结果。"""
        result = TranslationResult(
            translated_sql=translated_sql,
            source_dialect=self.config.source_dialect,
            target_dialect=self.config.target_dialect,
            translation_time=total_time,
            is_validated=self.config.validate_result
        )
        
        # 合并所有警告
        all_warnings = []
        all_warnings.extend(core_result.warnings)
        all_warnings.extend(syntax_warnings)
        all_warnings.extend(validation_warnings)
        result.warnings = all_warnings
        
        # 添加增强元数据
        result.metadata.update({
            "core_translation_time": core_result.translation_time,
            "total_processing_time": total_time,
            "syntax_warnings": len(syntax_warnings),
            "validation_warnings": len(validation_warnings),
            "source_adapter": self.source_adapter.__class__.__name__,
            "target_adapter": self.target_adapter.__class__.__name__,
            "core_translator": self.core_translator.__class__.__name__
        })
        
        return result
    
    def _update_success_stats(self, result: TranslationResult):
        """更新成功统计。"""
        self.translation_stats["successful_translations"] += 1
        self.translation_stats["total_warnings"] += len(result.warnings)
        
        # 更新平均时间
        total = self.translation_stats["total_translations"]
        current_avg = self.translation_stats["average_translation_time"]
        new_avg = (current_avg * (total - 1) + result.translation_time) / total
        self.translation_stats["average_translation_time"] = new_avg
    
    def _update_failure_stats(self):
        """更新失败统计。"""
        self.translation_stats["failed_translations"] += 1
    
    def validate_sql(self, sql: str, dialect: SupportedDialect) -> bool:
        """
        验证SQL语句。
        
        Args:
            sql: SQL语句
            dialect: 目标方言
            
        Returns:
            是否有效
        """
        try:
            return self.core_translator.validate_sql(sql, dialect)
        except Exception as e:
            self.logger.error(f"SQL validation error: {e}")
            return False
    
    def get_supported_features(self) -> Dict[str, List[str]]:
        """获取支持的特性。"""
        try:
            return self.core_translator.get_supported_features()
        except Exception as e:
            self.logger.error(f"Failed to get supported features: {e}")
            return {}
    
    def get_translation_stats(self) -> Dict[str, Any]:
        """获取转换统计信息。"""
        stats = self.translation_stats.copy()
        
        # 计算成功率
        total = stats["total_translations"]
        if total > 0:
            stats["success_rate"] = stats["successful_translations"] / total
            stats["failure_rate"] = stats["failed_translations"] / total
        else:
            stats["success_rate"] = 0.0
            stats["failure_rate"] = 0.0
        
        return stats
    
    def get_dialect_info(self) -> Dict[str, Any]:
        """获取方言信息。"""
        return {
            "source_dialect": {
                "name": self.config.source_dialect.value,
                "features": self.source_adapter.get_dialect_features()
            },
            "target_dialect": {
                "name": self.config.target_dialect.value,
                "features": self.target_adapter.get_dialect_features()
            },
            "compatibility_matrix": self.factory.get_dialect_compatibility_matrix()
        }
    
    def reset_stats(self):
        """重置统计信息。"""
        self.translation_stats = {
            "total_translations": 0,
            "successful_translations": 0,
            "failed_translations": 0,
            "average_translation_time": 0.0,
            "total_warnings": 0
        }