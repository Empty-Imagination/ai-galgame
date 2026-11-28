# -*- coding: utf-8 -*-
import json, os, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.path.insert(0, os.path.dirname(__file__))
"""
预生成故事库 — 调用 DeepSeek API 一次性生成多种类型故事
运行: python generate_stories.py
"""

from openai import OpenAI
from app.config import config

client = OpenAI(
    api_key=config.DEEPSEEK_API_KEY,
    base_url=config.DEEPSEEK_BASE_URL,
)

SYSTEM_PROMPT = """你是一位资深 Galgame 编剧。你需要创建一个完整的恋爱故事框架，包含第一幕场景。
返回严格合法的 JSON，不要包含任何 JSON 之外的内容。"""

# 4 种故事类型
STORY_TYPES = [
    {
        "id": "school",
        "label": "🏫 校园青春",
        "theme_hint": "日式高中校园恋爱，青春、社团、学园祭、青梅竹马",
    },
    {
        "id": "scifi",
        "label": "🤖 科幻未来",
        "theme_hint": "近未来科幻，仿生人、虚拟世界、星际旅行、身份认同",
    },
    {
        "id": "fantasy",
        "label": "⚔️ 古风仙侠",
        "theme_hint": "古代仙侠世界，修真、妖魔、江湖恩怨、宿命轮回",
    },
    {
        "id": "urban",
        "label": "🌃 都市悬疑",
        "theme_hint": "现代都市，职场、悬疑、秘密组织、都市传说",
    },
]

PROMPT_TEMPLATE = """创建一个全新的 Galgame 恋爱故事。

## 故事要求
- 类型：{theme_hint}
- 3 位女主角，性格和外貌各具特色
- 6 个章节
- 每位女主有隐藏设定（在好感度 ≥ 70 时揭示）
- 初始好感度设为 20-40 的整数

## 输出格式
返回 JSON：
```json
{{
  "title": "故事标题",
  "setting": "世界观背景描述，80字以内",
  "theme": "主题关键词",
  "heroines": [
    {{
      "name": "女主姓名",
      "age": 年龄,
      "personality": "性格描述，50字以内",
      "appearance": "外貌描述，50字以内",
      "secret": "隐藏设定/秘密",
      "affection": 30
    }}
  ],
  "chapter_outline": ["第1章", "第2章", ...共6章],
  "ending_conditions": {{
    "true_ending": "真结局条件",
    "normal_ending": "普通结局条件",
    "bad_ending": "坏结局条件"
  }},
  "first_scene": {{
    "narrative": "开篇剧情叙述，200-350字",
    "dialogue": "开篇对话（含角色名），如'星野琉璃：（低头）你来了...'",
    "mood": "氛围标签",
    "scene_description": "场景画面描述",
    "choices": [
      {{
        "text": "选项文本",
        "affection_hint": "情感提示",
        "affection_changes": {{"0": 10}}
      }}
    ]
  }}
}}
```

注意：choices 中的 affection_changes 的 key 使用数字索引（"0", "1", "2"）代表对应位置的女主。"""


def generate_story(story_type: dict) -> dict:
    """调用 AI 生成一个故事"""
    prompt = PROMPT_TEMPLATE.format(theme_hint=story_type["theme_hint"])
    print(f"  Generating [{story_type['label']}] ...", end=" ", flush=True)

    try:
        resp = client.chat.completions.create(
            model=config.MODEL,
            max_tokens=4096,
            temperature=0.9,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        )
        text = resp.choices[0].message.content
        # Parse JSON
        data = json.loads(extract_json(text))
        data["type_id"] = story_type["id"]
        data["type_label"] = story_type["label"]
        print("OK")
        return data
    except Exception as e:
        print(f"FAIL: {e}")
        return None


def extract_json(text: str) -> str:
    """从 AI 回复中提取 JSON"""
    import re
    try:
        json.loads(text)
        return text
    except:
        pass
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
    if match:
        return match.group(1)
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        return match.group(0)
    raise ValueError(f"Cannot parse JSON from: {text[:200]}")


def main():
    output_dir = os.path.join(os.path.dirname(__file__), "stories")
    os.makedirs(output_dir, exist_ok=True)

    stories = []
    for st in STORY_TYPES:
        data = generate_story(st)
        if data:
            stories.append(data)
            # Save individual file
            fpath = os.path.join(output_dir, f"{st['id']}.json")
            with open(fpath, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print(f"  Saved: {fpath}")

    # Save index
    index = []
    for s in stories:
        index.append({
            "id": s["type_id"],
            "label": s["type_label"],
            "title": s["title"],
            "theme": s["theme"],
            "setting": s["setting"][:60],
            "heroine_count": len(s.get("heroines", [])),
        })

    with open(os.path.join(output_dir, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)

    print(f"\nDone! {len(stories)}/{len(STORY_TYPES)} stories generated.")
    print(f"Output: {output_dir}")


if __name__ == "__main__":
    main()
