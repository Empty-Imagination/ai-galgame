"""
Galgame 核心数据模型
"""
from pydantic import BaseModel, Field
from typing import Optional
import uuid


# ── 女主 ──────────────────────────────

class Heroine(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    name: str                              # 角色名
    age: int                               # 年龄
    personality: str                       # 性格描述
    appearance: str                        # 外貌描述
    secret: str                            # 隐藏设定 (好感度达标后揭示)
    affection: int = 30                    # 当前好感度 (0-100)
    secret_revealed: bool = False          # 秘密是否已揭示
    milestone: str = "初识"                # 当前关系阶段


# ── 故事框架 ───────────────────────────

class StoryFramework(BaseModel):
    title: str                             # 故事标题
    setting: str                           # 世界观 / 背景
    theme: str                             # 主题
    heroines: list[Heroine]                # 3位女主
    chapter_outline: list[str]             # 章节大纲
    ending_conditions: dict[str, str]      # 结局条件说明


# ── 选项 ───────────────────────────────

class Choice(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:6])
    text: str                              # 选项文本
    affection_hint: str = ""               # 情感提示 (如 "可能会拉近和她的距离")
    affection_changes: dict[str, int] = {} # {heroine_id: 好感变化}


# ── 场景 ───────────────────────────────

class Scene(BaseModel):
    narrative: str                         # 剧情叙述文本
    dialogue: str = ""                     # 当前对话内容
    mood: str = "日常"                     # 氛围标签
    choices: list[Choice] = []             # 玩家可选行动
    scene_description: str = ""            # 场景画面描述
    is_ending: bool = False                # 是否为结局场景
    ending_type: Optional[str] = None      # 结局类型: true_ending / normal_ending / bad_ending
    ending_narrative: Optional[str] = None # 结局总结文本


# ── 游戏状态 ───────────────────────────

class GameState(BaseModel):
    session_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    story: Optional[StoryFramework] = None
    heroines: list[Heroine] = []
    current_chapter: int = 0
    total_chapters: int = 6
    current_scene: Optional[Scene] = None
    history: list[dict] = []               # [{choice_text, scene_summary, ...}]
    is_started: bool = False
    is_ended: bool = False
    ending_type: Optional[str] = None
    player_name: str = ""                   # 主角名字
    story_id: str = ""                      # 故事类型 ID
    chapter_scenes: dict = {}               # 预生成的章节场景 {chapter: [Scene]}


# ── API 请求 / 响应 ────────────────────

class NewGameRequest(BaseModel):
    """创建新游戏"""
    player_name: str = "你"


class ChoiceRequest(BaseModel):
    """玩家做出选择"""
    session_id: str
    choice_id: str


class GameResponse(BaseModel):
    """游戏状态响应"""
    session_id: str
    story_title: str = ""
    chapter: int = 0
    total_chapters: int = 6
    narrative: str = ""
    dialogue: str = ""
    mood: str = ""
    scene_description: str = ""
    choices: list[Choice] = []
    heroines: list[Heroine] = []
    is_ended: bool = False
    ending_type: Optional[str] = None
    ending_narrative: Optional[str] = None
