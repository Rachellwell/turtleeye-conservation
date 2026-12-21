Component({
  data: {
    selected: 0,
    list: [
      {
        pagePath: '/pages/index/index',
        text: '识别',
        icon: '🔍',
        selectedIcon: '🎯'
      },
      {
        pagePath: '/pages/history/history',
        text: '记录',
        icon: '📋',
        selectedIcon: '📊'
      },
      {
        pagePath: '/pages/knowledge/knowledge',
        text: '科普',
        icon: '🌿',
        selectedIcon: '🔬'
      }
    ]
  },

  methods: {
    switchTab(e) {
      const data = e.currentTarget.dataset
      const url = data.path
      wx.switchTab({ url })
    }
  }
})
