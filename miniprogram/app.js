App({
  globalData: {
    // 优先使用已保存的服务器地址，否则用 localhost（模拟器）
    apiBase: '',
  },
  onLaunch() {
    const saved = wx.getStorageSync('apiBase');
    this.globalData.apiBase = saved || 'http://localhost:8000';
    console.log('[星海恋曲] 启动, API:', this.globalData.apiBase);
  },
  // 切换 API 地址
  setApiBase(url) {
    this.globalData.apiBase = url;
    wx.setStorageSync('apiBase', url);
  },
});
