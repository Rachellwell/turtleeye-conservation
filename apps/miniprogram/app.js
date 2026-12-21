App({
  globalData: {
    appName: 'TurtleEye 玳眼智孵',
    version: 'v0.3.0'
  },

  onLaunch() {
    const token = wx.getStorageSync('token')
    if (token) {
      console.log('TurtleEye: 已登录')
    } else {
      console.log('TurtleEye: 尚未登录')
    }
  }
})
