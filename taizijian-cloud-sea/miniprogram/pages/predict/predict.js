// pages/predict/predict.js
const api = require('../../utils/api.js')

function getToday() {
  const now = new Date()
  return `${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,'0')}-${String(now.getDate()).padStart(2,'0')}`
}
function getWeekday(dateStr) {
  const days = ['周日','周一','周二','周三','周四','周五','周六']
  return days[new Date(dateStr).substring(0,10).replace(/-/g, '/').split('/').map((v,i)=>i===1?String(+v-1):v).join('/')] || days[new Date(dateStr).getDay()]
}

Page({
  data: {
    loading: true,
    forecastList: [],
    selectedDay: 0,
    today: getToday(),
    hourlyList: [],
    bestWindows: [],
    summary: null,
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
      const list = await api.get7DaysForecast()
      const forecastList = list.map((item, idx) => ({
        ...item,
        weekday: this._getWeekday(item.date),
        scoreColor: item.total_score >= 70 ? 'green' : item.total_score >= 40 ? 'yellow' : 'red',
        scoreTag: item.total_score >= 70 ? 'tag-green' : item.total_score >= 40 ? 'tag-yellow' : 'tag-red',
        tagText: item.total_score >= 70 ? '推荐' : item.total_score >= 40 ? '观望' : '不建议',
      }))

      this.setData({ forecastList })

      // 默认加载今天
      if (list.length > 0) {
        await this.loadDayDetail(0)
      }

      // 生成汇总
      const goodDays = list.filter(d => d.total_score >= 70)
      let summary = null
      if (goodDays.length > 0) {
        summary = `未来7天中 ${goodDays.length} 天云海概率较高，最佳日期为 ${goodDays[0].date}（${this._getWeekday(goodDays[0].date)}），综合评分 ${goodDays[0].total_score} 分`
      } else {
        const medDays = list.filter(d => d.total_score >= 40)
        if (medDays.length > 0) {
          summary = `未来7天暂无高概率日，建议关注 ${medDays[0].date}（${this._getWeekday(medDays[0].date)}）的天气变化`
        } else {
          summary = '未来7天云海概率普遍较低，建议关注天气变化'
        }
      }
      this.setData({ summary })
    } catch (e) {
      console.error(e)
      wx.showToast({ title: '数据加载失败', icon: 'none' })
    } finally {
      this.setData({ loading: false })
    }
  },

  async loadDayDetail(idx) {
    const list = this.data.forecastList
    if (!list[idx]) return
    try {
      const detail = await api.getForecastDetail(list[idx].date)
      const hourlyList = (detail.hourly_data || []).map(h => ({
        time: h.time ? h.time.substring(11, 16) : '--:--',
        weather: this._weatherEmoji(h.weather),
        temp: h.temperature != null ? `${Math.round(h.temperature)}°` : '--',
        humidity: h.humidity != null ? `${Math.round(h.humidity)}%` : '--',
        wind: h.wind_speed != null ? `${h.wind_speed.toFixed(1)}m/s` : '--',
        rain: h.rain != null && h.rain > 0 ? `${h.rain}mm` : '-',
        cloudLow: h.cloudLow || 0,
      }))

      const updated = [...list]
      updated[idx].hourlyList = hourlyList
      updated[idx].detail = detail
      this.setData({
        forecastList: updated,
        selectedDay: idx,
        hourlyList,
        bestWindows: this._findBestWindows(hourlyList)
      })
    } catch (e) {
      console.error(e)
    }
  },

  onSelectDay(e) {
    this.loadDayDetail(e.currentTarget.dataset.idx)
  },

  _getWeekday(dateStr) {
    const days = ['周日','周一','周二','周三','周四','周五','周六']
    return days[new Date(dateStr).getDay()]
  },

  _weatherEmoji(code) {
    const map = { '晴':'☀️','多云':'⛅','阴':'☁️','小雨':'🌧️','中雨':'🌧️','大雨':'⛈️','雷阵雨':'⛈️','default':'🌤️' }
    return map[code] || map['default']
  },

  _findBestWindows(hourlyList) {
    // 找湿度高、风速低的时段（云海最佳）
    const windows = []
    let inWindow = false, start = null, bestHumidity = 0
    hourlyList.forEach(h => {
      const humidity = parseFloat(h.humidity) || 0
      const wind = parseFloat(h.wind) || 99
      if (humidity >= 80 && wind < 8 && !inWindow) {
        inWindow = true; start = h.time; bestHumidity = humidity
      } else if (inWindow && (humidity < 75 || wind >= 10)) {
        windows.push({ start, end: hourlyList[hourlyList.indexOf(h) - 1]?.time || h.time, humidity: bestHumidity })
        inWindow = false
      }
    })
    if (inWindow && hourlyList.length > 0) {
      windows.push({ start, end: hourlyList[hourlyList.length - 1].time, humidity: bestHumidity })
    }
    return windows.slice(0, 3)
  }
})
