/**
 * 图片资源映射 — 按性格匹配立绘
 *
 * 立绘素材:
 *   heroine_0.png — 高冷/神秘型（银发/黑发，冷艳风格）
 *   heroine_1.png — 妖艳/温柔型（红发/金发，成熟风格）
 *   heroine_2.png — 优雅/知性型（栗发/黑长直，文艺风格）
 *   heroine_3.png — 可爱/活泼型（粉发/双马尾，元气风格）
 *   protagonist.png — 男主（默认）
 *
 * 每个故事的女主按性格分配对应立绘编号
 */
const STORY_HEROINE_MAP = {
  school:  [2, 0, 3],   // 林初夏→优雅(2) 苏雨晴→高冷(0) 叶小晚→可爱(3)
  scifi:   [0, 1, 3],   // 陆星辰→高冷(0) 安琪儿→妖艳(1) 白晓晓→可爱(3)
  fantasy: [2, 1, 3],   // 沈清雪→优雅(2) 柳若烟→妖艳(1) 云小瑶→可爱(3)
  urban:   [0, 2, 3],   // 顾安然→高冷(0) 苏夜→知性(2) 周小满→可爱(3)
};

// 女主标签颜色
const heroineColors = ['#aaccff', '#ffeebb', '#ff8899'];

// ── 背景 ──
const moodBackgrounds = {
  '日常': 'school_path', '温馨': 'cherry_blossom', '浪漫': 'sunset',
  '神秘': 'night_sky', '紧张': 'city_night', '伤感': 'snow',
  '欢乐': 'lake', '感动': 'sunset', '告白': 'cherry_blossom',
  '离别': 'ocean', '约会': 'cafe', '冒险': 'mountain',
  '校园': 'school_path', '日常/温馨': 'cherry_blossom',
  '科幻': 'city_night', '古风': 'forest', '都市': 'city_night',
  '奇幻': 'night_sky', '末日': 'snow', '春日和煦': 'cherry_blossom',
};
const defaultBg = 'cherry_blossom';

// ── 公开 API ──

/**
 * 根据故事ID和女主索引获取 PNG 立绘
 * @param {number} heroineIndex - 0/1/2 对应第 1/2/3 位女主
 * @param {string} storyId - 故事类型 id
 */
function getHeroineImage(heroineIndex, storyId) {
  const map = STORY_HEROINE_MAP[storyId] || [0, 1, 2];
  const spriteNum = map[heroineIndex] || heroineIndex;
  return `/images/heroines/heroine_${spriteNum}.png`;
}

function getProtagonistSprite() {
  return '/images/heroines/protagonist.png';
}

function getBackground(mood) {
  const bgName = moodBackgrounds[mood] || defaultBg;
  return `/images/backgrounds/${bgName}.jpg`;
}

function getHeroineColor(index) {
  return heroineColors[index] || '#ccddee';
}

module.exports = {
  getBackground,
  getHeroineImage,
  getProtagonistSprite,
  getHeroineColor,
  defaultBg: `/images/backgrounds/${defaultBg}.jpg`,
};
