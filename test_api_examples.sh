#!/bin/bash

# Universal Query API 测试脚本
# 测试API文档中的所有示例

# 设置基础URL和API密钥
BASE_URL="http://127.0.0.1:8001"
API_KEY="uqapi_RgnKca5u0ChusVZujfw0hovXmO2bO3GU96Fxc_s8esRoqrKvKgHZ8itbYwE"

echo "🚀 Universal Query API 文档示例测试"
echo "====================================="
echo "基础URL: $BASE_URL"
echo "API密钥: ${API_KEY:0:20}..."
echo ""

success_count=0
total_tests=0

# 测试函数
run_test() {
    local test_name="$1"
    local expected_status="$2"
    shift 2
    
    echo "🔍 测试: $test_name"
    echo "   预期状态码: $expected_status"
    
    total_tests=$((total_tests + 1))
    
    # 执行命令并获取HTTP状态码
    response=$(curl -s -w "HTTPSTATUS:%{http_code}" "$@")
    http_code=$(echo "$response" | grep -o "HTTPSTATUS:.*" | cut -d: -f2)
    response_body=$(echo "$response" | sed -E 's/HTTPSTATUS:[0-9]{3}$//')
    
    echo "   实际状态码: $http_code"
    
    if [ "$http_code" = "$expected_status" ]; then
        echo "   ✅ 测试通过"
        success_count=$((success_count + 1))
        
        # 如果响应体是JSON，美化输出
        if echo "$response_body" | jq empty 2>/dev/null; then
            echo "   响应: $(echo "$response_body" | jq -c '.')"
        else
            echo "   响应: $response_body"
        fi
    else
        echo "   ❌ 测试失败"
        echo "   响应: $response_body"
    fi
    echo ""
}

# 1. 健康检查端点测试
run_test "健康检查端点" "200" \
    -X GET "$BASE_URL/api/v1/health"

# 2. 无认证访问统计端点（应该返回401）
run_test "无认证访问统计端点" "401" \
    -X GET "$BASE_URL/api/v1/stats"

# 3. 有效API密钥访问统计（X-API-Key方式）
run_test "使用X-API-Key头部访问统计端点" "200" \
    -X GET "$BASE_URL/api/v1/stats" \
    -H "X-API-Key: $API_KEY"

# 4. 有效API密钥访问统计（Authorization方式）
run_test "使用Authorization头部访问统计端点" "200" \
    -X GET "$BASE_URL/api/v1/stats" \
    -H "Authorization: Bearer $API_KEY"

# 5. 无效API密钥测试
run_test "使用无效API密钥访问统计端点" "401" \
    -X GET "$BASE_URL/api/v1/stats" \
    -H "X-API-Key: invalid_key"

# 6. 简单查询测试（无认证干运行）
run_test "简单查询（无认证干运行）" "200" \
    -X POST "$BASE_URL/api/v1/query" \
    -H "Content-Type: application/json" \
    -d '{
        "data_source": "mysql",
        "dry_run": true,
        "query": {
            "select": {"fields": [{"field": "id"}]},
            "from": {"source": {"table": "users"}}
        }
    }'

# 7. 复杂查询测试（带认证）
run_test "复杂查询（带WHERE条件，带认证）" "200" \
    -X POST "$BASE_URL/api/v1/query" \
    -H "Content-Type: application/json" \
    -H "X-API-Key: $API_KEY" \
    -d '{
        "data_source": "mysql",
        "dry_run": true,
        "query": {
            "select": {
                "fields": [
                    {"field": "id"},
                    {"field": "name"}
                ]
            },
            "from": {"source": {"table": "users"}},
            "where": {
                "condition": {
                    "field": "status",
                    "operator": "eq",
                    "value": "active"
                }
            }
        }
    }'

# 8. 参数验证错误测试
run_test "缺少必需参数的查询（应该返回422）" "422" \
    -X POST "$BASE_URL/api/v1/query" \
    -H "Content-Type: application/json" \
    -d '{
        "data_source": "mysql",
        "dry_run": true
    }'

# 9. 无效操作符测试
run_test "使用无效操作符的查询（应该返回422）" "422" \
    -X POST "$BASE_URL/api/v1/query" \
    -H "Content-Type: application/json" \
    -H "X-API-Key: $API_KEY" \
    -d '{
        "data_source": "mysql",
        "dry_run": true,
        "query": {
            "select": {"fields": [{"field": "id"}]},
            "from": {"source": {"table": "users"}},
            "where": {
                "condition": {
                    "field": "status",
                    "operator": "invalid_op",
                    "value": "active"
                }
            }
        }
    }'

echo "📊 测试总结"
echo "==========="
echo "总测试数: $total_tests"
echo "成功数: $success_count"
echo "失败数: $((total_tests - success_count))"
echo "成功率: $(echo "scale=1; $success_count * 100 / $total_tests" | bc)%"

if [ $success_count -eq $total_tests ]; then
    echo ""
    echo "🎉 所有测试通过！API文档中的示例都正常工作。"
    exit 0
else
    echo ""
    echo "⚠️  有 $((total_tests - success_count)) 个测试失败，请检查API或文档。"
    exit 1
fi