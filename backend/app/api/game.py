"""
游戏 API 路由
"""
import json, os
from fastapi import APIRouter, HTTPException
from app.models.game import NewGameRequest, ChoiceRequest, GameResponse
from app.services.game_manager import game_manager

router = APIRouter(prefix="/api/game", tags=["game"])

# 故事库路径
STORIES_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "stories")


@router.get("/stories")
def list_stories():
    """获取预生成的故事列表"""
    index_path = os.path.join(STORIES_DIR, "index.json")
    if not os.path.exists(index_path):
        return {"stories": []}
    with open(index_path, "r", encoding="utf-8") as f:
        stories = json.load(f)
    return {"stories": stories}


@router.post("/new", response_model=GameResponse)
def new_game(request: NewGameRequest = NewGameRequest()):
    """创建新游戏：AI 实时生成（备用）"""
    try:
        return game_manager.new_game(request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建游戏失败: {str(e)}")


@router.post("/new-from-story")
def new_from_story(data: dict):
    """从预生成故事创建游戏（秒开）"""
    story_id = data.get("story_id", "")
    player_name = data.get("player_name", "玩家")

    if not story_id:
        raise HTTPException(status_code=400, detail="请选择故事类型")

    story_path = os.path.join(STORIES_DIR, f"{story_id}.json")
    if not os.path.exists(story_path):
        raise HTTPException(status_code=404, detail=f"故事不存在: {story_id}")

    try:
        with open(story_path, "r", encoding="utf-8") as f:
            story_data = json.load(f)
        return game_manager.new_from_prebuilt(story_data, player_name)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"启动失败: {str(e)}")


@router.post("/choose", response_model=GameResponse)
def make_choice(request: ChoiceRequest):
    """玩家选择 → 好感度 → 下一段剧情"""
    try:
        return game_manager.make_choice(request.session_id, request.choice_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"处理选择失败: {str(e)}")


@router.get("/state/{session_id}", response_model=GameResponse)
def get_state(session_id: str):
    """获取游戏状态（断线重连）"""
    try:
        return game_manager.get_state(session_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/sessions")
def list_sessions():
    """列出活跃的游戏会话（继续游戏用）"""
    sessions = game_manager.list_sessions()
    return {"sessions": sessions}
