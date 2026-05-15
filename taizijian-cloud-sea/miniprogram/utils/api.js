// utils/api.js - API 请求封装
const app = getApp()

const API_BASE = app.globalData.apiBase

/**
 * 请求封装
 */
function request(url, data = {}, method = 'GET') {
  return new Promise((resolve, reject) => {
    wx.request({
      url: `${API_BASE}${url}`,
      method,
      data,
      header: {
        'Content-Type': 'application/json',
        'User-Agent': 'TaizijianCloudSea-MiniProgram/1.0'
      },
      success: (res) => {
        if (res.statusCode === 200) {
          resolve(res.data)
        } else if (res.statusCode === 429) {
          wx.showToast({ title: '请求太频繁，请稍后', icon: 'none' })
          reject(res.data)
        } else {
          reject(res.data)
        }
      },
      fail: (err) => {
        wx.showToast({ title: '网络异常，请稍后重试', icon: 'none' })
        reject(err)
      }
    })
  })
}

/**
 * 获取7天云海预报
 */
function get7DaysForecast() {
  return request('/api/forecast/7days')
}

/**
 * 获取指定日期详细预报（含云层高度）
 */
function getForecastDetail(date) {
  return request(`/api/forecast/${date}`)
}

/**
 * 获取小时级数据
 */
function getHourlyData(date) {
  return request(`/api/forecast/hourly/${date}`)
}

/**
 * 获取小红书文案
 */
function getXiaohongshuContent() {
  return request('/api/xiaohongshu')
}

/**
 * 获取系统状态
 */
function getStatus() {
  return request('/api/status')
}

module.exports = {
  get7DaysForecast,
  getForecastDetail,
  getHourlyData,
  getXiaohongshuContent,
  getStatus
}
