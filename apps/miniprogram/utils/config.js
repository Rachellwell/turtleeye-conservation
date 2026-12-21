// TurtleEye 微信小程序端配置（开源占位版）
// 真实 API 域名/服务器地址不要提交到仓库。
//
// 环境切换：
//   dev    → 微信开发者工具模拟器，本机后端 http://127.0.0.1:8000
//   lan    → 手机真机预览：把 REPLACE_ME_LAN_IP 换成本机局域网 IP
//   prod   → 正式环境：把 REPLACE_ME_API_HOST 换成已备案的 HTTPS 域名
//
// 本地调试也可在微信开发者工具控制台执行：
//   wx.setStorageSync('api_base_url', 'http://127.0.0.1:8000')
// 该值只保存在当前设备缓存，不会写入仓库。

const CURRENT_ENV = 'dev'

const ENV_CONFIG = {
  dev: 'http://127.0.0.1:8000',
  lan: 'http://REPLACE_ME_LAN_IP:8000',
  prod: 'https://REPLACE_ME_API_HOST'
}

function readLocalOverride() {
  try {
    if (typeof wx !== 'undefined' && typeof wx.getStorageSync === 'function') {
      return wx.getStorageSync('api_base_url') || ''
    }
  } catch (e) {
    // 忽略缓存读取失败，回退到 ENV_CONFIG
  }
  return ''
}

const API_BASE_URL = (readLocalOverride() || ENV_CONFIG[CURRENT_ENV] || ENV_CONFIG.dev).replace(/\/+$/, '')

module.exports = {
  API_BASE_URL,
  CURRENT_ENV
}
