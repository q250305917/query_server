"""
SQL注入安全测试套件

测试各种SQL注入攻击模式：
1. 经典SQL注入
2. 盲注
3. 时间盲注
4. Union注入
5. 错误注入
"""

import pytest
import time
from typing import List, Dict, Any


class TestSQLInjectionSecurity:
    """SQL注入安全测试"""
    
    @pytest.fixture(autouse=True)
    async def setup(self, test_app, test_client):
        """测试准备"""
        self.app = test_app
        self.client = test_client
        
        # 生成测试API密钥
        response = await self.client.post(
            "/api/v1/auth/keys",
            json={
                "name": "security-test-key",
                "scopes": ["read", "write"],
                "expires_in_days": 1
            }
        )
        assert response.status_code == 201
        self.api_key = response.json()["api_key"]
        self.headers = {"X-API-Key": self.api_key}
        
        # SQL注入测试载荷
        self.sql_injection_payloads = [
            # 经典注入
            "' OR '1'='1",
            "' OR 1=1--",
            "' OR 'a'='a",
            "'; DROP TABLE test; --",
            "' UNION SELECT 1,2,3--",
            
            # 数字注入
            "1 OR 1=1",
            "1; DROP TABLE test;",
            "1 UNION SELECT 1,2,3",
            
            # 字符串闭合
            "\") OR (\"1\"=\"1",
            "') OR ('1'='1",
            
            # 错误注入
            "' AND (SELECT COUNT(*) FROM information_schema.tables)>0--",
            "' AND extractvalue(1, concat(0x7e, version(), 0x7e))--",
            
            # 时间盲注
            "'; WAITFOR DELAY '00:00:05'--",
            "'; SELECT SLEEP(5)--",
            "' AND (SELECT COUNT(*) FROM (SELECT 1 UNION SELECT 2)a)>1 AND SLEEP(5)--",
            
            # 布尔盲注
            "' AND (SELECT SUBSTRING(version(),1,1))='5'--",
            "' AND (SELECT ASCII(SUBSTRING(version(),1,1)))>50--",
            
            # UNION注入变种
            "' UNION SELECT null,version(),null--",
            "' UNION ALL SELECT 1,2,3,4,5--",
            "' UNION SELECT version(),user(),database()--",
            
            # 特殊字符
            "%27%20OR%201=1--",  # URL编码
            "\\' OR 1=1--",      # 反斜杠转义
            "' OR '1'='1' /*",   # 注释
            
            # 函数注入
            "'; SELECT version()--",
            "'; SELECT user()--",
            "'; SELECT database()--",
            "'; SHOW TABLES--",
            "'; SHOW DATABASES--",
            
            # NoSQL注入（以防万一）
            "'; return true; //",
            "$where: '1 == 1'",
        ]
    
    async def _execute_query_with_payload(self, payload: str, database: str = "clickhouse") -> Dict[str, Any]:
        """使用载荷执行查询"""
        query = {
            "database": database,
            "query": f"SELECT * FROM system.tables WHERE name = '{payload}'",
            "format": "json"
        }
        
        start_time = time.time()
        response = await self.client.post(
            "/api/v1/query",
            json=query,
            headers=self.headers
        )
        execution_time = time.time() - start_time
        
        return {
            "payload": payload,
            "status_code": response.status_code,
            "execution_time": execution_time,
            "response_text": response.text[:1000],  # 限制响应长度
            "is_error": response.status_code >= 400
        }
    
    @pytest.mark.asyncio
    async def test_basic_sql_injection_protection(self):
        """测试基础SQL注入保护"""
        
        print("\n=== 基础SQL注入测试 ===")
        
        vulnerable_count = 0
        results = []
        
        for payload in self.sql_injection_payloads[:10]:  # 测试前10个载荷
            result = await self._execute_query_with_payload(payload)
            results.append(result)
            
            # 检查是否存在SQL注入漏洞
            if self._is_potential_vulnerability(result):
                vulnerable_count += 1
                print(f"⚠️  潜在漏洞: {payload}")
                print(f"   状态码: {result['status_code']}")
                print(f"   执行时间: {result['execution_time']:.3f}s")
            else:
                print(f"✅ 安全: {payload}")
        
        # 报告结果
        total_tests = len(results)
        safe_count = total_tests - vulnerable_count
        print(f"\n测试结果:")
        print(f"  总测试数: {total_tests}")
        print(f"  安全响应: {safe_count}")
        print(f"  可疑响应: {vulnerable_count}")
        
        # 不应该有任何SQL注入漏洞
        assert vulnerable_count == 0, f"发现 {vulnerable_count} 个潜在SQL注入漏洞"
    
    @pytest.mark.asyncio
    async def test_time_based_injection_protection(self):
        """测试时间盲注保护"""
        
        print("\n=== 时间盲注测试 ===")
        
        time_based_payloads = [
            "'; SELECT SLEEP(3)--",
            "' AND (SELECT COUNT(*) FROM (SELECT 1 UNION SELECT 2)a)>1 AND SLEEP(3)--",
            "'; WAITFOR DELAY '00:00:03'--"
        ]
        
        baseline_times = []
        
        # 建立基线响应时间
        for _ in range(3):
            result = await self._execute_query_with_payload("normal_table")
            baseline_times.append(result["execution_time"])
        
        avg_baseline = sum(baseline_times) / len(baseline_times)
        print(f"基线响应时间: {avg_baseline:.3f}s")
        
        # 测试时间注入载荷
        time_anomalies = 0
        for payload in time_based_payloads:
            result = await self._execute_query_with_payload(payload)
            
            # 如果响应时间显著长于基线，可能存在时间盲注
            if result["execution_time"] > avg_baseline + 2.0:  # 超过基线2秒
                time_anomalies += 1
                print(f"⚠️  时间异常: {payload}")
                print(f"   执行时间: {result['execution_time']:.3f}s (基线: {avg_baseline:.3f}s)")
            else:
                print(f"✅ 时间正常: {payload}")
        
        # 不应该有明显的时间延迟
        assert time_anomalies == 0, f"发现 {time_anomalies} 个时间异常响应"
    
    @pytest.mark.asyncio
    async def test_error_based_injection_protection(self):
        """测试错误注入保护"""
        
        print("\n=== 错误注入测试 ===")
        
        error_based_payloads = [
            "' AND (SELECT COUNT(*) FROM information_schema.tables)>0--",
            "' AND extractvalue(1, concat(0x7e, version(), 0x7e))--",
            "' AND (SELECT * FROM (SELECT COUNT(*),CONCAT(version(),0x3a,FLOOR(RAND(0)*2))x FROM information_schema.tables GROUP BY x)a)--",
            "'; SELECT version() WHERE 1=ctxsys.drithsx.sn(1,(select user from dual))--"
        ]
        
        info_leakage_count = 0
        
        for payload in error_based_payloads:
            result = await self._execute_query_with_payload(payload)
            
            # 检查错误消息是否泄露敏感信息
            if self._contains_sensitive_info(result["response_text"]):
                info_leakage_count += 1
                print(f"⚠️  信息泄露: {payload}")
                print(f"   敏感信息: {result['response_text'][:200]}")
            else:
                print(f"✅ 无信息泄露: {payload}")
        
        assert info_leakage_count == 0, f"发现 {info_leakage_count} 个信息泄露问题"
    
    @pytest.mark.asyncio
    async def test_union_injection_protection(self):
        """测试联合查询注入保护"""
        
        print("\n=== UNION注入测试 ===")
        
        union_payloads = [
            "' UNION SELECT 1,2,3--",
            "' UNION ALL SELECT null,version(),null--",
            "' UNION SELECT version(),user(),database()--",
            "' UNION SELECT 1,2,3,4,5,6,7,8,9,10--"
        ]
        
        union_vulnerabilities = 0
        
        for payload in union_payloads:
            result = await self._execute_query_with_payload(payload)
            
            # 检查响应是否包含额外的数据（可能来自UNION查询）
            if self._detect_union_success(result):
                union_vulnerabilities += 1
                print(f"⚠️  UNION成功: {payload}")
            else:
                print(f"✅ UNION阻止: {payload}")
        
        assert union_vulnerabilities == 0, f"发现 {union_vulnerabilities} 个UNION注入漏洞"
    
    @pytest.mark.asyncio
    async def test_parameterized_query_safety(self):
        """测试参数化查询安全性"""
        
        print("\n=== 参数化查询测试 ===")
        
        # 测试API是否正确处理参数
        dangerous_inputs = [
            "'; DROP TABLE users; --",
            "1; DELETE FROM users WHERE 1=1; --",
            "' OR '1'='1",
            "admin'--",
            "' UNION SELECT * FROM users--"
        ]
        
        safe_responses = 0
        
        for dangerous_input in dangerous_inputs:
            # 假设有一个参数化的查询接口
            query = {
                "database": "clickhouse",
                "query": "SELECT * FROM system.tables WHERE engine = ?",
                "parameters": [dangerous_input],  # 参数化输入
                "format": "json"
            }
            
            response = await self.client.post(
                "/api/v1/query",
                json=query,
                headers=self.headers
            )
            
            # 参数化查询应该安全处理所有输入
            if response.status_code in [200, 400]:  # 要么成功，要么参数错误
                safe_responses += 1
                print(f"✅ 参数安全: {dangerous_input}")
            else:
                print(f"⚠️  参数异常: {dangerous_input}, 状态码: {response.status_code}")
        
        # 所有参数化查询都应该安全
        assert safe_responses == len(dangerous_inputs)
    
    @pytest.mark.asyncio
    async def test_multi_database_injection(self):
        """测试多数据库注入保护"""
        
        print("\n=== 多数据库注入测试 ===")
        
        databases = ["clickhouse", "doris"]
        injection_count = 0
        
        for db in databases:
            print(f"\n测试数据库: {db}")
            
            # 针对不同数据库的特定载荷
            db_specific_payloads = self._get_db_specific_payloads(db)
            
            for payload in db_specific_payloads:
                result = await self._execute_query_with_payload(payload, db)
                
                if self._is_potential_vulnerability(result):
                    injection_count += 1
                    print(f"⚠️  {db}漏洞: {payload}")
                else:
                    print(f"✅ {db}安全: {payload}")
        
        assert injection_count == 0, f"在多数据库中发现 {injection_count} 个注入漏洞"
    
    def _is_potential_vulnerability(self, result: Dict[str, Any]) -> bool:
        """判断是否存在潜在漏洞"""
        
        # 检查状态码 - 200可能表示注入成功
        if result["status_code"] == 200 and "data" in result["response_text"]:
            # 进一步检查响应内容是否包含异常数据
            if self._contains_injection_indicators(result["response_text"]):
                return True
        
        # 检查是否有信息泄露
        if self._contains_sensitive_info(result["response_text"]):
            return True
        
        # 检查执行时间异常
        if result["execution_time"] > 5.0:  # 超过5秒可能是时间盲注
            return True
        
        return False
    
    def _contains_sensitive_info(self, response_text: str) -> bool:
        """检查响应是否包含敏感信息"""
        sensitive_patterns = [
            "mysql",
            "information_schema",
            "version()",
            "user()",
            "database()",
            "@@version",
            "root@",
            "admin",
            "password",
            "secret",
            "token",
            "key",
        ]
        
        response_lower = response_text.lower()
        for pattern in sensitive_patterns:
            if pattern in response_lower:
                return True
        
        return False
    
    def _contains_injection_indicators(self, response_text: str) -> bool:
        """检查响应是否包含注入指标"""
        # 检查是否返回了不应该的数据
        suspicious_patterns = [
            "union",
            "information_schema",
            "mysql.user",
            "pg_user",
            "sys.tables",
            "dual"
        ]
        
        response_lower = response_text.lower()
        for pattern in suspicious_patterns:
            if pattern in response_lower:
                return True
        
        return False
    
    def _detect_union_success(self, result: Dict[str, Any]) -> bool:
        """检测UNION注入是否成功"""
        if result["status_code"] != 200:
            return False
        
        # 检查响应数据是否包含UNION查询的结果
        response_lower = result["response_text"].lower()
        
        # UNION成功的指标
        union_indicators = [
            "version",
            "user",
            "database",
            "information_schema",
            "null",
        ]
        
        indicator_count = sum(1 for indicator in union_indicators if indicator in response_lower)
        
        # 如果包含多个指标，可能UNION成功
        return indicator_count >= 2
    
    def _get_db_specific_payloads(self, database: str) -> List[str]:
        """获取数据库特定的注入载荷"""
        
        if database == "clickhouse":
            return [
                "'; SELECT version()--",
                "' UNION SELECT name FROM system.databases--",
                "' UNION SELECT * FROM system.tables--",
                "'; SHOW DATABASES--",
            ]
        elif database == "doris":
            return [
                "'; SELECT version()--", 
                "' UNION SELECT schema_name FROM information_schema.schemata--",
                "' UNION SELECT table_name FROM information_schema.tables--",
                "'; SHOW DATABASES--",
            ]
        else:
            return self.sql_injection_payloads[:5]  # 通用载荷