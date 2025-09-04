"""
主入口文件 - 现在重定向到新的app.py实现。

这个文件保持向后兼容性，实际的应用实例来自app.py。
Epic 1完成后，所有API功能都在app.py中实现。
"""

# 导入完整的应用实例
from .app import app

# 保持向后兼容性
if __name__ == "__main__":
    import uvicorn
    import os
    
    # 从环境变量读取配置
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", 8000))
    reload = os.getenv("RELOAD", "true").lower() == "true"
    
    print(f"Starting Universal Query API on {host}:{port}")
    
    uvicorn.run(
        "query_api.main:app",
        host=host,
        port=port,
        reload=reload,
        access_log=True
    )