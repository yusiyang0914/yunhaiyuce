// app.js
App({
  globalData: {
    apiBase: 'https://cloud.huahua.cyou',
    location: {
      name: '太子尖',
      altitude: 1557,
      peakHeight: 1489,
      lat: 30.36,
      lon: 119.28
    }
  },

  onLaunch() {
    // 检查更新
    const updateManager = wx.getUpdateManager()
    updateManager.onUpdateReady(() => {
      wx.showModal({
        title: '更新提示',
        content: '新版本已准备好，是否重启应用？',
        success(res) {
          if (res.confirm) updateManager.applyUpdate()
        }
      })
    })
  }
})
