#!/usr/bin/env python3
"""
复杂查询测试脚本
用于验证API接口对各种复杂JSON参数的处理能力

使用方法：
python test_complex_queries.py [--dry-run] [--case=案例名称] [--api-url=API地址]
"""

import json
import sys
import argparse
import requests
from datetime import datetime
from pathlib import Path


def load_test_cases():
    """加载测试用例"""
    try:
        with open('complex_json_examples.json', 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data.get('复杂查询测试用例', {})
    except FileNotFoundError:
        print("❌ 找不到测试用例文件 complex_json_examples.json")
        return {}
    except json.JSONDecodeError as e:
        print(f"❌ 测试用例JSON格式错误: {e}")
        return {}


def validate_json_structure(test_case, case_name):
    """验证JSON结构的完整性"""
    print(f"\n🔍 验证 {case_name} 的JSON结构...")
    
    required_fields = ['query', 'data_source']
    optional_fields = ['dry_run', 'timeout_seconds', 'cache_ttl_seconds', 'parameters']
    
    errors = []
    warnings = []
    
    # 检查必需字段
    request_data = test_case.get('request', {})
    for field in required_fields:
        if field not in request_data:
            errors.append(f"缺少必需字段: {field}")
    
    # 检查查询结构
    query = request_data.get('query', {})
    if query:
        # 检查基本SQL子句
        if 'select' not in query:
            errors.append("查询缺少 select 子句")
        if 'from' not in query:
            errors.append("查询缺少 from 子句")
        
        # 统计复杂度
        complexity = {
            'has_cte': 'with_clause' in query,
            'join_count': len(query.get('joins', [])),
            'has_where': 'where' in query,
            'has_group_by': 'group_by' in query,
            'has_having': 'having' in query,
            'has_window_functions': False,
            'has_subqueries': False
        }
        
        # 检查SELECT字段中的窗口函数
        select_fields = query.get('select', {}).get('fields', [])
        for field in select_fields:
            if isinstance(field, dict) and 'window_function' in field:
                complexity['has_window_functions'] = True
                break
        
        # 检查子查询
        where_condition = query.get('where', {})
        if where_condition and 'EXISTS' in str(where_condition):
            complexity['has_subqueries'] = True
        
        print("📊 查询复杂度分析:")
        for key, value in complexity.items():
            print(f"  {key}: {value}")
    
    # 显示验证结果
    if errors:
        print("❌ 结构验证失败:")
        for error in errors:
            print(f"  - {error}")
        return False
    
    if warnings:
        print("⚠️  结构验证警告:")
        for warning in warnings:
            print(f"  - {warning}")
    
    print("✅ JSON结构验证通过")
    return True


def send_api_request(test_case, api_url, dry_run=False):
    """发送API请求"""
    request_data = test_case.get('request', {})
    
    # 如果指定了dry_run，覆盖原设置
    if dry_run:
        request_data = request_data.copy()
        request_data['dry_run'] = True
    
    try:
        print(f"\n🚀 发送API请求到 {api_url}")
        print(f"📦 请求配置: data_source={request_data.get('data_source')}, dry_run={request_data.get('dry_run', False)}")
        
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }
        
        # 发送请求
        response = requests.post(
            api_url,
            json=request_data,
            headers=headers,
            timeout=request_data.get('timeout_seconds', 60)
        )
        
        print(f"📈 响应状态码: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ 请求成功")
            
            # 显示结果概要
            if result.get('success'):
                if result.get('data'):
                    data = result['data']
                    if 'rows' in data:
                        print(f"📊 返回数据行数: {len(data['rows'])}")
                        print(f"📊 列数: {len(data.get('columns', []))}")
                    elif 'sql' in data:  # dry_run模式
                        print(f"🔧 生成的SQL长度: {len(data['sql'])} 字符")
                        print(f"🔧 SQL预览: {data['sql'][:200]}...")
                
                if result.get('meta'):
                    meta = result['meta']
                    if 'executionTimeMs' in meta:
                        print(f"⏱️  执行时间: {meta['executionTimeMs']} ms")
                    if 'rowsExamined' in meta:
                        print(f"🔍 检查行数: {meta['rowsExamined']}")
            
            return {'success': True, 'response': result}
            
        else:
            error_data = response.json() if response.content else {}
            print(f"❌ 请求失败: {response.status_code}")
            if error_data.get('error'):
                error_info = error_data['error']
                print(f"错误代码: {error_info.get('errorCode', 'UNKNOWN')}")
                print(f"错误消息: {error_info.get('message', '未知错误')}")
                if error_info.get('details'):
                    print(f"详细信息: {error_info['details']}")
            
            return {'success': False, 'error': error_data}
            
    except requests.exceptions.Timeout:
        print("⏰ 请求超时")
        return {'success': False, 'error': 'Request timeout'}
    except requests.exceptions.ConnectionError:
        print("🔌 连接失败，请确保API服务正在运行")
        return {'success': False, 'error': 'Connection failed'}
    except Exception as e:
        print(f"💥 请求异常: {str(e)}")
        return {'success': False, 'error': str(e)}


def print_json_preview(data, max_lines=20):
    """打印JSON预览"""
    json_str = json.dumps(data, indent=2, ensure_ascii=False)
    lines = json_str.split('\n')
    
    if len(lines) <= max_lines:
        print(json_str)
    else:
        print('\n'.join(lines[:max_lines//2]))
        print(f"... (省略 {len(lines) - max_lines} 行) ...")
        print('\n'.join(lines[-max_lines//2:]))


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='复杂查询测试脚本')
    parser.add_argument('--dry-run', action='store_true', help='只验证不执行查询')
    parser.add_argument('--case', help='指定要测试的案例名称')
    parser.add_argument('--api-url', default='http://localhost:8001/api/v1/query', help='API地址')
    parser.add_argument('--validate-only', action='store_true', help='只验证JSON结构')
    parser.add_argument('--show-json', action='store_true', help='显示完整JSON结构')
    
    args = parser.parse_args()
    
    print("🎯 复杂查询测试工具")
    print("=" * 60)
    
    # 加载测试用例
    test_cases = load_test_cases()
    if not test_cases:
        print("❌ 没有找到有效的测试用例")
        sys.exit(1)
    
    print(f"📝 加载了 {len(test_cases)} 个测试用例")
    
    # 如果指定了特定案例
    if args.case:
        if args.case not in test_cases:
            print(f"❌ 找不到测试案例: {args.case}")
            print(f"可用的案例: {', '.join(test_cases.keys())}")
            sys.exit(1)
        test_cases = {args.case: test_cases[args.case]}
    
    # 执行测试
    results = []
    
    for case_name, test_case in test_cases.items():
        print(f"\n{'='*60}")
        print(f"📋 测试案例: {case_name}")
        print(f"📄 描述: {test_case.get('description', '无描述')}")
        
        if test_case.get('复杂度特征'):
            print("🎨 复杂度特征:")
            for feature in test_case['复杂度特征']:
                print(f"  • {feature}")
        
        # 显示JSON结构
        if args.show_json:
            print(f"\n📦 JSON结构预览:")
            print_json_preview(test_case.get('request', {}))
        
        # 验证JSON结构
        is_valid = validate_json_structure(test_case, case_name)
        
        if not is_valid:
            results.append({'case': case_name, 'valid': False, 'tested': False})
            continue
        
        # 如果只验证结构，跳过API请求
        if args.validate_only:
            results.append({'case': case_name, 'valid': True, 'tested': False})
            continue
        
        # 发送API请求
        result = send_api_request(test_case, args.api_url, args.dry_run)
        results.append({
            'case': case_name, 
            'valid': True, 
            'tested': True,
            'success': result.get('success', False),
            'result': result
        })
    
    # 汇总结果
    print(f"\n{'='*60}")
    print("📊 测试结果汇总")
    
    valid_count = sum(1 for r in results if r['valid'])
    tested_count = sum(1 for r in results if r['tested'])
    success_count = sum(1 for r in results if r.get('success', False))
    
    print(f"📈 结构验证通过: {valid_count}/{len(results)}")
    if not args.validate_only:
        print(f"📈 API测试执行: {tested_count}/{len(results)}")
        print(f"📈 API测试成功: {success_count}/{tested_count if tested_count > 0 else 1}")
    
    # 显示详细结果
    print(f"\n📋 详细结果:")
    for result in results:
        status_icons = []
        if result['valid']:
            status_icons.append("✅结构")
        else:
            status_icons.append("❌结构")
        
        if result['tested']:
            if result.get('success'):
                status_icons.append("✅API")
            else:
                status_icons.append("❌API")
        
        status = " ".join(status_icons)
        print(f"  {result['case']}: {status}")
    
    # 保存结果到文件
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    result_file = f"test_results_{timestamp}.json"
    
    with open(result_file, 'w', encoding='utf-8') as f:
        json.dump({
            'timestamp': timestamp,
            'args': vars(args),
            'summary': {
                'total_cases': len(results),
                'valid_cases': valid_count,
                'tested_cases': tested_count,
                'success_cases': success_count
            },
            'results': results
        }, f, indent=2, ensure_ascii=False, default=str)
    
    print(f"\n💾 详细结果已保存到: {result_file}")
    
    # 退出码
    if args.validate_only:
        sys.exit(0 if valid_count == len(results) else 1)
    else:
        sys.exit(0 if success_count == tested_count else 1)


if __name__ == "__main__":
    main()