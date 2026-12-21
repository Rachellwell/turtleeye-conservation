const { API_BASE_URL, CURRENT_ENV } = require('./config')

function getToken() {
  return wx.getStorageSync('token') || ''
}

function clearSession() {
  wx.removeStorageSync('token')
  wx.removeStorageSync('sessionLabel')
  wx.removeStorageSync('openid')
}

function extractErrorMessage(data, fallback) {
  if (!data) return fallback
  if (typeof data === 'string') return data
  if (typeof data.detail === 'string') return data.detail
  if (data.detail && typeof data.detail.message === 'string') return data.detail.message
  if (typeof data.message === 'string') return data.message
  return fallback
}

function request(options) {
  const { url, method = 'GET', data = {}, header = {} } = options
  return new Promise((resolve, reject) => {
    wx.request({
      url: `${API_BASE_URL}${url}`,
      method,
      data,
      header: {
        'content-type': 'application/json',
        'Authorization': getToken() ? `Bearer ${getToken()}` : '',
        ...header
      },
      success(res) {
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(res.data)
        } else if (res.statusCode === 401) {
          clearSession()
          wx.showToast({ title: '登录已过期，请重新登录', icon: 'none' })
          reject({ statusCode: res.statusCode, data: res.data })
        } else {
          const msg = extractErrorMessage(res.data, '请求失败')
          wx.showToast({ title: msg, icon: 'none' })
          reject({ statusCode: res.statusCode, data: res.data })
        }
      },
      fail(err) {
        wx.showToast({ title: '网络连接失败', icon: 'none' })
        reject(err)
      }
    })
  })
}

function uploadImage(filePath, onProgress) {
  return new Promise((resolve, reject) => {
    const uploadTask = wx.uploadFile({
      url: `${API_BASE_URL}/api/inference`,
      filePath,
      name: 'file',
      header: {
        'Authorization': getToken() ? `Bearer ${getToken()}` : ''
      },
      formData: {
        source: 'wechat_miniprogram'
      },
      success(res) {
        let data = res.data
        try {
          data = JSON.parse(res.data)
        } catch (e) {
          // 后端返回非 JSON 时保留原始字符串
        }

        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(data)
        } else if (res.statusCode === 401) {
          clearSession()
          wx.showToast({ title: '登录已过期，请重新登录', icon: 'none' })
          reject({ statusCode: res.statusCode, data })
        } else {
          wx.showToast({ title: extractErrorMessage(data, '识别失败，请稍后重试'), icon: 'none' })
          reject({ statusCode: res.statusCode, data })
        }
      },
      fail(err) {
        wx.showToast({ title: '上传失败，请检查网络', icon: 'none' })
        reject(err)
      }
    })

    if (uploadTask && typeof uploadTask.onProgressUpdate === 'function') {
      uploadTask.onProgressUpdate((res) => {
        if (typeof onProgress === 'function') {
          onProgress(res.progress)
        }
      })
    }
  })
}

module.exports = {
  API_BASE_URL,
  CURRENT_ENV,
  request,
  uploadImage,
  extractErrorMessage,
  clearSession
}
