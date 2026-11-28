/**
 * 好感度 / 角色情报页
 */
const app = getApp();
const images = require('../../utils/images');

Page({
  data: {
    storyTitle: '',
    chapter: 0,
    totalChapters: 6,
    heroines: [],
    sprites: [],
    colors: ['#aaccff', '#ffeebb', '#ff8899'],
  },

  onLoad() {
    // 从全局数据读取（game 页写入）
    const gd = app.globalData;
    const heroines = gd.heroines || [];

    this.setData({
      storyTitle: gd.storyTitle || '',
      chapter: gd.chapter || 0,
      totalChapters: gd.totalChapters || 6,
      heroines: heroines,
      sprites: heroines.map((_, i) => images.getHeroineImage(i, gd.storyId || '')),
    });
  },

  onBack() {
    wx.navigateBack();
  },
});
