"""
游戏会话管理器 — 编排游戏流程 + JSON 文件持久化
"""
import json, os
from app.models.game import (
    GameState, StoryFramework, Heroine, Scene, Choice,
    GameResponse, NewGameRequest,
)
from app.services.story_engine import story_engine
from app.services.affection_system import affection_system
from app.config import config

# ── 存储 ──
_sessions: dict[str, GameState] = {}
SAVE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "saved_sessions")


def _session_path(session_id: str) -> str:
    os.makedirs(SAVE_DIR, exist_ok=True)
    return os.path.join(SAVE_DIR, f"{session_id}.json")


def _save_to_disk(state: GameState):
    """将会话序列化到 JSON 文件"""
    try:
        data = state.model_dump()
        with open(_session_path(state.session_id), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[Save] 保存会话失败: {e}")


def _load_from_disk(session_id: str) -> GameState | None:
    """从 JSON 文件恢复会话"""
    path = _session_path(session_id)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return GameState.model_validate(data)
    except Exception as e:
        print(f"[Load] 加载会话失败 {session_id}: {e}")
        return None


def _remove_from_disk(session_id: str):
    """删除磁盘上的会话文件"""
    path = _session_path(session_id)
    try:
        if os.path.exists(path):
            os.remove(path)
    except Exception as e:
        print(f"[Remove] 删除会话文件失败: {e}")


class GameManager:
    """游戏会话管理"""

    def new_from_prebuilt(self, story_data: dict, player_name: str) -> GameResponse:
        """从预生成故事创建游戏"""
        story = self._parse_prebuilt_story(story_data)
        first_scene_data = story_data.get("first_scene", {})
        first_scene = self._parse_prebuilt_scene(first_scene_data, story.heroines)
        first_scene = self._replace_player(first_scene, player_name)

        # 加载预生成的章节场景
        chapter_scenes_raw = story_data.get("chapter_scenes", {})
        chapter_scenes = {}
        for ch_str, scenes_list in chapter_scenes_raw.items():
            parsed_scenes = []
            for sdata in scenes_list:
                scene = self._parse_prebuilt_scene(sdata, story.heroines)
                scene = self._replace_player(scene, player_name)
                parsed_scenes.append(scene)
            chapter_scenes[int(ch_str)] = parsed_scenes

        state = GameState(
            story=story,
            heroines=story.heroines,
            current_chapter=1,
            total_chapters=len(story.chapter_outline),
            current_scene=first_scene,
            is_started=True,
            player_name=player_name,
            story_id=story_data.get("type_id", ""),
            chapter_scenes=chapter_scenes,
        )

        _sessions[state.session_id] = state
        _save_to_disk(state)
        return self._to_response(state)

    def list_sessions(self) -> list[dict]:
        """列出活跃会话"""
        result = []
        for sid, s in _sessions.items():
            result.append({
                "session_id": sid,
                "story_title": s.story.title if s.story else "",
                "chapter": s.current_chapter,
                "total_chapters": s.total_chapters,
                "heroines": [{"name": h.name, "affection": h.affection} for h in s.heroines],
                "is_ended": s.is_ended,
                "player_name": s.player_name,
                "story_id": s.story_id,
            })
        return result

    def new_game(self, request: NewGameRequest) -> GameResponse:
        """创建新游戏（实时 AI 生成）"""
        story = story_engine.generate_story()
        state = GameState(
            story=story,
            heroines=story.heroines,
            current_chapter=1,
            total_chapters=len(story.chapter_outline),
            player_name=request.player_name,
        )
        first_scene = story_engine.generate_scene(
            story=story, heroines=state.heroines,
            chapter=1, total_chapters=state.total_chapters, scene_index=0,
            player_name=request.player_name,
        )
        state.current_scene = first_scene
        state.is_started = True

        _sessions[state.session_id] = state
        _save_to_disk(state)
        return self._to_response(state)

    def make_choice(self, session_id: str, choice_id: str) -> GameResponse:
        """玩家做出选择"""
        state = _sessions.get(session_id)
        if not state:
            state = _load_from_disk(session_id)
            if state:
                _sessions[session_id] = state
            else:
                raise ValueError(f"游戏会话不存在: {session_id}")
        if state.is_ended:
            raise ValueError("游戏已结束，请创建新游戏")
        if not state.current_scene:
            raise ValueError("当前场景异常")

        chosen = self._find_choice(state.current_scene.choices, choice_id)
        if not chosen:
            raise ValueError(f"选项不存在: {choice_id}")

        events = affection_system.apply_choice(
            state.heroines, chosen.affection_changes
        )

        state.history.append({
            "chapter": state.current_chapter,
            "choice_text": chosen.text,
            "scene_summary": state.current_scene.narrative[:100] + "...",
            "events": events,
        })

        # 计算当前章节已完成的场景数
        chapter_scenes_done = [
            h for h in state.history
            if h["chapter"] == state.current_chapter
        ]
        scene_index = len(chapter_scenes_done)

        # 每章 2 个场景后推进到下一章
        if scene_index >= 2 and state.current_chapter < state.total_chapters:
            state.current_chapter += 1
            scene_index = 0

        prev_narrative = state.current_scene.narrative[-200:]

        # 优先使用预生成的章节场景
        prebuilt = state.chapter_scenes.get(state.current_chapter, [])
        if scene_index < len(prebuilt):
            next_scene = prebuilt[scene_index]
            # 兼容：从磁盘恢复后场景是 dict，需转回 Scene 对象
            if isinstance(next_scene, dict):
                next_scene = self._parse_prebuilt_scene(next_scene, state.heroines)
            # 替换主角名字
            next_scene = self._replace_player(next_scene, state.player_name)
            # 在叙述前加上玩家选择
            if chosen.text:
                next_scene.narrative = f"「{chosen.text}」——\n\n" + next_scene.narrative
        else:
            # 预生成场景不够用，调用 AI 生成
            next_scene = story_engine.generate_scene(
                story=state.story,
                heroines=state.heroines,
                chapter=state.current_chapter,
                total_chapters=state.total_chapters,
                previous_narrative=prev_narrative,
                player_choice=chosen.text,
                scene_index=scene_index,
                player_name=state.player_name,
            )

        # 结局处理：预生成场景无选项=结局；无预生成场景时用 _should_end
        is_prebuilt_end = (scene_index < len(prebuilt) and len(next_scene.choices) == 0)
        is_final_chapter = self._should_end(state) and scene_index >= len(prebuilt)

        if next_scene.is_ending or is_prebuilt_end or is_final_chapter:
            if is_prebuilt_end:
                # 预生成的结局场景，直接使用，不调 AI
                next_scene.is_ending = True
                ending_type = affection_system.determine_ending(state.heroines)
                next_scene.ending_type = ending_type
                state.current_scene = next_scene
                state.is_ended = True
                state.ending_type = ending_type
            else:
                ending_type = affection_system.determine_ending(state.heroines)
                ending_scene = story_engine.generate_ending(
                    story=state.story, heroines=state.heroines,
                    ending_type=ending_type, history=state.history,
                    player_name=state.player_name,
                )
                ending_scene = self._replace_player(ending_scene, state.player_name)
                state.current_scene = ending_scene
                state.is_ended = True
                state.ending_type = ending_type
        else:
            state.current_scene = next_scene

        _sessions[session_id] = state
        _save_to_disk(state)
        return self._to_response(state, events=events)

    def get_state(self, session_id: str) -> GameResponse:
        """获取当前游戏状态"""
        state = _sessions.get(session_id)
        if not state:
            state = _load_from_disk(session_id)
            if state:
                _sessions[session_id] = state
            else:
                raise ValueError(f"游戏会话不存在: {session_id}")
        return self._to_response(state)

    # ── 内部方法 ──

    def _find_choice(self, choices: list[Choice], choice_id: str) -> Choice | None:
        for c in choices:
            if c.id == choice_id:
                return c
        return None

    def _should_end(self, state: GameState) -> bool:
        if state.current_chapter >= state.total_chapters:
            return True
        for h in state.heroines:
            if h.affection >= 90 and h.secret_revealed:
                return True
        if all(h.affection < 20 for h in state.heroines):
            return True
        return False

    def _replace_player(self, scene: Scene, player_name: str) -> Scene:
        """替换场景中的 {player} 占位符"""
        if not player_name:
            return scene
        scene.narrative = scene.narrative.replace("{player}", player_name)
        scene.dialogue = scene.dialogue.replace("{player}", player_name)
        for c in scene.choices:
            c.text = c.text.replace("{player}", player_name)
            c.affection_hint = c.affection_hint.replace("{player}", player_name)
        return scene

    def _parse_prebuilt_story(self, data: dict) -> StoryFramework:
        heroines = []
        for h in data.get("heroines", []):
            heroines.append(Heroine(
                name=h["name"], age=h.get("age", 18),
                personality=h.get("personality", ""),
                appearance=h.get("appearance", ""),
                secret=h.get("secret", ""),
                affection=h.get("affection", 30),
            ))
        return StoryFramework(
            title=data.get("title", ""),
            setting=data.get("setting", ""),
            theme=data.get("theme", ""),
            heroines=heroines,
            chapter_outline=data.get("chapter_outline", []),
            ending_conditions=data.get("ending_conditions", {}),
        )

    def _parse_prebuilt_scene(self, data: dict, heroines: list[Heroine]) -> Scene:
        choices = []
        for c in data.get("choices", []):
            changes = {}
            for key, val in c.get("affection_changes", {}).items():
                idx = int(key)
                if idx < len(heroines):
                    changes[heroines[idx].id] = val
            choices.append(Choice(
                text=c.get("text", ""),
                affection_hint=c.get("affection_hint", ""),
                affection_changes=changes,
            ))
        return Scene(
            narrative=data.get("narrative", ""),
            dialogue=data.get("dialogue", ""),
            mood=data.get("mood", "日常"),
            scene_description=data.get("scene_description", ""),
            choices=choices,
        )

    def _to_response(self, state: GameState, events: list[str] | None = None) -> GameResponse:
        scene = state.current_scene
        return GameResponse(
            session_id=state.session_id,
            story_title=state.story.title if state.story else "",
            chapter=state.current_chapter,
            total_chapters=state.total_chapters,
            narrative=scene.narrative if scene else "",
            dialogue=scene.dialogue if scene else "",
            mood=scene.mood if scene else "",
            scene_description=scene.scene_description if scene else "",
            choices=scene.choices if scene else [],
            heroines=state.heroines,
            is_ended=state.is_ended,
            ending_type=state.ending_type,
            ending_narrative=scene.ending_narrative if scene else None,
        )


game_manager = GameManager()
