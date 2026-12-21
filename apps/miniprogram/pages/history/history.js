const api = require('../../utils/api')

const TONE_BY_LEVEL = {
  high: 'high',
  medium: 'mid',
  low: 'low',
  demo: 'demo'
}

function pickEmoji(objectType) {
  const text = objectType || ''
  if (text.indexOf('蛋') !== -1) return '🥚'
  if (text.indexOf('龟') !== -1) return '🐢'
  return '🔎'
}

function presentRecord(item) {
  const tone = TONE_BY_LEVEL[item.confidence_level] || 'low'
  const raw = Number(item.confidence_percent)
  const percent = Number.isFinite(raw) ? Math.max(0, Math.min(100, raw)) : 0
  return Object.assign({}, item, {
    tone,
    toneClass: `accent-${tone}`,
    thumbClass: `record-thumb-${tone}`,
    thumbEmoji: pickEmoji(item.object_type),
    confidenceLabel: item.confidence_label || '置信度未分级',
    thumbBadge: item.is_mock ? '演示' : `${percent}%`
  })
}

Page({
  data: {
    records: [],
    loading: false
  },

  onShow() {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 1 })
    }
    this.loadRecords()
  },

  onPullDownRefresh() {
    this.loadRecords().finally(() => {
      wx.stopPullDownRefresh()
    })
  },

  loadRecords() {
    const token = wx.getStorageSync('token')
    if (!token) {
      this.setData({ records: [] })
      return Promise.resolve()
    }

    this.setData({ loading: true })
    return api.request({ url: '/api/records' }).then((data) => {
      const records = ((data && data.items) || []).map(presentRecord)
      this.setData({ records })
    }).catch((err) => {
      console.error(err)
    }).finally(() => {
      this.setData({ loading: false })
    })
  },

  goDetail(e) {
    const id = e.currentTarget.dataset.id
    wx.navigateTo({ url: `/pages/detail/detail?id=${id}` })
  }
})
