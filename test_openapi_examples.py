#!/usr/bin/env python3
"""
测试OpenAPI文档中的示例

验证生成的OpenAPI文档中的示例是否能正常工作。
"""

import json
import requests
import sys
from typing import Dict, Any

def test_openapi_example(example_name: str, example_data: Dict[str, Any]) -> bool:
    """
    测试单个OpenAPI示例
    
    Args:
        example_name: 示例名称
        example_data: 示例数据
        
    Returns:
        是否测试成功
    """
    url = "http://localhost:8001/api/v1/query-no-auth"
    
    try:
        # 发送请求
        response = requests.post(url, json=example_data, timeout=10)
        
        # 检查响应
        if response.status_code == 200:
            result = response.json()
            if result.get("status") == "success" and "sql" in result:
                print(f"✅ {example_name}: SQL生成成功")
                print(f"   生成的SQL: {result['sql'][:100]}...")
                return True
            else:
                print(f"❌ {example_name}: 响应格式不正确")
                print(f"   响应: {result}")
                return False
        else:
            print(f"❌ {example_name}: HTTP错误 {response.status_code}")
            print(f"   错误信息: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ {example_name}: 请求异常 - {e}")
        return False

def load_and_test_examples():
    """加载并测试OpenAPI示例"""
    
    # 从生成的OpenAPI文档中加载示例
    try:
        with open("universal_query_api_openapi.json", "r", encoding="utf-8") as f:
            openapi_spec = json.load(f)
    except FileNotFoundError:
        print("❌ 找不到OpenAPI规范文件，请先运行 python generate_openapi_docs.py")
        return False
    
    examples = openapi_spec.get("components", {}).get("examples", {})
    
    if not examples:
        print("❌ OpenAPI规范中没有找到示例")
        return False
    
    print(f"🧪 开始测试 {len(examples)} 个OpenAPI示例...\n")
    
    # 筛选请求示例进行测试
    request_examples = {
        name: example for name, example in examples.items() 
        if name.startswith("request_") and "comprehensive_example" in name
    }
    
    print(f"📋 将测试 {len(request_examples)} 个综合查询示例:\n")
    
    success_count = 0
    total_count = len(request_examples)
    
    # 按顺序测试综合示例
    for i in range(1, 10):  # 测试综合示例1-9
        example_key = f"request_comprehensive_example_{i}"
        if example_key in request_examples:
            example = request_examples[example_key]
            example_name = example.get("summary", example_key)
            example_value = example.get("value", {})
            
            print(f"🔍 测试示例 {i}: {example_name}")
            
            if test_openapi_example(example_name, example_value):
                success_count += 1
            
            print()  # 空行分隔
    
    # 输出测试结果统计
    print("=" * 60)
    print(f"📊 测试结果统计:")
    print(f"   ✅ 成功: {success_count}/{total_count}")
    print(f"   ❌ 失败: {total_count - success_count}/{total_count}")
    print(f"   📈 成功率: {success_count/total_count*100:.1f}%")
    
    if success_count == total_count:
        print("\n🎉 所有OpenAPI示例测试通过！")
        return True
    else:
        print(f"\n⚠️  有 {total_count - success_count} 个示例测试失败")
        return False

def main():
    """主函数"""
    print("🚀 Universal Query API - OpenAPI示例测试")
    print("=" * 60)
    
    # 首先检查服务是否运行
    try:
        response = requests.get("http://localhost:8001/api/v1/health", timeout=5)
        if response.status_code == 200:
            print("✅ API服务运行正常")
        else:
            print("⚠️  API服务响应异常")
    except:
        print("❌ 无法连接到API服务，请确保服务在 http://localhost:8001 运行")
        print("   启动命令: uvicorn src.query_api.main:app --host 0.0.0.0 --port 8001")
        return False
    
    print()
    
    # 运行示例测试
    success = load_and_test_examples()
    
    if success:
        print("\n🏆 OpenAPI文档验证完成！所有示例都可以正常工作。")
        print("📖 查看完整文档:")
        print("   - Swagger UI: http://localhost:8001/docs")
        print("   - ReDoc: http://localhost:8001/redoc")
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)