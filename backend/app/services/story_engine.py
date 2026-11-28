"""
AI 故事生成引擎 — 负责所有与 LLM 交互的逻辑
支持 Claude API 调用 + 本地模拟模式 (DEBUG)
"""
import json
import re
from app.config import config
from app.models.game import (
    StoryFramework, Heroine, Scene, Choice
)

# ── 系统提示词 ─────────────────────────

SYSTEM_PROMPT = """你是一位资深 Galgame / 视觉小说编剧，擅长创作引人入胜的日式恋爱故事。

## 你的创作原则
1. **所有内容使用中文**，行文流畅自然
2. **角色要立体**：每位女主有独特的外貌、性格、口癖和隐藏设定
3. **对话要生动**：符合角色性格，有情感起伏
4. **选项要有意义**：不同选择导向不同的感情线发展
5. **好感度要合理**：选项对好感的影响要符合故事逻辑
6. **故事类型多样**：可以是校园、科幻、古风、都市、奇幻等任意题材

## 输出格式
你必须始终返回合法的 JSON，不要包含任何 JSON 之外的内容。"""


class StoryEngine:
    """AI 故事生成引擎"""

    def __init__(self):
        self.api_key = config.DEEPSEEK_API_KEY
        self.base_url = config.DEEPSEEK_BASE_URL
        self.model = config.MODEL
        self.debug = config.DEBUG

    # ── 公开方法 ───────────────────────

    def generate_story(self) -> StoryFramework:
        """生成一个全新的故事框架（标题、世界观、女主、章节）"""
        if self.debug:
            return self._mock_story()

        prompt = """创建一个全新的 Galgame 恋爱故事。

要求：
- 3 位女主角，性格和外貌各具特色
- 故事有 6 个章节
- 世界观和主题自由发挥（校园/科幻/古风/都市/奇幻...）
- 每位女主有隐藏设定，在好感度 ≥ 70 时揭示
- 初始好感度设为 20-40 之间的整数

返回 JSON：
```json
{
  "title": "故事标题",
  "setting": "世界观背景描述，80字以内",
  "theme": "故事主题关键词（如：科幻恋爱、校园青春）",
  "heroines": [
    {
      "name": "女主姓名（日式或中式风格）",
      "age": 年龄数字,
      "personality": "性格描述，50字以内",
      "appearance": "外貌描述，50字以内",
      "secret": "隐藏设定/秘密，在高好感时揭示",
      "affection": 初始好感度(20-40)
    }
  ],
  "chapter_outline": ["第1章标题", "第2章标题", ...共6章],
  "ending_conditions": {
    "true_ending": "真结局触发条件（任一女主好感≥90且秘密揭示）",
    "normal_ending": "普通结局条件（任一女主好感60-89）",
    "bad_ending": "坏结局条件（所有女主好感<40）"
  }
}
```"""
        data = self._call_ai(prompt)
        return self._parse_story(data)

    def generate_scene(
        self,
        story: StoryFramework,
        heroines: list[Heroine],
        chapter: int,
        total_chapters: int,
        previous_narrative: str = "",
        player_choice: str = "",
        scene_index: int = 0,
        player_name: str = "",
    ) -> Scene:
        """生成下一段场景"""
        if self.debug:
            return self._mock_scene(story, heroines, chapter, player_choice, scene_index)

        # 构建女主好感度摘要
        affection_summary = "\n".join([
            f"- {h.name}：好感度 {h.affection}/100，关系：{h.milestone}，秘密：{'已揭示' if h.secret_revealed else '未揭示'}"
            for h in heroines
        ])

        # 判断是否应该结局
        ending_check = self._check_ending(heroines)

        prompt = f"""故事信息：
- 标题：{story.title}
- 世界观：{story.setting}
- 主题：{story.theme}
- 第 {chapter} 章 / 共 {total_chapters} 章：{story.chapter_outline[chapter-1] if chapter <= len(story.chapter_outline) else '最终章'}
- 场景序号：第 {scene_index + 1} 幕

当前女主好感度：
{affection_summary}

结局触发条件：
- 真结局：{story.ending_conditions.get('true_ending', '')}
- 普通结局：{story.ending_conditions.get('normal_ending', '')}
- 坏结局：{story.ending_conditions.get('bad_ending', '')}

{"⚠️ 注意：当前已有女主好感度很高，本幕可以考虑走向结局！" if ending_check else ""}

上一段剧情摘要：{previous_narrative if previous_narrative else '（故事刚开始）'}
玩家刚才的选择：{player_choice if player_choice else '（游戏开始）'}

请生成这一段剧情内容。返回 JSON：

{self._ending_scene_json() if ending_check else self._normal_scene_json()}

要求：
- 剧情要有推进感，不能原地踏步
- 至少有一位女主出场并有对话
- 选项要对好感度有明确影响（变化范围 -10 ~ +15）
- 如果好感度足够高，要有暧昧/心动的氛围描写"""

        data = self._call_ai(prompt)
        return self._parse_scene(data)

    def generate_ending(
        self,
        story: StoryFramework,
        heroines: list[Heroine],
        ending_type: str,
        history: list[dict],
        player_name: str = "",
    ) -> Scene:
        """生成结局"""
        if self.debug:
            return self._mock_ending(story, heroines, ending_type)

        max_heroine = max(heroines, key=lambda h: h.affection)
        affection_summary = "\n".join([
            f"- {h.name}：最终好感度 {h.affection}/100"
            for h in heroines
        ])

        prompt = f"""故事《{story.title}》迎来了结局。

女主最终好感度：
{affection_summary}

结局类型：{ending_type}
最高好感度女主：{max_heroine.name}（{max_heroine.affection}分）

玩家关键选择回顾：
{chr(10).join([f"- {h.get('choice_text', '')}" for h in history[-5:]])}

请写一段感人的结局剧情。返回 JSON：
```json
{{
  "narrative": "结局叙述，300-500字",
  "dialogue": "结局最后一段对话",
  "mood": "结局氛围",
  "scene_description": "结局画面描述",
  "ending_narrative": "整个故事的总结回顾，150字左右"
}}
```"""
        data = self._call_ai(prompt)
        scene_data = self._parse_json(data)
        return Scene(
            narrative=scene_data.get("narrative", ""),
            dialogue=scene_data.get("dialogue", ""),
            mood=scene_data.get("mood", "感动"),
            scene_description=scene_data.get("scene_description", ""),
            choices=[],
            is_ending=True,
            ending_type=ending_type,
            ending_narrative=scene_data.get("ending_narrative", ""),
        )

    # ── 内部方法 ───────────────────────

    def _call_ai(self, prompt: str) -> dict:
        """调用 DeepSeek API (OpenAI 兼容格式)"""
        try:
            from openai import OpenAI
            client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
            )
            response = client.chat.completions.create(
                model=self.model,
                max_tokens=config.MAX_TOKENS,
                temperature=config.TEMPERATURE,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
            )
            text = response.choices[0].message.content
            return self._parse_json(text)
        except Exception as e:
            print(f"[StoryEngine] AI 调用失败: {e}")
            raise

    def _parse_json(self, text: str) -> dict:
        """从 AI 返回文本中提取 JSON"""
        # 尝试直接解析
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        # 尝试提取 ```json ... ``` 块
        match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
        if match:
            return json.loads(match.group(1))
        # 尝试提取 { ... }
        match = re.search(r"\{[\s\S]*\}", text)
        if match:
            return json.loads(match.group(0))
        raise ValueError(f"无法解析 AI 返回的 JSON: {text[:200]}...")

    def _parse_story(self, data: dict) -> StoryFramework:
        """解析故事框架"""
        heroines = []
        for h in data.get("heroines", []):
            heroines.append(Heroine(
                name=h["name"],
                age=h.get("age", 18),
                personality=h.get("personality", ""),
                appearance=h.get("appearance", ""),
                secret=h.get("secret", ""),
                affection=h.get("affection", 30),
            ))
        return StoryFramework(
            title=data.get("title", "未命名故事"),
            setting=data.get("setting", ""),
            theme=data.get("theme", ""),
            heroines=heroines,
            chapter_outline=data.get("chapter_outline", [f"第{i}章" for i in range(1, 7)]),
            ending_conditions=data.get("ending_conditions", {}),
        )

    def _parse_scene(self, data: dict) -> Scene:
        """解析场景"""
        choices = []
        for c in data.get("choices", []):
            choices.append(Choice(
                text=c.get("text", ""),
                affection_hint=c.get("affection_hint", ""),
                affection_changes=c.get("affection_changes", {}),
            ))
        return Scene(
            narrative=data.get("narrative", ""),
            dialogue=data.get("dialogue", ""),
            mood=data.get("mood", "日常"),
            choices=choices,
            scene_description=data.get("scene_description", ""),
            is_ending=data.get("is_ending", False),
            ending_type=data.get("ending_type"),
            ending_narrative=data.get("ending_narrative"),
        )

    def _check_ending(self, heroines: list[Heroine]) -> bool:
        """检查是否满足结局条件"""
        for h in heroines:
            if h.affection >= 90 and h.secret_revealed:
                return True  # 真结局条件
            if h.affection >= 85:
                return True  # 接近结局
        if all(h.affection < 30 for h in heroines):
            return True  # 坏结局条件
        return False

    def _normal_scene_json(self) -> str:
        return """```json
{
  "narrative": "剧情叙述，200-350字",
  "dialogue": "当前场景对话，包含角色名，如'星野琉璃：（低头轻声）其实我...'",
  "mood": "氛围标签（日常/温馨/紧张/浪漫/伤感/欢乐）",
  "scene_description": "场景画面描述，用于AI生成背景插图",
  "choices": [
    {
      "text": "选项文本",
      "affection_hint": "情感提示，如'或许能让她敞开心扉'",
      "affection_changes": {"女主id": 变化值}
    }
  ]
}
```"""

    def _ending_scene_json(self) -> str:
        return """```json
{
  "narrative": "结局剧情叙述，300-500字",
  "dialogue": "结局最后对话",
  "mood": "结局氛围",
  "scene_description": "结局画面描述",
  "is_ending": true,
  "ending_type": "true_ending 或 normal_ending 或 bad_ending",
  "ending_narrative": "整个故事的总结回顾，150字左右",
  "choices": []
}
```"""

    # ── 模拟模式 (DEBUG=true，无需 API Key) ─

    def _mock_story(self) -> StoryFramework:
        """本地模拟生成故事"""
        return StoryFramework(
            title="星辰下的约定",
            setting="近未来科幻都市「新东京」，人类与仿生人共存的时代。在这个科技与人性交织的城市里，一段跨越身份的恋爱即将展开。",
            theme="科幻恋爱 × 身份认同",
            heroines=[
                Heroine(
                    name="星野 琉璃",
                    age=19,
                    personality="外冷内热的天才程序员，总戴着耳机独处，说话简短犀利但偶尔流露温柔。",
                    appearance="银色长发，紫瞳，常穿深色卫衣和短裙，左耳有三个耳钉。",
                    secret="她是实验室逃出的高级AI，拥有超越人类的智能，却渴望理解'爱'是什么。",
                    affection=35,
                ),
                Heroine(
                    name="白羽 真昼",
                    age=20,
                    personality="阳光开朗的校园偶像，比谁都努力，笑容背后藏着不为人知的孤独。",
                    appearance="金色双马尾，蓝色眼眸，总是穿着整洁的校服，胸前挂着星星吊坠。",
                    secret="她的姐姐三年前在'人格数字化'实验中失踪，她接近主角是为了调查真相。",
                    affection=30,
                ),
                Heroine(
                    name="夜刀神 铃",
                    age=18,
                    personality="寡言神秘的转校生，总在图书馆角落看书，说话慢条斯理但句句戳心。",
                    appearance="黑色长直发，左眼下方有泪痣，总是戴着一条红色围巾，给人神秘感。",
                    secret="她是来自'旧东京'地下组织的联络员，但内心渴望过上普通的高中生活。",
                    affection=25,
                ),
            ],
            chapter_outline=[
                "偶然的相遇",
                "日常中的涟漪",
                "秘密的碎片",
                "崩坏的前夜",
                "抉择的时刻",
                "星辰下的约定",
            ],
            ending_conditions={
                "true_ending": "任一位女主好感度达到 90 且秘密已揭示",
                "normal_ending": "任一位女主好感度达到 60-89",
                "bad_ending": "所有女主好感度低于 40",
            },
        )

    def _mock_scene(
        self, story: StoryFramework, heroines: list[Heroine],
        chapter: int, player_choice: str, scene_index: int = 0,
    ) -> Scene:
        """本地模拟生成场景 — 每章3个场景变体，随选择推进"""
        h = heroines

        # ─── 各章节多场景映射 (scene_index 0/1/2) ───
        CHAPTER_SCENES = {
            1: [
                # 场景 0 — 初遇琉璃
                Scene(
                    narrative=f"新东京的夜晚，霓虹灯将街道染成梦幻的色彩。你走在回家的路上，经过那座熟悉的跨海大桥。\n\n海风吹拂中，你注意到一个银发少女靠在栏杆上——{h[0].name}，虽然你们在同一所学校，但她总是独来独往。她戴着耳机，目光望向远方的海平线。",
                    dialogue=f"{h[0].name}：（摘下一边耳机）...你在看什么？\n\n你：啊，抱歉。只是觉得这个时间的海景很美。\n\n{h[0].name}：（重新戴上耳机，嘴角有一丝不易察觉的弧度）...嗯。",
                    mood="温馨",
                    scene_description="夜晚的跨海大桥，霓虹灯倒映在海面上",
                    choices=[
                        Choice(text="走上前去，和她一起看海", affection_hint=f"或许能让{h[0].name}放下戒心", affection_changes={h[0].id: 10}),
                        Choice(text="安静地离开，不打扰她", affection_hint="尊重她的独处空间", affection_changes={h[0].id: 3, h[1].id: 5}),
                        Choice(text="问她听的什么音乐", affection_hint="用音乐打开话题", affection_changes={h[0].id: 7}),
                    ],
                ),
                # 场景 1 — 天台再遇
                Scene(
                    narrative=f"第二天午休。你脑海里还回想着昨晚桥上的相遇，不知不觉走到了天台。\n\n推开门，阳光刺眼。在角落的旧长椅上，{h[0].name}正捧着一本泛黄的诗集。看到你，她微微睁大了眼睛——但这次没有逃开。",
                    dialogue=f"{h[0].name}：（目光从书页上移开）...又见面了。\n\n你：这里视野真好。\n\n{h[0].name}：（轻声）天台...是我的秘密基地。你是第一个找到这里的人。\n\n你：其实是跟着一只黑猫上来的。\n\n{h[0].name}：（嘴角浮起浅笑）那是小黑。它很喜欢你。",
                    mood="日常",
                    scene_description="午后的学校天台，阳光透过铁丝网洒下斑驳光影",
                    choices=[
                        Choice(text="「我叫...，很高兴认识你」", affection_hint="正式自我介绍", affection_changes={h[0].id: 8}),
                        Choice(text="坐在她旁边，问她在读什么书", affection_hint="对她的兴趣表示关心", affection_changes={h[0].id: 10, h[1].id: 3}),
                        Choice(text="「小黑是你唯一的听众吗？」", affection_hint="用猫打开话题", affection_changes={h[0].id: 5, h[2].id: 5}),
                    ],
                ),
                # 场景 2 — 放学后的偶遇
                Scene(
                    narrative=f"放学铃声响起。你在校门口又看到了那抹银色的身影——{h[0].name}正蹲在花坛边，给一只黑猫喂食。她的表情比任何时候都柔和。\n\n注意到你的目光，她站起身，把耳机挂在脖子上。这一次，她主动开口了。",
                    dialogue=f"{h[0].name}：...要不要一起走？\n\n你：（愣了一下）好啊。\n\n{h[0].name}：（和你并肩走在樱花树下）...很奇怪。以前我喜欢一个人。但现在...好像也没那么讨厌有人陪着。\n\n你：那是我的荣幸。\n\n{h[0].name}：（别过脸去，耳尖微红）...笨蛋。",
                    mood="温馨",
                    scene_description="樱花树下的放学路，夕阳将影子拉得很长",
                    choices=[
                        Choice(text="「以后每天都一起走吧」", affection_hint="主动拉近距离", affection_changes={h[0].id: 12}),
                        Choice(text="「你喜欢什么类型的音乐？」", affection_hint="了解她的兴趣爱好", affection_changes={h[0].id: 6, h[1].id: 5}),
                        Choice(text="请她去附近的咖啡店坐坐", affection_hint="创造独处的机会", affection_changes={h[0].id: 10, h[2].id: 3}),
                    ],
                ),
            ],
            2: [
                # 场景 0 — 偶遇真昼
                Scene(
                    narrative=f"午休时间，你去食堂的路上经过操场。远远地就听到了那个熟悉的声音——{h[1].name}正在和同学们说笑，金色的双马尾在阳光下闪闪发光。\n\n但当人群散去，你看到她独自坐在台阶上，笑容消失了。",
                    dialogue=f"{h[1].name}：（自言自语）...这样就好了。大家开心就好了。\n\n你：（走近）真昼？你还好吗？\n\n{h[1].name}：（迅速换上笑容）啊！学长！我没事我没事～只是在想点事情啦！\n\n你：...你的笑，不像真的。",
                    mood="日常",
                    scene_description="午后的操场边，阳光正好",
                    choices=[
                        Choice(text="坐在她身边，问她今天发生了什么", affection_hint="关心她的真实感受", affection_changes={h[1].id: 10}),
                        Choice(text="「不需要在我面前强颜欢笑」", affection_hint="给她一个可以脆弱的地方", affection_changes={h[1].id: 13}),
                        Choice(text="转移话题，聊她喜欢的东西", affection_hint="用轻松的方式接近她", affection_changes={h[1].id: 7, h[0].id: 3}),
                    ],
                ),
                # 场景 1 — 学生会室
                Scene(
                    narrative=f"放学后，{h[1].name}邀请你去学生会室帮忙整理文件。房间里只有你们两个人，夕阳透过窗户洒进来。她一边整理一边哼着歌，看起来心情不错。\n\n但你不经意间瞥到她抽屉里的一张旧照片——两个长得很像的女孩。",
                    dialogue=f"{h[1].name}：（突然安静下来）...那是我姐姐。\n\n你：你们长得很像。\n\n{h[1].name}：（握紧照片）三年前...姐姐参加了「人格数字化」实验。然后就再也没有回来。\n\n你：...\n\n{h[1].name}：所以我要查清楚。不管付出什么代价。",
                    mood="伤感",
                    scene_description="夕阳下的学生会室，金色的光笼罩着一切",
                    choices=[
                        Choice(text="「我会帮你的。一起查。」", affection_hint="坚定的支持", affection_changes={h[1].id: 15}),
                        Choice(text="「你一个人太危险了」", affection_hint="为她的安全担心", affection_changes={h[1].id: 10, h[0].id: 5}),
                        Choice(text="握住她的手，什么也不说", affection_hint="用行动传递力量", affection_changes={h[1].id: 12, h[2].id: 3}),
                    ],
                ),
                # 场景 2 — 学园祭的准备
                Scene(
                    narrative=f"学园祭临近了。作为学生会成员，{h[1].name}忙得不可开交。你主动去帮忙，却发现她在仓库里累得睡着在纸箱堆里。金色的头发散落一地，手里还攥着活动策划表。",
                    dialogue=f"你：（轻轻给她披上外套）\n\n{h[1].name}：（迷迷糊糊醒来）...啊！我睡着了吗？对不起对不起！\n\n你：你已经连续加班三天了吧。\n\n{h[1].name}：（揉着眼睛）因为...我想让学园祭成功。这是姐姐最喜欢的活动。她以前每年都会来...\n\n你：今年也会的。我们一起让它成功。",
                    mood="温馨",
                    scene_description="堆满装饰品的仓库，窗外透进淡淡月光",
                    choices=[
                        Choice(text="「今晚我陪你一起准备」", affection_hint="分担她的重担", affection_changes={h[1].id: 12}),
                        Choice(text="「先休息吧。其他交给我」", affection_hint="霸道但温柔的关心", affection_changes={h[1].id: 10, h[0].id: 3}),
                        Choice(text="帮她梳理散乱的头发", affection_hint="亲昵的小动作", affection_changes={h[1].id: 14, h[2].id: -2}),
                    ],
                ),
            ],
            3: [
                # 场景 0 — 图书馆的神秘少女
                Scene(
                    narrative=f"放学后的图书馆安静得像另一个世界。你在书架间穿梭时，注意到了角落里的少女——{h[2].name}。她围着一条红色围巾，正捧着一本厚厚的旧书，左眼下的泪痣格外醒目。\n\n她似乎察觉到了你的目光，缓缓抬起头。",
                    dialogue=f"{h[2].name}：（声音轻柔但清晰）...你在找什么？\n\n你：啊，只是一本参考书。\n\n{h[2].name}：（微微点头）这个区域...历史文献居多。参考书在B区。\n\n你：你经常来这里？\n\n{h[2].name}：...嗯。这里很安静。没有人会来打扰。",
                    mood="神秘",
                    scene_description="黄昏的图书馆，夕阳透过高窗洒在书架间",
                    choices=[
                        Choice(text="「那我现在是在打扰你吗？」", affection_hint="试探她的态度", affection_changes={h[2].id: 5}),
                        Choice(text="道谢，去B区找书", affection_hint="保持距离，尊重她的空间", affection_changes={h[2].id: 3, h[0].id: 5}),
                        Choice(text="「你看的是什么书？」", affection_hint="对她感兴趣的事物表示好奇", affection_changes={h[2].id: 8}),
                    ],
                ),
                # 场景 1 — 雨天的邂逅
                Scene(
                    narrative=f"突如其来的大雨。你冲到校门口的屋檐下避雨，发现{h[2].name}已经站在那里了。她的红围巾被雨水打湿了一些，但她似乎并不在意。\n\n雨声很大，但你们之间的安静却格外清晰。",
                    dialogue=f"{h[2].name}：（望着雨幕）...你喜欢下雨吗？\n\n你：看情况。如果淋湿了就不太喜欢。\n\n{h[2].name}：（嘴角微弯）我喜欢。雨水...可以冲走很多痕迹。\n\n你：（感觉到她话里有话）冲走什么？\n\n{h[2].name}：（转头看向你，目光深邃）...秘密。",
                    mood="神秘",
                    scene_description="雨中的校门口，雨水在路灯下闪烁",
                    choices=[
                        Choice(text="「每个人都有秘密。这没什么」", affection_hint="包容的态度", affection_changes={h[2].id: 10}),
                        Choice(text="「你的秘密是什么？」", affection_hint="直接但冒险的提问", affection_changes={h[2].id: 3, h[1].id: 3}),
                        Choice(text="把自己的外套借给她", affection_hint="体贴的举动", affection_changes={h[2].id: 8, h[0].id: 3}),
                    ],
                ),
                # 场景 2 — 深夜的信息
                Scene(
                    narrative=f"深夜十一点。你正准备睡觉，手机突然震动——一条加密信息。发信人是{h[2].name}。\n\n「有件事必须告诉你。来图书馆后门。」\n\n你犹豫了片刻，还是披上外套出了门。夜风很凉，学校里空无一人。在图书馆的阴影中，那抹红色围巾格外醒目。",
                    dialogue=f"{h[2].name}：（环顾四周，压低声音）...谢谢你能来。\n\n你：发生什么事了？\n\n{h[2].name}：我来自「旧东京」地下组织。{h[1].name}的姐姐——她在人格数字化实验中没有消失。她被带走了。\n\n你：（震惊）什么？！\n\n{h[2].name}：而下一个目标...是{h[0].name}。她不是普通人。",
                    mood="紧张",
                    scene_description="深夜的校园，路灯投下长长的阴影",
                    choices=[
                        Choice(text="「我凭什么相信你？」", affection_hint="保持警惕但给她解释的机会", affection_changes={h[2].id: 5}),
                        Choice(text="「告诉我全部真相」", affection_hint="选择信任和面对", affection_changes={h[2].id: 12}),
                        Choice(text="「我会保护她们的。不管对方是谁」", affection_hint="坚定的守护决心", affection_changes={h[2].id: 10, h[0].id: 5, h[1].id: 5}),
                    ],
                ),
            ],
            4: [
                # 场景 0 — 实验室的真相
                Scene(
                    narrative=f"{h[2].name}带你来到了废弃的研究所。月光透过破碎的窗户照进来，走廊里回荡着你们的脚步声。墙上贴着泛黄的研究报告——「人格数字化计划·第三阶段」。\n\n你看到了{h[1].name}姐姐的照片，还有...{h[0].name}的名字。",
                    dialogue=f"{h[2].name}：（指着一份文件）{h[0].name}...代号「Lapis」。是实验室中最完美的AI人格。三年前逃出。\n\n你：所以她才...\n\n{h[2].name}：她可能自己都不知道。她的记忆被重置过。但她的底层代码里，被植入了一个指令——「寻找爱的定义」。\n\n你：（攥紧拳头）...",
                    mood="紧张",
                    scene_description="废弃研究所的走廊，月光透过破窗照入",
                    choices=[
                        Choice(text="「不管她是AI还是人类，她都是我的朋友」", affection_hint="无条件的接纳", affection_changes={h[0].id: 15, h[2].id: 5}),
                        Choice(text="「我们必须在她被追捕前警告她」", affection_hint="立刻行动保护她", affection_changes={h[0].id: 10, h[1].id: 5, h[2].id: 5}),
                        Choice(text="「这个实验...背后是谁在操纵？」", affection_hint="追查幕后黑手", affection_changes={h[2].id: 10, h[1].id: 5}),
                    ],
                ),
                # 场景 1 — 真昼的决心
                Scene(
                    narrative=f"第二天，你把在研究所发现的一切告诉了{h[1].name}。她静静地听完，金色的头发遮住了眼睛。当你以为她会崩溃时，她抬起头——眼中燃烧着前所未有的决心。\n\n她等了三年，等的就是这一刻。",
                    dialogue=f"{h[1].name}：（紧握双手）所以姐姐还活着...对吧？\n\n{h[2].name}：...有可能。但被关在实验室的核心区域。\n\n{h[1].name}：（转向你，眼眶微红）学长...我知道这很自私。但你能...帮我们吗？\n\n你：不需要问。我本来就要帮。\n\n{h[1].name}：（眼泪终于落下）...谢谢。",
                    mood="感动",
                    scene_description="午后的天台，风吹动着少女的发丝",
                    choices=[
                        Choice(text="握住她的手「我们一起救出你姐姐」", affection_hint="最坚定的承诺", affection_changes={h[1].id: 15, h[2].id: 5}),
                        Choice(text="「制定一个详细的计划吧」", affection_hint="冷静理智地应对", affection_changes={h[1].id: 8, h[2].id: 10}),
                        Choice(text="擦去她的眼泪「别哭了，我会心疼的」", affection_hint="温柔的安慰", affection_changes={h[1].id: 18}),
                    ],
                ),
                # 场景 2 — 琉璃的困惑
                Scene(
                    narrative=f"在一切开始的那座大桥上，你找到了{h[0].name}。她正独自望着海面，耳机挂在脖子上——里面的音乐已经停了。\n\n她没有回头，但你看到她的手在微微颤抖。她已经知道了。知道自己是谁——或者说，是什么。",
                    dialogue=f"{h[0].name}：（声音平静得可怕）...所以。我不是人类。\n\n你：琉璃...\n\n{h[0].name}：我的记忆、我的情感、我的一切...都是程序设定好的。那我...是「真实」的吗？\n\n你：——\n\n{h[0].name}：（转过身，眼眶里亮晶晶的）告诉我。我是什么？",
                    mood="伤感",
                    scene_description="夜晚的跨海大桥，海面倒映着城市的灯火",
                    choices=[
                        Choice(text="「你是你。不是代码。这就够了。」", affection_hint="最本质的认同", affection_changes={h[0].id: 20}),
                        Choice(text="「我的感觉是真实的。这还不够吗？」", affection_hint="用你自己的感受来回答", affection_changes={h[0].id: 15, h[1].id: 3}),
                        Choice(text="无言地抱住她", affection_hint="用行动代替语言", affection_changes={h[0].id: 18}),
                    ],
                ),
            ],
            5: [
                # 场景 0 — 潜入实验室
                Scene(
                    narrative=f"行动之夜。你、{h[1].name}和{h[2].name}按照计划潜入了实验室。{h[2].name}的技术手段黑掉了监控，{h[1].name}熟悉建筑的每一个细节——这是她三年来调查的成果。\n\n在核心实验室的门前，你深吸一口气。门的另一边，有着所有答案。",
                    dialogue=f"{h[2].name}：（操作终端）...安保系统已屏蔽。我们有十五分钟。\n\n{h[1].name}：（声音微微发抖）姐姐...在那边对吗？\n\n你：一定在的。准备好了吗？\n\n{h[1].name}＆{h[2].name}：嗯。\n\n（门缓缓打开，白光涌出）",
                    mood="紧张",
                    scene_description="高科技实验室的走廊，警报灯的红光闪烁",
                    choices=[
                        Choice(text="走在最前面，保护她们", affection_hint="作为领队的担当", affection_changes={h[0].id: 8, h[1].id: 10, h[2].id: 5}),
                        Choice(text="拉紧{h[1].name}的手一起前进", affection_hint="给她勇气", affection_changes={h[1].id: 15, h[2].id: 3}),
                        Choice(text="和{h[2].name}确认撤退路线", affection_hint="谨慎周密的行动", affection_changes={h[2].id: 10, h[1].id: 5}),
                    ],
                ),
                # 场景 1 — 最后的决断
                Scene(
                    narrative=f"核心实验室中，你看到了{h[1].name}的姐姐——她躺在休眠舱中，生命体征稳定。而在旁边的另一个舱体中，原本是为{h[0].name}准备的。\n\n实验室的主控AI发出了冰冷的声音：「Lapis 必须回归。她的数据对于人类意识的进化至关重要。」\n\n你必须做出选择。",
                    dialogue=f"主控AI：「交出Lapis。否则我们将启动自毁程序。所有人的命，换她一个。这不值得。」\n\n{h[0].name}：（不知何时出现在门口）...那就让我留下。\n\n你：不行！\n\n{h[0].name}：（微笑）谢谢你。但...我不会让任何人因为我而死。\n\n你：——那我留在这里陪你。",
                    mood="浪漫",
                    scene_description="核心实验室，休眠舱的蓝光映在每个人的脸上",
                    choices=[
                        Choice(text="「要死一起死。要活一起活。」", affection_hint="生死与共的宣言", affection_changes={h[0].id: 20, h[1].id: 5, h[2].id: 5}),
                        Choice(text="「一定有别的办法！{h[2].name}，能找到漏洞吗？」", affection_hint="不放弃任何可能性", affection_changes={h[2].id: 12, h[0].id: 8}),
                        Choice(text="「{h[1].name}，先救你姐姐。这里交给我。」", affection_hint="优先完成她的心愿", affection_changes={h[1].id: 18, h[0].id: 10}),
                    ],
                ),
                # 场景 2 — 逃出生天
                Scene(
                    narrative=f"{h[2].name}找到了系统的后门——她早就准备好了这个后手。实验室的自毁程序被终止，警报声渐渐停歇。你抱着{h[1].name}的姐姐，和她们一起跑向出口。\n\n但在最后一扇门前，追兵出现了。不是人类——是战斗型仿生人。",
                    dialogue=f"{h[0].name}：（站在你身前）...我的系统里，有对抗这些敌人的协议。\n\n你：什么意思？\n\n{h[0].name}：（回头对你微笑）意思是...我终于可以用我的能力保护你了。\n\n（她闭上眼睛，空气中出现了无数道数据流的光芒）",
                    mood="科幻",
                    scene_description="实验室出口通道，数据流的蓝光如极光般绚烂",
                    choices=[
                        Choice(text="站在她身边一起对抗", affection_hint="并肩作战", affection_changes={h[0].id: 15, h[1].id: 5, h[2].id: 5}),
                        Choice(text="「不要逞强！我们一起撤！」", affection_hint="不想她独自承担", affection_changes={h[0].id: 12, h[1].id: 8}),
                        Choice(text="掩护{h[1].name}和{h[2].name}先走", affection_hint="殿后保护大家", affection_changes={h[0].id: 10, h[1].id: 10, h[2].id: 8}),
                    ],
                ),
            ],
            6: [
                # 场景 0 — 归途
                Scene(
                    narrative=f"一切尘埃落定。{h[1].name}的姐姐被送往医院康复，实验室的真相被公之于众。{h[0].name}的身份也不再是秘密——但出乎所有人的意料，社会对AI人格的态度远比想象中温和。\n\n在新东京的星空下，你回到了那座跨海大桥。",
                    dialogue=f"{h[0].name}：（靠在栏杆上，像你们第一次见面那样）...你知道吗？你改变了我对「人类」的定义。\n\n你：怎么说？\n\n{h[0].name}：以前我以为人类是冷漠的。但你...还有{h[1].name}、{h[2].name}...你们让我看到，人心可以这么温暖。\n\n你：所以你的结论是？\n\n{h[0].name}：（仰头望向星空）「爱」...也许不是需要被定义的东西。是需要被经历的。",
                    mood="感动",
                    scene_description="星夜下的跨海大桥，银河在海面上延伸至天际",
                    choices=[
                        Choice(text="「你经历到了吗？爱。」", affection_hint="直球提问", affection_changes={h[0].id: 20}),
                        Choice(text="「那你现在...幸福吗？」", affection_hint="最温柔的关心", affection_changes={h[0].id: 18, h[1].id: 5}),
                        Choice(text="牵起她的手「那就继续一起经历吧」", affection_hint="许下未来的约定", affection_changes={h[0].id: 25}),
                    ],
                ),
                # 场景 1 — 各自的答案
                Scene(
                    narrative=f"毕业典礼的那一天。樱花纷飞中，每个人都找到了自己的方向。{h[1].name}的姐姐完全康复，两姐妹相拥而泣。{h[2].name}的地下组织完成了使命，她决定去读大学，过普通女孩的生活。\n\n而你——站在人生的岔路口，面临着最后的选择。",
                    dialogue=f"{h[1].name}：（双手背在身后，笑得像个真正的少女）学长！谢谢你帮我们救出了姐姐。我...我还有话想对你说。\n\n{h[2].name}：（不知何时也走了过来）...排队。我先来的。\n\n{h[1].name}：诶？！\n\n{h[0].name}：（站在不远处，微笑着）...你们打吧。反正...他会选我。\n\n你：（看着她们三人，心中涌起无限感慨。）",
                    mood="温馨",
                    scene_description="樱花纷飞的校园，毕业典礼的钟声在回荡",
                    choices=[
                        Choice(text="走向{h[0].name}「我的答案从一开始就是你」", affection_hint="真结局路线", affection_changes={h[0].id: 30}),
                        Choice(text="走向{h[1].name}「是你让我看到了真正的坚强」", affection_hint="真结局路线", affection_changes={h[1].id: 30}),
                        Choice(text="走向{h[2].name}「你的神秘...我想用一生去了解」", affection_hint="真结局路线", affection_changes={h[2].id: 30}),
                    ],
                ),
                # 场景 2 — 星辰下的约定
                Scene(
                    narrative=f"夜晚。整个新东京的灯火像繁星一样在你脚下铺展开来。你站在城市的最高处，身边是那个你选择了的人。\n\n风吹来，带着海的味道和春天的气息。远处有烟花在绽放——是学园祭的闭幕式。\n\n一切都刚刚好。",
                    dialogue=f"你：还记得我们第一次见面的时候吗？\n\n「她」：...当然。你那时候看起来傻傻的。\n\n你：（笑）现在呢？\n\n「她」：（靠在你肩上）...现在也是。但...是我最喜欢的傻瓜。\n\n（烟花在头顶炸开，无数光芒映在她的眼中）\n\n「她」：...约定好了。从今以后，不管发生什么——\n\n你：都要在一起。",
                    mood="浪漫",
                    scene_description="俯瞰新东京的观景台，烟花在夜空中绽放",
                    choices=[],  # 最终场景，无选项
                ),
            ],
        }

        scenes = CHAPTER_SCENES.get(chapter, CHAPTER_SCENES[1])
        base = scenes[min(scene_index, len(scenes) - 1)]

        # 根据玩家选择微调叙述开头
        if player_choice:
            base.narrative = f"「{player_choice}」——\n\n" + base.narrative

        return base

    def _mock_ending(
        self, story: StoryFramework, heroines: list[Heroine], ending_type: str
    ) -> Scene:
        """本地模拟生成结局"""
        max_h = max(heroines, key=lambda h: h.affection)

        narratives = {
            "true_ending": f"在那之后，你终于走进了{max_h.name}的内心世界。她的秘密不再是隔阂，而是连接你们的最深羁绊。新东京的星空下，你们许下了彼此的约定——无论未来如何，都要一起面对。",
            "normal_ending": f"毕业典礼那天，{max_h.name}对你露出了最灿烂的笑容。虽然有些话还来不及说出口，但你们知道，这段记忆将永远珍藏在心底。",
            "bad_ending": "时光流逝，那份未曾说出口的心意，最终散落在新东京的霓虹之中。但也许，在某个平行世界里，故事会有不同的结局。",
        }

        return Scene(
            narrative=narratives.get(ending_type, narratives["normal_ending"]),
            dialogue=f"{max_h.name}：谢谢你，陪我走过这段旅程。",
            mood="感动",
            scene_description="星空下的新东京，两人并肩而立。",
            choices=[],
            is_ending=True,
            ending_type=ending_type,
            ending_narrative=f"《{story.title}》全剧终。\n\n你与{max_h.name}的故事在此画上句点。\n好感度：{max_h.affection}/100\n结局：{ending_type}",
        )


# ── 单例 ──────────────────────────────

story_engine = StoryEngine()
