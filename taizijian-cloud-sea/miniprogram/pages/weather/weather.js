// pages/weather/weather.js
const app = getApp()
const api = require('../../utils/api.js')

// 获取今天日期字符串
function getToday() {
  const now = new Date()
  return `${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,'0')}-${String(now.getDate()).padStart(2,'0')}`
}

// 获取指定日期的weekday
function getWeekday(dateStr) {
  const days = ['周日','周一','周二','周三','周四','周五','周六']
  return days[new Date(dateStr).getDay()]
}

// 天气代码转图标文字
function weatherCodeToEmoji(code) {
  const map = {
    '晴': '☀️', '多云': '⛅', '阴': '☁️',
    '小雨': '🌧️', '中雨': '🌧️', '大雨': '⛈️',
    '雷阵雨': '⛈️', '小雪': '🌨️', '中雪': '❄️', '大雪': '❄️',
    '雾': '🌫️', '霾': '😷', 'default': '🌤️'
  }
  return map[code] || map['default']
}

// 风向度数转文字
function windDegToText(deg) {
  if (!deg) return '--'
  const dirs = ['北','东北','东','东南','南','西南','西','西北']
  const idx = Math.round(deg / 45) % 8
  return dirs[idx]
}

Page({
  data: {
    loading: true,
    today: getToday(),
    weekday: getWeekday(getToday()),

    // 云海概率 & 可观测性
    probValue: '--',
    probStars: '☆☆☆☆☆',
    observLevel: '--',

    // 降雨提示
    rainAlert: null,

    // 因子评分
    windScore: 0, windScoreVal: '--',
    humidityScore: 0, humidityScoreVal: '--',
    tempScore: 0, tempScoreVal: '--',
    cloudScore: 0, cloudScoreVal: '--',
    windDesc: '数据加载中...',
    humidityDesc: '数据加载中...',
    tempDesc: '数据加载中...',
    cloudDesc: '数据加载中...',

    // 近24小时数据
    hourlyList: [],

    // 云层高度
    cloudBottom: '--',
    cloudTop: '--',
    cloudCondition: '--',
    cloudConditionDesc: '--',
    cloudConditionTip: '--',
    cloudLayers: [],
    selectedHour: 0,

    // 更新时间
    updateTime: '加载中...',
  },

  onLoad() {
    this.loadData()
  },

  onPullDownRefresh() {
    this.loadData().finally(() => wx.stopPullDownRefresh())
  },

  async loadData() {
    this.setData({ loading: true })
    try {
      const today = getToday()
      const detail = await api.getForecastDetail(today)
      this.renderWeather(detail)
    } catch (e) {
      console.error('加载失败', e)
      wx.showToast({ title: '数据加载失败', icon: 'none' })
    } finally {
      this.setData({ loading: false })
    }
  },

  renderWeather(detail) {
    if (!detail) return

    // 云海概率
    const probMap = { '极高': 5, '高': 4, '中等': 3, '低': 2, '极低': 1 }
    const prob = probMap[detail.cloud_probability] || 0
    const stars = '★'.repeat(prob) + '☆'.repeat(5 - prob)

    // 观测等级（简单根据云层分数和能见度算）
    const visibilityScore = detail.visibility_score || 5
    const obsLevel = Math.round((detail.humidity_score / 45 * 5 + visibilityScore / 8 * 5) / 2)

    // 降雨提示
    let rainAlert = null
    if (detail.total_precip > 0 && detail.total_precip < 5) {
      rainAlert = { icon: '🌧️', title: '小雨提示', desc: '今日有少量降雨，不影响云海形成' }
    } else if (detail.total_precip >= 5) {
      rainAlert = { icon: '⛈️', title: '降雨警告', desc: '今日降雨量较大，云海概率降低' }
    }

    // 因子评分（归一化到百分制）
    const windScore = Math.round((detail.wind_score / 12) * 100)
    const humidityScore = Math.round((detail.humidity_score / 45) * 100)
    const tempScore = Math.round((detail.temp_range_score / 10) * 100)
    const cloudScore = Math.round((detail.cloud_score / 25) * 100)

    // 因子描述
    const windDesc = detail.wind_score >= 10 ? '风力条件极佳，适合观测' :
                     detail.wind_score >= 6 ? '风力条件一般' :
                     '风力偏大，可能影响云海稳定性'
    const humidityDesc = detail.humidity_score >= 35 ? '空气湿度高，有利于云海形成' :
                         detail.humidity_score >= 20 ? '湿度条件中等' : '湿度偏低'
    const tempDesc = detail.temp_range_score >= 8 ? '昼夜温差大，逆温层强' :
                     detail.temp_range_score >= 5 ? '温差条件中等' : '温差较小'

    // 当前云层状态
    let cloudCondition = '未知', cloudConditionDesc = '分析中', cloudConditionTip = '正在分析...'
    if (detail.cloud_layers && detail.cloud_layers.length > 0) {
      const current = detail.cloud_layers[0]
      if (current.cloud_bottom_m !== null && current.cloud_top_m !== null) {
        if (current.cloud_top_m < 1489) {
          cloudCondition = '✅'
          cloudConditionDesc = '完美'
          cloudConditionTip = '云顶低于山顶，可观云海'
        } else if (current.cloud_bottom_m < 1489) {
          cloudCondition = '⚠️'
          cloudConditionDesc = '有概率'
          cloudConditionTip = '云层部分低于山顶，有时能看到'
        } else {
          cloudCondition = '❌'
          cloudConditionDesc = '无云海'
          cloudConditionTip = '云底高于山顶，全在云中'
        }
      }
    }

    // 近24小时数据
    const hourlyList = (detail.hourly_data || []).slice(0, 24).map(h => ({
      time: h.time ? h.time.substring(11, 16) : '--:--',
      weather: weatherCodeToEmoji(h.weather),
      temp: h.temperature != null ? `${Math.round(h.temperature)}°` : '--',
      humidity: h.humidity != null ? `${Math.round(h.humidity)}%` : '--',
      wind: h.wind_speed != null ? `${h.wind_speed.toFixed(1)}m/s` : '--',
      windDir: windDegToText(h.wind_direction ? parseFloat(h.wind_direction) : null),
      visibility: h.visibility != null ? `${h.visibility}km` : '--',
      rain: h.rain != null && h.rain > 0 ? `${h.rain}mm` : '-',
      cloudLow: h.cloudLow || 0,
      cloudTotal: h.cloudTotal || 0,
    }))

    // 云层高度分布
    let cloudBottom = '--', cloudTop = '--'
    if (detail.cloud_layers && detail.cloud_layers.length > 0) {
      const layers = detail.cloud_layers
      cloudBottom = layers[0].cloud_bottom_m != null ? Math.round(layers[0].cloud_bottom_m) : '--'
      cloudTop = layers[0].cloud_top_m != null ? Math.round(layers[0].cloud_top_m) : '--'
    }

    this.setData({
      loading: false,
      probValue: detail.cloud_probability || '--',
      probStars: stars,
      observLevel: obsLevel,
      rainAlert,
      windScore, windScoreVal: `${detail.wind_score}/12`,
      humidityScore, humidityScoreVal: `${detail.humidity_score}/45`,
      tempScore, tempScoreVal: `${detail.temp_range_score}/10`,
      cloudScore, cloudScoreVal: `${detail.cloud_score}/25`,
      windDesc, humidityDesc, tempDesc, cloudDesc: '云层高度正常',
      hourlyList,
      cloudBottom,
      cloudTop,
      cloudCondition,
      cloudConditionDesc,
      cloudConditionTip,
      cloudLayers: detail.cloud_layers || [],
      updateTime: new Date().toLocaleString('zh-CN'),
    })
  },

  // 选择云层图小时
  onSelectHour(e) {
    this.setData({ selectedHour: e.currentTarget.dataset.hour })
  }
})
