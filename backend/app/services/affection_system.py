"""
好感度系统 + 角色状态管理
- 好感度增减逻辑
- 吃醋/嫉妒机制
- 关系里程碑
- 秘密揭示
"""
from app.models.game import Heroine


# ── 关系里程碑阈值 ─────────────────────

MILESTONES = [
    (0,   "陌路"),
    (20,  "初识"),
    (35,  "留意"),
    (50,  "好感"),
    (65,  "暧昧"),
    (80,  "心动"),
    (90,  "深爱"),
    (100, "羁绊"),
]

SECRET_REVEAL_THRESHOLD = 70   # 好感度 ≥ 70 触发秘密揭示
JEALOUSY_PENALTY = 3           # 对其他女主的吃醋扣分


class AffectionSystem:
    """好感度计算引擎"""

    def apply_choice(
        self,
        heroines: list[Heroine],
        affection_changes: dict[str, int],
    ) -> list[str]:
        """
        应用玩家的选择，更新所有女主好感度。
        返回触发的事件列表（用于前端展示）。
        """
        events: list[str] = []

        # 1. 应用直接影响
        for heroine in heroines:
            if heroine.id in affection_changes:
                change = affection_changes[heroine.id]
                self._adjust_affection(heroine, change, events)

        # 2. 吃醋机制：被偏爱的女主之外，其他人的微妙反应
        favored = self._favored_heroine(affection_changes)
        if favored:
            for heroine in heroines:
                if heroine.id != favored and heroine.affection >= 35:
                    self._adjust_affection(heroine, -JEALOUSY_PENALTY, events)
                    events.append(f"💔 {heroine.name} 似乎有些在意...")

        # 3. 检查里程碑和秘密
        for heroine in heroines:
            self._check_milestone(heroine, events)
            self._check_secret(heroine, events)

        return events

    def determine_ending(self, heroines: list[Heroine]) -> str:
        """根据最终好感度判定结局类型"""
        max_affection = max(h.affection for h in heroines)
        best_girl = max(heroines, key=lambda h: h.affection)

        if max_affection >= 90 and best_girl.secret_revealed:
            return "true_ending"
        elif max_affection >= 60:
            return "normal_ending"
        else:
            return "bad_ending"

    # ── 内部方法 ───────────────────────

    def _adjust_affection(self, heroine: Heroine, delta: int, events: list[str]):
        """调整好感度并记录事件"""
        old = heroine.affection
        heroine.affection = max(0, min(100, heroine.affection + delta))
        new = heroine.affection

        if delta > 0 and new != old:
            if delta >= 10:
                events.append(f"❤️ {heroine.name} 好感度大幅上升！(+{delta})")
            else:
                events.append(f"💕 {heroine.name} 好感度提升 +{delta}")
        elif delta < 0 and new != old:
            events.append(f"💧 {heroine.name} 好感度下降 {delta}")

    def _favored_heroine(self, changes: dict[str, int]) -> str | None:
        """找出本次被偏爱的女主（加最多的那个）"""
        if not changes:
            return None
        best_id = max(changes, key=changes.get)
        if changes[best_id] >= 5:
            return best_id
        return None

    def _check_milestone(self, heroine: Heroine, events: list[str]):
        """检查并更新关系里程碑"""
        new_milestone = heroine.milestone
        for threshold, label in MILESTONES:
            if heroine.affection >= threshold:
                new_milestone = label

        if new_milestone != heroine.milestone:
            old_milestone = heroine.milestone
            heroine.milestone = new_milestone
            events.append(
                f"✨ 与 {heroine.name} 的关系从「{old_milestone}」"
                f"升级为「{new_milestone}」！"
            )

    def _check_secret(self, heroine: Heroine, events: list[str]):
        """检查是否揭示秘密"""
        if (
            heroine.affection >= SECRET_REVEAL_THRESHOLD
            and not heroine.secret_revealed
        ):
            heroine.secret_revealed = True
            events.append(
                f"🔓 {heroine.name} 向你敞开了心扉！\n"
                f"   「{heroine.secret}」"
            )


class CharacterManager:
    """角色状态管理器"""

    @staticmethod
    def status_card(heroine: Heroine) -> str:
        """生成角色状态卡（调试用）"""
        bar = "█" * (heroine.affection // 10) + "░" * (10 - heroine.affection // 10)
        return (
            f"{heroine.name}（{heroine.age}岁）\n"
            f"  性格：{heroine.personality}\n"
            f"  好感：[{bar}] {heroine.affection}/100  {heroine.milestone}\n"
            f"  秘密：{'✅ 已揭示' if heroine.secret_revealed else '🔒 未揭示'}"
        )

    @staticmethod
    def affection_bar(heroine: Heroine) -> dict:
        """前端用：好感度条数据"""
        return {
            "id": heroine.id,
            "name": heroine.name,
            "affection": heroine.affection,
            "milestone": heroine.milestone,
            "secret_revealed": heroine.secret_revealed,
            "appearance": heroine.appearance,
        }


# ── 单例 ──────────────────────────────

affection_system = AffectionSystem()
character_manager = CharacterManager()
