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

function presentRecord(record) {
  const tone = TONE_BY_LEVEL[record.confidence_level] || 'low'
  const raw = Number(record.confidence_percent)
  const width = Number.isFinite(raw) ? Math.max(0, Math.min(100, raw)) : 0
  return Object.assign({}, record, {
    tone,
    confidenceWidth: width,
    heroEmoji: pickEmoji(record.object_type),
    confidenceLabel: record.confidence_label || '置信度未分级'
  })
}

Page({
  data: {
    id: null,
    record: null,
    feedbackSubmitting: false
  },

  onLoad(options) {
    this.setData({ id: options.id })
    this.loadRecord()
  },

  loadRecord() {
    if (!this.data.id) return
    api.request({ url: `/api/records/${this.data.id}` }).then((record) => {
      this.setData({ record: presentRecord(record) })
    }).catch((err) => {
      console.error(err)
    })
  },

  submitFeedback(feedback) {
    const record = this.data.record
    if (!record || !record.id || this.data.feedbackSubmitting) return
    this.setData({ feedbackSubmitting: true })
    api.request({
      url: `/api/records/${record.id}/feedback`,
      method: 'POST',
      data: { feedback }
    }).then((updated) => {
      const merged = Object.assign({}, record, { feedback }, updated || {})
      this.setData({ record: presentRecord(merged) })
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
