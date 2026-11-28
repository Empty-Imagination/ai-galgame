#!/usr/bin/env python3
"""将 backend/stories/*.json 转换为 miniprogram/utils/demo.js 的场景图格式"""
import json, os

STORIES_DIR = os.path.join(os.path.dirname(__file__), 'backend', 'stories')
OUTPUT = os.path.join(os.path.dirname(__file__), 'miniprogram', 'utils', 'demo.js')

STORY_IDS = ['school', 'fantasy', 'scifi', 'urban']

# 女主数据（从各 story JSON 提取）
HEROINES = {}
STORY_TITLES = {}

def load_story(story_id):
    path = os.path.join(STORIES_DIR, f'{story_id}.json')
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)

def aff_to_array(aff_dict, count=3):
    """将 {"0": 5, "2": -3} 转为 [5, 0, -3]"""
    result = [0] * count
    for k, v in aff_dict.items():
        idx = int(k)
        if idx < count:
            result[idx] = v
    return result

def convert_scene(scene_data, scene_id, chapter, next_scene_id, is_ending=False):
    """将后端场景转为主题图节点"""
    choices = []
    for i, c in enumerate(scene_data.get('choices', [])):
        aff = aff_to_array(c.get('affection_changes', {}))
        # 所有选择都导向同一个下一场景（线性推进）
        nxt = next_scene_id if next_scene_id else None
        choices.append({
            'text': c['text'],
            'hint': c.get('affection_hint', ''),
            'next': nxt if nxt else f'_end_{i}',
            'aff': aff,
        })

    return {
        'chapter': chapter,
        'narrative': scene_data.get('narrative', ''),
        'dialogue': scene_data.get('dialogue', ''),
        'mood': scene_data.get('mood', '日常'),
        'choices': choices,
        'is_ending': is_ending or (next_scene_id is None and len(scene_data.get('choices', [])) == 0),
        'ending_type': 'normal_ending',
        'ending_narrative': scene_data.get('narrative', '')[-200:] if is_ending else '',
    }

def build_scene_graph(story_data):
    """构建完整场景图"""
    scenes = {}

    # first_scene → intro
    first = story_data['first_scene']
    scenes['intro'] = {
        'chapter': 1,
        'narrative': first['narrative'],
        'dialogue': first['dialogue'],
        'mood': first.get('mood', '日常'),
        'choices': [{
            'text': c['text'],
            'hint': c.get('affection_hint', ''),
            'next': 'ch1_s0',
            'aff': aff_to_array(c.get('affection_changes', {})),
        } for c in first.get('choices', [])],
    }

    # chapter_scenes — 线性推进
    chapter_scenes = story_data.get('chapter_scenes', {})
    chapter_keys = sorted(int(k) for k in chapter_scenes.keys())
    total_chapters = len(chapter_keys)

    prev_id = None
    for ch_idx, ch_num in enumerate(chapter_keys):
        scenes_list = chapter_scenes[str(ch_num)]
        for s_idx, scene_data in enumerate(scenes_list):
            scene_id = f'ch{ch_num}_s{s_idx}'

            # 确定下一个场景
            if s_idx + 1 < len(scenes_list):
                next_id = f'ch{ch_num}_s{s_idx + 1}'
            elif ch_idx + 1 < len(chapter_keys):
                next_ch = chapter_keys[ch_idx + 1]
                next_id = f'ch{next_ch}_s0'
            else:
                next_id = None  # 最后一个场景

            is_last = (next_id is None)
            scenes[scene_id] = convert_scene(
                scene_data, scene_id, ch_num,
                next_scene_id=next_id, is_ending=is_last
            )

    # 最后一个场景是结局
    last_key = f'ch{chapter_keys[-1]}_s{len(chapter_scenes[str(chapter_keys[-1])]) - 1}'
    if last_key in scenes:
        scenes[last_key]['is_ending'] = True
        scenes[last_key]['choices'] = []
        # 根据好感度决定结局类型（简化）
        last_scene_data = chapter_scenes[str(chapter_keys[-1])][-1]
        scenes[last_key]['ending_narrative'] = last_scene_data.get('narrative', '')[-int(len(last_scene_data.get('narrative',''))/2):]

    return scenes

def main():
    all_data = {}

    for sid in STORY_IDS:
        print(f'Processing {sid}...')
        data = load_story(sid)
        STORY_TITLES[sid] = data['title']
        HEROINES[sid] = data['heroines']
        all_data[sid] = build_scene_graph(data)
        scene_count = len(all_data[sid])
        print(f'  {sid}: {scene_count} scenes')

    # 生成 JS 文件
    with open(OUTPUT, 'w', encoding='utf-8') as f:
        f.write('/**\n')
        f.write(' * 完整离线故事引擎\n')
        f.write(' * 从 backend/stories/*.json 自动生成\n')
        f.write(' * 所有分支剧情预编写，无需 AI 后端\n')
        f.write(' */\n\n')

        f.write('const SCENES = {};\n\n')

        for sid in STORY_IDS:
            f.write(f'// ═══════════════ {STORY_TITLES[sid]} ═══════════════\n')
            f.write(f"SCENES['{sid}'] = ")
            f.write(json.dumps(all_data[sid], ensure_ascii=False, indent=2))
            f.write(';\n\n')

        f.write('// ========== 女主数据 ==========\n')
        f.write('const HEROINES = ')
        f.write(json.dumps(HEROINES, ensure_ascii=False, indent=2))
        f.write(';\n\n')

        f.write('// ========== 故事标题 ==========\n')
        f.write('const STORY_TITLES = ')
        f.write(json.dumps(STORY_TITLES, ensure_ascii=False, indent=2))
        f.write(';\n\n')

        # API 函数
        f.write('''// ========== 公开 API ==========

function _buildResponse(storyId, scene, playerName) {
  const name = playerName || '玩家';
  const heroines = JSON.parse(JSON.stringify(HEROINES[storyId] || HEROINES.school));

  return {
    session_id: 'local_' + storyId,
    story_title: STORY_TITLES[storyId] || '',
    chapter: scene.chapter || 1,
    total_chapters: 6,
    narrative: (scene.narrative || '').replace(/\\{player\\}/g, name),
    dialogue: (scene.dialogue || '').replace(/\\{player\\}/g, name),
    mood: scene.mood || '日常',
    scene_description: '',
    choices: (scene.choices || []).map(c => ({
      id: c.next || ('end_' + Math.random().toString(36).slice(2,8)),
      text: c.text.replace(/\\{player\\}/g, name),
      affection_hint: c.hint || '',
      affection_changes: {},
      _aff: c.aff || [0, 0, 0],
      _next: c.next || '',
    })),
    heroines: heroines,
    is_ended: scene.is_ending || false,
    ending_type: scene.ending_type || null,
    ending_narrative: (scene.ending_narrative || '').replace(/\\{player\\}/g, name),
  };
}

function getIntroScene(storyId, playerName) {
  const scenes = SCENES[storyId];
  if (!scenes || !scenes.intro) return null;
  return _buildResponse(storyId, scenes.intro, playerName);
}

function getScene(storyId, sceneId, playerName) {
  const scenes = SCENES[storyId];
  if (!scenes) return null;
  const scene = scenes[sceneId];
  if (!scene) return null;
  return _buildResponse(storyId, scene, playerName);
}

function getHeroines(storyId) {
  return JSON.parse(JSON.stringify(HEROINES[storyId] || HEROINES.school));
}

module.exports = { getIntroScene, getScene, getHeroines, STORY_TITLES, SCENES };
''')

    print(f'\nDone! Output: {OUTPUT}')

if __name__ == '__main__':
    main()
