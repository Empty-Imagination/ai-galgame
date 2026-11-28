/**
 * API 通信模块
 */
const app = getApp();

function request(path, method = 'GET', data = {}) {
  return new Promise((resolve, reject) => {
    wx.request({
      url: app.globalData.apiBase + path,
      method,
      data,
      header: { 'Content-Type': 'application/json' },
      success(res) {
        if (res.statusCode === 200) {
          resolve(res.data);
        } else {
          reject(res.data.detail || '请求失败');
        }
      },
      fail(err) {
        reject(err.errMsg || '网络错误');
      },
    });
  });
}

/**
 * 创建新游戏
 */
function newGame(playerName = '玩家') {
  return request('/api/game/new', 'POST', { player_name: playerName });
}

/**
 * 做出选择
 */
function makeChoice(sessionId, choiceId) {
  return request('/api/game/choose', 'POST', {
    session_id: sessionId,
    choice_id: choiceId,
  });
}

/**
 * 获取游戏状态（断线重连）
 */
function getGameState(sessionId) {
  return request('/api/game/state/' + sessionId);
}

module.exports = {
  newGame,
  makeChoice,
  getGameState,
};
