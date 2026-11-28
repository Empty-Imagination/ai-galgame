"""
星海恋曲 — 微信小程序后端入口
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.game import router as game_router
from app.config import config

app = FastAPI(
    title="星海恋曲",
    description="AI 驱动的恋爱模拟游戏后端",
    version="0.1.0",
)

# CORS（允许小程序和前端调用）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(game_router)


@app.get("/")
def root():
    return {
        "service": "星海恋曲 API",
        "version": "0.1.0",
        "docs": "/docs",
        "debug_mode": config.DEBUG,
    }


# ── 启动入口 ──────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=config.PORT,
        reload=True,
    )
