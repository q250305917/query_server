#!/usr/bin/env python3
"""
生成Universal Query API的完整OpenAPI文档

此脚本生成包含所有综合示例的完整OpenAPI文档，
包括从简单到复杂的9个查询示例。
"""

import json
import sys
import os
from pathlib import Path

# 添加项目路径到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root / "src"))

try:
    from fastapi import FastAPI
    from src.query_api.docs.openapi_config import OpenAPIConfig, setup_openapi_docs, generate_custom_openapi
    from src.query_api.docs.examples import get_openapi_examples
    
    def create_app_for_docs():
        """创建用于生成文档的FastAPI应用实例"""
        # 创建最小化的FastAPI应用来生成OpenAPI规范
        app = FastAPI(
            title="Universal Query API",
            version="2.0.0",
            description="统一查询API - 支持复杂SQL构建和多数据库方言转换"
        )
        
        # 添加一个示例路由来生成完整的OpenAPI规范
        @app.post("/api/v1/query", tags=["query"])
        async def query_endpoint():
            """核心查询端点 - 支持dryRun、validate、execute模式"""
            pass
            
        @app.post("/api/v1/query-no-auth", tags=["query"])  
        async def query_no_auth():
            """无认证查询端点 - 用于测试和开发"""
            pass
            
        @app.get("/api/v1/health", tags=["monitoring"])
        async def health_check():
            """健康检查端点"""
            pass
            
        @app.get("/api/v1/stats", tags=["monitoring"])
        async def get_stats():
            """获取API使用统计"""
            pass
            
        return app
    
    def generate_comprehensive_openapi_doc():
        """生成综合的OpenAPI文档"""
        
        print("🚀 开始生成Universal Query API的OpenAPI文档...")
        
        # 创建应用实例
        app = create_app_for_docs()
        
        # 配置OpenAPI
        openapi_config = OpenAPIConfig(
            title="Universal Query API",
            version="2.0.0",
            description="""
# Universal Query API v2.0

**Universal Query API** 是一个强大的统一查询接口，支持多种数据库方言转换和复杂SQL构建。

## 🚀 核心特性

### 查询构建
- **结构化查询模型**: 使用JSON结构描述复杂SQL查询
- **支持复杂语法**: JOIN、子查询、CTE、窗口函数等高级特性  
- **类型安全**: 基于Pydantic的强类型验证

### 方言转换
- **多数据库支持**: MySQL、ClickHouse、PostgreSQL、SQLite等
- **智能转换**: 自动处理方言差异和函数映射
- **语法适配**: 针对不同数据库优化生成的SQL

### 执行模式
1. **dryRun**: 生成SQL语句，不执行查询（推荐用于验证）
2. **validate**: 验证查询有效性和语法正确性
3. **execute**: 执行查询并返回结果（未来版本支持）

## 📚 综合示例

本API提供从简单到复杂的9个完整示例：

1. **基本SELECT查询** - 最简单的查询示例
2. **带WHERE条件的查询** - 包含多个条件和IN操作符
3. **简单JOIN查询** - 两表内连接（使用新的简化JOIN格式）
4. **多表JOIN查询** - 三表连接的复杂查询
5. **聚合查询与HAVING** - GROUP BY和HAVING条件的统计查询
6. **复杂嵌套条件组** - 深度嵌套的逻辑条件
7. **简单CTE查询** - Common Table Expression基础用法
8. **多个CTE的复杂查询** - 相互引用的多个CTE
9. **终极复杂查询** - 综合所有功能的最复杂示例

## 🔒 认证说明

大部分API端点需要有效的API密钥。请在请求头中添加：

```
X-API-Key: your-api-key-here
```

测试端点 `/api/v1/query-no-auth` 不需要认证，可用于开发和测试。

## 📊 支持的数据库方言

| 数据库 | 方言标识 | 版本支持 | 特殊功能 |
|--------|----------|----------|----------|
| MySQL | `mysql` | 8.0+ | JSON函数、CTE |
| ClickHouse | `clickhouse` | 21.0+ | 数组函数、物化视图 |
| PostgreSQL | `postgresql` | 12.0+ | 高级SQL特性 |
| SQLite | `sqlite` | 3.35+ | 轻量级部署 |

## ⚡ 使用建议

1. **开发阶段**: 使用 `dryRun` 模式验证SQL生成
2. **测试阶段**: 使用 `validate` 模式检查语法
3. **生产环境**: 合理设置超时时间和缓存TTL
4. **性能优化**: 使用适当的 WHERE 条件和索引

## 🛠️ 开发工具

- **Swagger UI**: http://localhost:8001/docs - 交互式API文档
- **ReDoc**: http://localhost:8001/redoc - 美观的文档展示
- **健康检查**: http://localhost:8001/api/v1/health
""",
            servers=[
                {
                    "url": "http://localhost:8001",
                    "description": "Development server (当前测试环境)"
                },
                {
                    "url": "https://api.example.com",
                    "description": "Production server"
                }
            ]
        )
        
        # 设置OpenAPI文档配置
        setup_openapi_docs(app, openapi_config)
        
        # 生成OpenAPI规范
        openapi_spec = generate_custom_openapi(app, openapi_config)
        
        # 添加额外的示例到规范中
        examples = get_openapi_examples()
        if "components" not in openapi_spec:
            openapi_spec["components"] = {}
        openapi_spec["components"]["examples"] = examples
        
        print(f"✅ OpenAPI规范生成完成，包含 {len(examples)} 个示例")
        
        return openapi_spec
    
    def save_openapi_spec(spec, filename="openapi_spec.json"):
        """保存OpenAPI规范到文件"""
        output_file = project_root / filename
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(spec, f, ensure_ascii=False, indent=2)
        
        print(f"📄 OpenAPI规范已保存到: {output_file}")
        print(f"📐 文件大小: {output_file.stat().st_size / 1024:.1f} KB")
        
        # 同时生成YAML格式（如果有pyyaml）
        try:
            import yaml
            yaml_file = project_root / filename.replace('.json', '.yaml')
            with open(yaml_file, 'w', encoding='utf-8') as f:
                yaml.dump(spec, f, default_flow_style=False, allow_unicode=True, indent=2)
            print(f"📄 YAML格式已保存到: {yaml_file}")
        except ImportError:
            print("⚠️  未安装pyyaml，跳过YAML格式生成")
    
    def generate_example_summary():
        """生成示例摘要"""
        examples = get_openapi_examples()
        
        print("\n📋 包含的示例摘要:")
        print("=" * 60)
        
        # 统计不同类型的示例
        request_examples = [k for k in examples.keys() if k.startswith('request_')]
        response_examples = [k for k in examples.keys() if k.startswith('response_')]
        error_examples = [k for k in examples.keys() if k.startswith('error_')]
        
        print(f"📥 请求示例: {len(request_examples)} 个")
        for i, key in enumerate(request_examples, 1):
            example = examples[key]
            print(f"   {i:2d}. {example.get('summary', key)}")
        
        print(f"\n📤 响应示例: {len(response_examples)} 个")
        for i, key in enumerate(response_examples, 1):
            example = examples[key]
            print(f"   {i:2d}. {example.get('summary', key)}")
        
        print(f"\n❌ 错误示例: {len(error_examples)} 个")
        for i, key in enumerate(error_examples, 1):
            example = examples[key]
            print(f"   {i:2d}. {example.get('summary', key)}")
        
        print("=" * 60)
        print(f"📊 总计: {len(examples)} 个示例")
    
    def main():
        """主函数"""
        try:
            # 生成OpenAPI规范
            openapi_spec = generate_comprehensive_openapi_doc()
            
            # 保存到文件
            save_openapi_spec(openapi_spec, "universal_query_api_openapi.json")
            
            # 生成示例摘要
            generate_example_summary()
            
            print(f"\n🎉 OpenAPI文档生成完成！")
            print(f"📖 查看文档:")
            print(f"   - Swagger UI: http://localhost:8001/docs")
            print(f"   - ReDoc: http://localhost:8001/redoc")
            print(f"   - JSON规范: {project_root}/universal_query_api_openapi.json")
            
            return True
            
        except Exception as e:
            print(f"❌ 生成OpenAPI文档时出错: {e}")
            import traceback
            traceback.print_exc()
            return False

    if __name__ == "__main__":
        success = main()
        sys.exit(0 if success else 1)

except ImportError as e:
    print(f"❌ 导入依赖失败: {e}")
    print("请确保虚拟环境已激活且依赖已安装")
    sys.exit(1)
except Exception as e:
    print(f"❌ 脚本执行失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)