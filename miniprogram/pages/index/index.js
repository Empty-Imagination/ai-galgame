/**
 * 首页 — 主菜单 / 故事选择 / 名字输入 / 存档列表
 */
const app = getApp();

const FALLBACK_STORIES = [
  {
    id: 'school', label: '🏫 校园青春', title: '樱色协奏曲',
    theme: '青春、成长、约定、自我接纳',
    setting: '现代日本地方都市的私立樱丘学园，以樱花名胜和自由社团活动闻名。',
    heroine_count: 3,
  },
  {
    id: 'scifi', label: '🤖 科幻未来', title: '心之仿像',
    theme: '科幻恋爱',
    setting: '公元2245年，人类建立虚拟宇宙"伊甸"，仿生人作为现实与虚拟的桥梁。',
    heroine_count: 3,
  },
  {
    id: 'fantasy', label: '⚔️ 古风仙侠', title: '剑影红尘劫',
    theme: '宿命轮回、仙魔纠葛、至情抉择',
    setting: '千年前仙魔大战落幕，六界残损。一块寄宿宿命之力的「轮回玉」重现。',
    heroine_count: 3,
  },
  {
    id: 'urban', label: '🌃 都市悬疑', title: '雾都迷踪',
    theme: '职场、悬疑、秘密组织、都市传说',
    setting: '烟城，一座被"午夜幽灵"传说笼罩的现代都市，秘密组织"夜莺"暗中操控着情报网络。',
    heroine_count: 3,
  },
];

Page({
  data: {
    stars: [],
    screen: 'menu',
    stories: [],
    playerName: '',
    selectedStoryId: '',
    nameFocus: false,
    autoSave: null,
    saveSlots: [],
    showSettings: false,
    apiHost: '',
    currentApi: '',
  },

  onLoad() {
    this.setData({ currentApi: app.globalData.apiBase });
    const stars = [];
    for (let i = 0; i < 50; i++) {
      stars.push({
        x: Math.random() * 100,
        y: Math.random() * 100,
        delay: Math.random() * 5,
        opacity: Math.random() * 0.6 + 0.2,
      });
    }
    this.setData({ stars });
  },

  // ── 主菜单 ──

  onChooseStory() {
    this.setData({ screen: 'story' });
    this._loadStories();
  },

  onContinue() {
    const autoSave = wx.getStorageSync('gameSession');
    const saveSlots = wx.getStorageSync('save_slots') || [];

    if (autoSave || saveSlots.length > 0) {
      this.setData({
        screen: 'saves',
        autoSave: autoSave || null,
        saveSlots: saveSlots,
      });
    } else {
      wx.showToast({ title: '没有进行中的游戏', icon: 'none' });
    }
  },

  onArchive() {
    this.onContinue();
  },

  onLoadAutoSave() {
    const saved = this.data.autoSave;
    if (saved && saved.sessionId) {
      wx.navigateTo({
        url: `/pages/game/game?sessionId=${saved.sessionId}&playerName=${saved.playerName || '玩家'}`,
      });
    }
  },

  onLoadSave(e) {
    const { sessionId, playerName } = e.currentTarget.dataset;
    if (sessionId) {
      wx.navigateTo({
        url: `/pages/game/game?sessionId=${sessionId}&playerName=${playerName || '玩家'}`,
      });
    } else {
      wx.showToast({ title: '存档已失效', icon: 'none' });
    }
  },

  // ── 故事选择 ──

  async _loadStories() {
    this.setData({ stories: FALLBACK_STORIES });
    try {
      const res = await wx.request({
        url: app.globalData.apiBase + '/api/game/stories',
        method: 'GET',
      });
      if (res.statusCode === 200 && res.data.stories && res.data.stories.length) {
        this.setData({ stories: res.data.stories });
      }
    } catch (e) {
      console.error('后端不可用，使用本地故事列表:', e);
    }
  },

  onSelectStory(e) {
    const { id } = e.currentTarget.dataset;
    this.setData({
      selectedStoryId: id,
      playerName: '',
      screen: 'name',
      nameFocus: true,
    });
  },

  // ── 名字输入 ──

  onNameInput(e) {
    this.setData({ playerName: e.detail.value });
  },

  onSetName(e) {
    this.setData({ playerName: e.currentTarget.dataset.name });
  },

  // ── 开始游戏 ──

  onStartGame() {
    const name = this.data.playerName.trim() || '玩家';
    const storyId = this.data.selectedStoryId;
    if (!storyId) {
      wx.showToast({ title: '请先选择故事', icon: 'none' });
      return;
    }
    wx.navigateTo({
      url: `/pages/game/game?storyId=${storyId}&playerName=${encodeURIComponent(name)}`,
    });
  },

  // ── 返回 ──

  onBackToMenu() {
    this.setData({ screen: 'menu' });
  },

  onBackToStory() {
    this.setData({ screen: 'story' });
  },

  onShareAppMessage() {
    return {
      title: '星海恋曲 - AI 驱动的恋爱模拟游戏',
      path: '/pages/index/index',
    };
  },

  // ── API 设置 ──
  onOpenSettings() {
    const host = app.globalData.apiBase.replace(/^https?:\/\//, '');
    this.setData({ showSettings: true, apiHost: host, currentApi: app.globalData.apiBase });
  },
  onCloseSettings() {
    this.setData({ showSettings: false });
  },
  onApiHostInput(e) {
    this.setData({ apiHost: e.detail.value });
  },
  onPresetApi(e) {
    this.setData({ apiHost: e.currentTarget.dataset.host });
  },
  onSaveSettings() {
    const host = this.data.apiHost.trim();
    if (!host) return wx.showToast({ title: '请输入地址', icon: 'none' });
    const url = 'http://' + host.replace(/^https?:\/\//, '');
    app.setApiBase(url);
    this.setData({ currentApi: url, showSettings: false });
    wx.showToast({ title: '已保存: ' + url, icon: 'success', duration: 2000 });
  },
});
