/**
 * 游戏主页面 — 视觉小说风格 v4
 *  逐句对话 + 说话人立绘切换 + 过渡动画
 */
const api = require('../../utils/api');
const images = require('../../utils/images');
const demo = require('../../utils/demo');
const app = getApp();

const SAVE_KEY = 'save_slots';

Page({
  data: {
    loading: true, error: '',
    apiBase: '',
    sessionId: '', storyId: '',
    storyTitle: '', chapter: 0, totalChapters: 6,
    playerName: '玩家',
    bgImage: images.defaultBg,
    // 立绘
    rightSprite: '',
    sprites: ['','',''],
    colors: ['#aaccff','#ffeebb','#ff8899'],
    spriteSwitching: false, // 立绘切换动画状态
    // 逐句队列
    lineQueue: [],       // [{speaker, text, sprite, color, type}]
    currentLine: null,   // 当前显示的一句
    queueIdx: 0,
    // 选择
    heroines: [],
    choices: [],
    showChoices: false,
    isEnded: false,
    endingLabel: '', endingType: '', endingNarrative: '',
    // 日志/存档
    storyLog: [],
    showBacklog: false,
    showSaveMenu: false,
  },

  onLoad(opts) {
    const storyId = opts.storyId || '';
    const playerName = decodeURIComponent(opts.playerName || '玩家');
    const sprites = [
      images.getHeroineImage(0, storyId),
      images.getHeroineImage(1, storyId),
      images.getHeroineImage(2, storyId),
    ];
    this.setData({ storyId, playerName, sprites, apiBase: app.globalData.apiBase });

    if (opts.sessionId) {
      this._restoreGame(opts.sessionId, playerName);
    } else if (storyId) {
      this._startPrebuilt(storyId, playerName);
    } else {
      this._startLive();
    }
  },

  // 重试加载
  onRetryLoad() {
    this.setData({ loading: true, error: '' });
    if (this.data.sessionId) {
      this._restoreGame(this.data.sessionId, this.data.playerName);
    } else if (this.data.storyId) {
      this._startPrebuilt(this.data.storyId, this.data.playerName);
    } else {
      this._startLive();
    }
  },

  // ========== 点击推进 ==========

  onScreenTap(e) {
    if (e.target && e.target.id === '_btn') return;
    if (this.data.showChoices || this.data.isEnded) return;
    if (this.data.showBacklog || this.data.showSaveMenu) return;

    const queue = this.data.lineQueue;
    const idx = this.data.queueIdx;

    if (idx < queue.length) {
      const line = queue[idx];
      const prevSprite = this.data.rightSprite;
      const newSprite = line.sprite;

      // 立绘变化时触发切换动画
      if (newSprite && newSprite !== prevSprite) {
        this.setData({ spriteSwitching: true });
        setTimeout(() => {
          this.setData({
            currentLine: line,
            rightSprite: newSprite,
            queueIdx: idx + 1,
            spriteSwitching: false,
          });
        }, 180);
      } else {
        this.setData({
          currentLine: line,
          rightSprite: newSprite || prevSprite,
          queueIdx: idx + 1,
        });
      }
      this._pushLog(line.speaker || '旁白', line.text);
    } else if (this.data.choices.length > 0) {
      // 队列播完，显示选项
      this.setData({ showChoices: true });
    }
  },

  // ========== 好感度/日志/存档 ==========

  onOpenStatus() {
    app.globalData.heroines = this.data.heroines;
    app.globalData.storyTitle = this.data.storyTitle;
    app.globalData.storyId = this.data.storyId;
    app.globalData.chapter = this.data.chapter;
    app.globalData.totalChapters = this.data.totalChapters;
    wx.navigateTo({ url: '/pages/status/status' });
  },

  onOpenBacklog() { this.setData({ showBacklog: true }); },
  onCloseBacklog() { this.setData({ showBacklog: false }); },

  _pushLog(speaker, text) {
    if (!text) return;
    this.setData({ storyLog: this.data.storyLog.concat([{speaker: speaker || '', text, type: speaker ? 'dialogue' : 'narrative'}]) });
  },

  onOpenSaveMenu() { this.setData({ showSaveMenu: true }); },
  onCloseSaveMenu() { this.setData({ showSaveMenu: false }); },

  onSaveGame(e) {
    const slot = e.currentTarget.dataset.slot || 0;
    const saves = wx.getStorageSync(SAVE_KEY) || [];
    const record = {
      slot, sessionId: this.data.sessionId,
      storyTitle: this.data.storyTitle, chapter: this.data.chapter,
      totalChapters: this.data.totalChapters, playerName: this.data.playerName,
      heroines: this.data.heroines,
      timestamp: new Date().toISOString(),
      summary: (this.data.currentLine && this.data.currentLine.text || '').slice(0, 30) + '...',
    };
    const idx = saves.findIndex(s => s.slot === slot);
    if (idx >= 0) saves[idx] = record; else saves.push(record);
    wx.setStorageSync(SAVE_KEY, saves);
    wx.showToast({ title: '存档 ' + (slot+1) + ' 已保存', icon: 'success' });
    this.setData({ showSaveMenu: false });
  },

  // ========== 启动 ==========

  async _startPrebuilt(storyId, playerName) {
    this.setData({ loading: true });

    // 优先使用本地完整故事数据
    const localGame = demo.getIntroScene(storyId, playerName);
    if (localGame) {
      console.log('[Local] 使用本地故事数据:', storyId);
      this._initGame(localGame);
      return;
    }

    // 本地无数据则尝试后端
    try {
      const game = await this._req('/api/game/new-from-story', 'POST', { story_id: storyId, player_name: playerName });
      this._initGame(game);
    } catch (e) {
      this.setData({ loading: false, error: '连接服务器失败' });
    }
  },

  async _startLive() {
    this.setData({ loading: true });
    // 无故事ID时默认使用校园故事
    const localGame = demo.getIntroScene('school', this.data.playerName);
    if (localGame) {
      this._initGame(localGame);
      return;
    }
    try {
      const game = await api.newGame(this.data.playerName);
      this._initGame(game);
    } catch (e) { this.setData({ loading: false, error: '连接服务器失败' }); }
  },

  async _restoreGame(sessionId, playerName) {
    try {
const game = await api.getGameState(sessionId);
      this.setData({ playerName });
      this._initGame(game);
    } catch (e) {
      wx.removeStorageSync('gameSession');
      this.setData({ loading: false, error: '存档已失效，请开始新游戏' });
    }
  },

  // ========== 初始化 ==========

  _initGame(game) {
    app.globalData.heroines = game.heroines;
    app.globalData.storyTitle = game.story_title;
    app.globalData.storyId = this.data.storyId;
    app.globalData.chapter = game.chapter;
    app.globalData.totalChapters = game.total_chapters;

    wx.setStorageSync('gameSession', { sessionId: game.session_id, playerName: this.data.playerName, storyTitle: game.story_title });

    // 先设 heroines，再构建队列（需要匹配角色）
    this.setData({ heroines: game.heroines });
    const queue = this._buildQueue(game.narrative || '', game.dialogue || '', game.heroines);

    // 自动显示第一句
    const firstLine = queue.length > 0 ? queue[0] : null;
    const defaultSprite = this.data.sprites[0] || '';
    const firstSprite = (firstLine && firstLine.sprite) ? firstLine.sprite : defaultSprite;

    this.setData({
      bgImage: images.getBackground(game.mood),
      loading: false,
      sessionId: game.session_id,
      storyTitle: game.story_title,
      chapter: game.chapter,
      totalChapters: game.total_chapters,
      heroines: game.heroines,
      choices: game.choices || [],
      storyLog: firstLine ? [{speaker: firstLine.speaker || '旁白', text: firstLine.text, type: firstLine.speaker ? 'dialogue' : 'narrative'}] : [],
      lineQueue: queue,
      queueIdx: 1,
      currentLine: firstLine,
      rightSprite: firstSprite,
      showChoices: false,
      isEnded: false,
      spriteSwitching: false,
    });
  },

  // ========== 选择 ==========

  async onChoice(e) {
    const { id, text } = e.currentTarget.dataset;
    if (this.data.isEnded || this._choosing) return;
    this._choosing = true;

    this._pushLog('🎮 ' + this.data.playerName, text);

    // 显示玩家选择：短暂显示主角立绘
    this.setData({
      currentLine: { speaker: this.data.playerName, text, sprite: images.getProtagonistSprite(), color: '#8899aa', type: 'player' },
      rightSprite: images.getProtagonistSprite(),
      showChoices: false,
    });

    await new Promise(r => setTimeout(r, 600));

    // ── 本地场景图引擎（优先）──
    // choice.id 即下一个场景的 scene_id
    const nextScene = demo.getScene(this.data.storyId, id, this.data.playerName);
    if (nextScene) {
      this._applyAffection(nextScene, id);
      if (nextScene.is_ended) {
        this._showEnding(nextScene);
      } else {
        this._advanceScene(nextScene);
      }
      this._choosing = false;
      return;
    }

    // ── 后端 API（可选增强）──
    try {
      const result = await api.makeChoice(this.data.sessionId, id);

      app.globalData.heroines = result.heroines;
      app.globalData.chapter = result.chapter;

      if (result.is_ended) {
        this._showEnding(result);
      } else {
        this._advanceScene(result);
      }
    } catch (e) {
      wx.showToast({ title: '出错了', icon: 'none' });
      this.setData({ showChoices: false });
    } finally { this._choosing = false; }
  },

  // ========== 本地场景辅助 ==========

  /** 应用选择带来的好感度变化 */
  _applyAffection(sceneData, choiceId) {
    const heroines = sceneData.heroines || this.data.heroines;
    // 从当前选项中找到对应的好感度变化
    const currentChoices = this.data.choices;
    const chosen = currentChoices.find(c => c.id === choiceId);
    if (chosen && chosen._aff) {
      for (let i = 0; i < heroines.length && i < chosen._aff.length; i++) {
        heroines[i].affection = Math.min(100, Math.max(0, (heroines[i].affection || 30) + (chosen._aff[i] || 0)));
        // 更新里程碑
        const a = heroines[i].affection;
        if (a >= 80) heroines[i].milestone = '灵魂伴侣';
        else if (a >= 60) heroines[i].milestone = '亲密好友';
        else if (a >= 40) heroines[i].milestone = '熟悉的友人';
        if (a >= 70) heroines[i].secret_revealed = true;
      }
    }
    this.setData({ heroines });
    app.globalData.heroines = heroines;
  },

  /** 显示结局 */
  _showEnding(sceneData) {
    const labels = { true_ending: '🌟 真结局', normal_ending: '✨ 结局', bad_ending: '💔 遗憾结局' };
    this.setData({
      bgImage: images.getBackground(sceneData.mood),
      heroines: sceneData.heroines || this.data.heroines,
      isEnded: true,
      endingType: sceneData.ending_type,
      endingLabel: labels[sceneData.ending_type] || '✨ 结局',
      endingNarrative: sceneData.ending_narrative || '',
      rightSprite: '',
      showChoices: false,
    });
    wx.removeStorageSync('gameSession');
  },

  /** 推进到下一个场景 */
  _advanceScene(sceneData) {
    const queue = this._buildQueue(sceneData.narrative || '', sceneData.dialogue || '', sceneData.heroines || this.data.heroines);
    const firstLine = queue.length > 0 ? queue[0] : null;
    this.setData({
      bgImage: images.getBackground(sceneData.mood),
      heroines: sceneData.heroines || this.data.heroines,
      chapter: sceneData.chapter,
      choices: sceneData.choices || [],
      lineQueue: queue, queueIdx: 1,
      currentLine: firstLine,
      rightSprite: firstLine ? firstLine.sprite : '',
      showChoices: false,
      spriteSwitching: false,
    });
    app.globalData.heroines = sceneData.heroines || this.data.heroines;
    app.globalData.chapter = sceneData.chapter;
  },

  // ========== 构建逐句队列 ==========

  _buildQueue(narrative, dialogue, heroines) {
    const queue = [];

    // 1. 叙述文作为一个"旁白"行
    if (narrative && narrative.trim()) {
      queue.push({ speaker: '', text: narrative.trim(), sprite: '', color: '', type: 'narrative' });
    }

    // 2. 拆分多角色对话
    if (dialogue && dialogue.trim()) {
      const lines = this._splitMultiSpeaker(dialogue.trim(), heroines);
      for (const line of lines) {
        queue.push(line);
      }
    }

    return queue;
  },

  /**
   * 拆分 "角色A：xxx\n角色B：yyy" 为逐句
   */
  _splitMultiSpeaker(text, heroines) {
    const lines = [];
    // 按换行 + "角色名：" 模式拆分
    const parts = text.split(/\n+/);
    let currentSpeaker = null;
    let currentText = '';

    for (const part of parts) {
      const match = part.match(/^(.+?)[：:]([\s\S]*)/);
      if (match) {
        // 新说话人开始，先保存上一句
        if (currentSpeaker && currentText) {
          const parsed = this._resolveSpeaker(currentSpeaker, currentText.trim(), heroines);
          lines.push(parsed);
        }
        currentSpeaker = match[1].trim();
        currentText = match[2].trim();
      } else if (currentSpeaker) {
        // 同一说话人的续行
        currentText += '\n' + part;
      } else {
        // 没有明确说话人的独白
        lines.push({ speaker: '', text: part.trim(), sprite: '', color: '', type: 'narrative' });
      }
    }

    // 保存最后一句
    if (currentSpeaker && currentText) {
      const parsed = this._resolveSpeaker(currentSpeaker, currentText.trim(), heroines);
      lines.push(parsed);
    }

    return lines;
  },

  /**
   * 根据角色名匹配 heroines 列表，返回带立绘的行数据
   */
  _resolveSpeaker(name, text, heroines) {
    // 玩家自己说的话 → 男主立绘
    if (name === this.data.playerName) {
      return { speaker: name, text, sprite: images.getProtagonistSprite(), color: '#8899aa', type: 'player' };
    }
    for (let i = 0; i < heroines.length; i++) {
      if (heroines[i].name === name) {
        return {
          speaker: name, text,
          sprite: images.getHeroineImage(i, this.data.storyId),
          color: this.data.colors[i] || '#aaccff',
          type: 'dialogue',
        };
      }
    }
    // 未匹配到女主（可能是配角）
    return {
      speaker: name, text,
      sprite: '',
      color: '#aaccff',
      type: 'dialogue',
    };
  },

  // ========== 工具 ==========

  _req(path, method, data) {
    return new Promise((resolve, reject) => {
      wx.request({
        url: app.globalData.apiBase + path, method, data,
        header: { 'Content-Type': 'application/json' },
        success(r) { r.statusCode === 200 ? resolve(r.data) : reject(r.data); },
        fail: reject,
      });
    });
  },

  onNewGame() { wx.navigateBack(); },

  onShareAppMessage() {
    let best = { name: '???' };
    const list = this.data.heroines;
    if (list.length) best = list.reduce((a, b) => (a.affection > b.affection ? a : b));
    return { title: '《' + this.data.storyTitle + '》我与' + best.name + '的故事...', path: '/pages/index/index' };
  },
});
