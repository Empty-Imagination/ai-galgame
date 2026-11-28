"""
应用配置：从环境变量加载
"""
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # DeepSeek API
    DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "")
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"

    PORT: int = int(os.getenv("PORT", "8000"))
    DEBUG: bool = os.getenv("DEBUG", "true").lower() == "true"

    # AI 模型配置
    MODEL: str = "deepseek-v4-pro"
    MAX_TOKENS: int = 4096
    TEMPERATURE: float = 0.85

    # 游戏配置
    MAX_CHAPTERS: int = 6
    HEROINE_COUNT: int = 3
    CHOICES_PER_SCENE: int = 3


config = Config()
