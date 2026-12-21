const api = require('../../utils/api')

const ICON_KEY_BY_EMOJI = {
  '🥚': 'egg',
  '🪺': 'nest',
  '🐢': 'turtle',
  '🌿': 'nest',
  '🌱': 'nest',
  '🩺': 'turtle',
  '📸': 'camera',
  '💬': 'feedback',
  '📘': 'feedback',
  '🔍': 'info',
  '🔒': 'info'
}

// 本地兜底内容（后端不可用时使用）。仅保留通用保护提示，不含具体物种、温度阈值或精确位置建议。
const LOCAL_ARTICLES = [
  {
    id: 'local-egg',
    title: '发现疑似龟蛋或龟巢怎么办？',
    category: '产卵场保护',
    iconEmoji: '🥚',
    summary: '保持原状、安静离开，只向保护机构报告大致区域。',
    body: '龟蛋对温度、湿度和朝向敏感。不要挖掘、翻转、移动或踩踏巢址周边，也不要围观。如需报告，只提供行政区或管理网格级的大致位置，不要公开发布精确坐标、巢址照片或可识别地形。',
    expanded: false
  },
  {
    id: 'local-rescue',
    title: '遇到受伤或搁浅个体',
    category: '个体救助',
    iconEmoji: '🩺',
    summary: '避免徒手抓取和自行用药，尽快联系专业机构。',
    body: '不要徒手抓取受惊或体型较大的个体，也不要自行喂食、喂药或涂抹消毒剂。请记录发现时间、大致区域和个体状态，联系当地野生动物保护或救助机构，按其指引处理。',
    expanded: false
  },
  {
    id: 'local-result',
    title: '如何理解识别结果与置信度',
    category: '结果解读',
    iconEmoji: '🔍',
    summary: '置信度不等于物种鉴定结论，重要判断需要人工复核。',
    body: '识别结果受拍摄角度、光线、遮挡和训练数据范围影响。高置信度也可能出错，低置信度也不代表一定不是该物种。如涉及保护物种或保护决策，请以专业人员的现场鉴定为准。',
    expanded: false
  },
  {
    id: 'local-privacy',
    title: '分享观察记录时如何保护位置隐私',
    category: '隐私保护',
    iconEmoji: '🔒',
    summary: '不公开精确点位、地标、巢址和巡护路线。',
    body: '在社交平台分享时，去掉精确位置、地标和巢址细节。保护物种的栖息地、产卵场和越冬地信息应只向保护管理部门报告。本应用只保存识别结论与反馈，不保存原图，也不采集精确位置。',
    expanded: false
  }
]

function iconKeyFor(emoji) {
  return ICON_KEY_BY_EMOJI[emoji] || 'info'
}

function bodyFromSections(sections) {
  if (!Array.isArray(sections)) return ''
  return sections
    .map((section) => {
      if (!section) return ''
      if (section.heading && section.body) return `${section.heading}：${section.body}`
      return section.body || ''
    })
    .filter(Boolean)
    .join('\n\n')
}

function presentArticle(item) {
  const emoji = item.emoji || item.iconEmoji || '📖'
  const body = Array.isArray(item.sections) ? bodyFromSections(item.sections) : (item.body || '')
  return {
    id: item.id,
    title: item.title || '',
    category: item.category || '其他',
    icon: iconKeyFor(emoji),
    iconEmoji: emoji,
    summary: item.summary || '',
    body,
    quote: item.quote || '',
    expanded: false
  }
}

function buildFilters(articles) {
  const seen = []
  articles.forEach((article) => {
    if (article.category && seen.indexOf(article.category) === -1) {
      seen.push(article.category)
    }
  })
  return [{ key: 'all', label: '全部' }].concat(
    seen.map((category) => ({ key: category, label: category }))
  )
}

Page({
  data: {
    articles: [],
    filteredArticles: [],
    filters: [{ key: 'all', label: '全部' }],
    loading: false,
    activeFilter: 'all'
  },

  onLoad() {
    this.loadKnowledge()
  },

  onShow() {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 2 })
    }
  },

  loadKnowledge() {
    this.setData({ loading: true })
    api.request({ url: '/api/knowledge' }).then((data) => {
      const items = (data && data.items) || []
      const articles = items.map(presentArticle).filter((article) => article.title)
      if (!articles.length) {
        throw new Error('科普内容为空')
      }
      this.applyArticles(articles)
    }).catch((err) => {
      console.error('加载科普内容失败，使用本地兜底内容', err)
      this.applyArticles(LOCAL_ARTICLES.map(presentArticle))
    }).finally(() => {
      this.setData({ loading: false })
    })
  },

  applyArticles(articles) {
    const filters = buildFilters(articles)
    const activeFilter = filters.some((item) => item.key === this.data.activeFilter)
      ? this.data.activeFilter
      : 'all'
    this.setData({ articles, filters, activeFilter })
    this.filterArticles()
  },

  setFilter(e) {
    const filter = e.currentTarget.dataset.filter
    this.setData({ activeFilter: filter })
    this.filterArticles()
  },

  filterArticles() {
    const { articles, activeFilter } = this.data
    if (activeFilter === 'all') {
      this.setData({ filteredArticles: articles })
    } else {
      const filtered = articles.filter((item) => item.category === activeFilter)
      this.setData({ filteredArticles: filtered })
    }
  },

  toggleArticle(e) {
    const index = e.currentTarget.dataset.index
    const filteredArticles = this.data.filteredArticles
    const article = filteredArticles[index]
    if (!article) return
    const mainIndex = this.data.articles.findIndex((a) => a.id === article.id)
    if (mainIndex >= 0) {
      const key = `articles[${mainIndex}].expanded`
      this.setData({
        [key]: !this.data.articles[mainIndex].expanded
      })
      this.filterArticles()
    }
  }
})
