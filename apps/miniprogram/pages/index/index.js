const api = require('../../utils/api')

const TONE_BY_LEVEL = {
  high: 'high',
  medium: 'mid',
  low: 'low',
  demo: 'demo'
}

function presentResult(result) {
  if (!result) return null
  const tone = TONE_BY_LEVEL[result.confidence_level] || 'low'
  const raw = Number(result.confidence_percent)
  const width = Number.isFinite(raw) ? Math.max(0, Math.min(100, raw)) : 0
  return Object.assign({}, result, {
    confidenceTone: tone,
    confidenceWidth: width,
    confidenceLabel: result.confidence_label || '置信度未分级'
  })
}

Page({
  data: {
    loggedIn: false,
    sessionLabel: '',
    imagePath: '',
    uploading: false,
    progress: 0,
    result: null,
    feedbackSubmitting: false
  },

  onLoad() {
    const token = wx.getStorageSync('token')
    const sessionLabel = wx.getStorageSync('sessionLabel') || '微信会话'
    if (token) {
      this.setData({ loggedIn: true, sessionLabel })
    }
  },

  onShow() {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 0 })
    }
  },

  login() {
    wx.showLoading({ title: '登录中' })
    wx.login({
      success: (res) => {
        if (!res.code) {
          wx.hideLoading()
          wx.showToast({ title: '未获取到微信登录凭证', icon: 'none' })
          return
        }
        api.request({
          url: '/api/auth/login',
          method: 'POST',
          data: { code: res.code }
        }).then((data) => {
          if (!data || !data.token) {
            throw new Error('登录响应缺少 token')
          }
          const sessionLabel = data.demo_mode ? '演示模式' : '微信会话'
          wx.setStorageSync('token', data.token)
          wx.setStorageSync('sessionLabel', sessionLabel)
          wx.removeStorageSync('openid')
          this.setData({ loggedIn: true, sessionLabel, result: null })
          wx.showToast({ title: data.demo_mode ? '已进入演示模式' : '登录成功', icon: 'success' })
        }).catch((err) => {
          console.error(err)
        }).finally(() => {
          wx.hideLoading()
        })
      },
      fail: (err) => {
        console.error(err)
        wx.hideLoading()
        wx.showToast({ title: '微信登录失败', icon: 'none' })
      }
    })
  },

  ensureLogin() {
    if (this.data.loggedIn) return true
    wx.showToast({ title: '请先登录', icon: 'none' })
    return false
  },

  chooseImage() {
    if (!this.ensureLogin()) return
    wx.chooseImage({
      count: 1,
      sizeType: ['compressed'],
      sourceType: ['album', 'camera'],
      success: (res) => {
        this.setData({
          imagePath: res.tempFilePaths[0],
          result: null,
          progress: 0
        })
      }
    })
  },

  recognize() {
    if (!this.ensureLogin()) return
    if (!this.data.imagePath) {
      wx.showToast({ title: '请先选择图片', icon: 'none' })
      return
    }

    this.setData({ uploading: true, progress: 0, result: null })
    api.uploadImage(this.data.imagePath, (progress) => {
      const safeProgress = Math.max(0, Math.min(100, Number(progress) || 0))
      this.setData({ progress: safeProgress })
    }).then((data) => {
      this.setData({ result: presentResult(data), progress: 100 })
      wx.showToast({ title: '识别完成', icon: 'success' })
    }).catch((err) => {
      console.error(err)
      if (err && err.statusCode === 401) {
        this.setData({ loggedIn: false, sessionLabel: '' })
      }
    }).finally(() => {
      this.setData({ uploading: false })
    })
  },

  submitFeedback(feedback) {
    const result = this.data.result
    if (!result || !result.id || this.data.feedbackSubmitting) return
    this.setData({ feedbackSubmitting: true })
    api.request({
      url: `/api/records/${result.id}/feedback`,
      method: 'POST',
      data: { feedback }
    }).then((updated) => {
      const merged = Object.assign({}, result, { feedback }, updated || {})
      this.setData({ result: presentResult(merged) })
      wx.showToast({ title: '反馈已保存', icon: 'success' })
    }).catch((err) => {
      console.error(err)
    }).finally(() => {
      this.setData({ feedbackSubmitting: false })
    })
  },

  markCorrect() {
    this.submitFeedback('correct')
  },

  markWrong() {
    this.submitFeedback('wrong')
  },

  markUnsure() {
    this.submitFeedback('unsure')
  }
})
