export const DESIGN_STORAGE_KEY = 'campus-food-review-design-overrides-v1'
export const TITLE_BASE_PX = 68

export const DESIGN_TOKENS = Object.freeze([
  {
    key: 'accent',
    group: '品牌配色',
    label: '主题色',
    type: 'color',
    defaultValue: '#245744',
    description: '按钮、选中分类、链接与强调图标',
  },
  {
    key: 'heroTitleSize',
    group: '标题与搜索',
    label: '标题字号（桌面基准）',
    type: 'range',
    defaultValue: TITLE_BASE_PX,
    min: 44,
    max: 88,
    step: 1,
    unit: 'px',
  },
  {
    key: 'heroSearchWidth',
    group: '标题与搜索',
    label: '搜索栏宽度',
    type: 'range',
    defaultValue: 300,
    min: 300,
    max: 640,
    step: 10,
    unit: 'px',
  },
  {
    key: 'heroSearchHeight',
    group: '标题与搜索',
    label: '搜索栏高度',
    type: 'range',
    defaultValue: 37.5,
    min: 28,
    max: 50,
    step: 0.5,
    unit: 'px',
  },
  {
    key: 'sectionGap',
    group: '间距与圆角',
    label: '标题区到筛选区间距',
    type: 'range',
    defaultValue: 8,
    min: 8,
    max: 80,
    step: 1,
    unit: 'px',
  },
  {
    key: 'cardGap',
    group: '间距与圆角',
    label: '店铺卡片间距',
    type: 'range',
    defaultValue: 11,
    min: 6,
    max: 32,
    step: 1,
    unit: 'px',
  },
  {
    key: 'categoryRadius',
    group: '间距与圆角',
    label: '分类按钮圆角',
    type: 'range',
    defaultValue: 40,
    min: 0,
    max: 40,
    step: 1,
    unit: 'px',
  },
  {
    key: 'cardRadius',
    group: '间距与圆角',
    label: '店铺卡片圆角',
    type: 'range',
    defaultValue: 16,
    min: 0,
    max: 32,
    step: 1,
    unit: 'px',
  },
  {
    key: 'mapHeight',
    group: '地图',
    label: '地图高度',
    type: 'range',
    defaultValue: 640,
    min: 360,
    max: 760,
    step: 10,
    unit: 'px',
  },
])

const TOKEN_BY_KEY = new Map(DESIGN_TOKENS.map((token) => [token.key, token]))

function mixHex(color, target, weight) {
  const channels = (hex) => [1, 3, 5].map((start) => parseInt(hex.slice(start, start + 2), 16))
  const source = channels(color)
  const destination = channels(target)
  const mixed = source.map((channel, index) => Math.round(channel + (destination[index] - channel) * weight))
  return `#${mixed.map((channel) => channel.toString(16).padStart(2, '0')).join('')}`
}

/**
 * 把面板的直观数值转换成页面实际使用的 CSS 变量。
 * 字号按原桌面基准 68px 换算为比例，保留原来 clamp() 的响应式行为。
 */
export function getThemeProperties(key, value) {
  switch (key) {
    case 'accent':
      return {
        '--accent': value,
        '--accent-hover': mixHex(value, '#000000', 0.24),
        '--accent-soft': mixHex(value, '#fffdf8', 0.87),
      }
    case 'heroTitleSize':
      return { '--hero-title-scale': (value / TITLE_BASE_PX).toFixed(4) }
    case 'heroSearchWidth':
      return { '--hero-search-width': `${value}px` }
    case 'heroSearchHeight':
      return { '--hero-search-height': `${value}px` }
    case 'sectionGap':
      return {
        '--home-section-gap': `${value}px`,
        '--home-section-gap-mobile': `${Math.round((value * 23) / 35)}px`,
      }
    case 'cardGap':
      return {
        '--card-gap': `${value}px`,
        '--card-gap-mobile': `${Math.round((value * 10) / 15)}px`,
      }
    case 'categoryRadius':
      return { '--category-radius': `${value}px` }
    case 'cardRadius':
      return { '--card-radius': `${value}px` }
    case 'mapHeight':
      return {
        '--map-height': `${value}px`,
        '--map-height-mobile': `${Math.round((value * 360) / 520)}px`,
      }
    default:
      return {}
  }
}

export const MANAGED_CSS_VARIABLES = Object.freeze([
  ...new Set(DESIGN_TOKENS.flatMap((token) => Object.keys(getThemeProperties(token.key, token.defaultValue)))),
])

export function getDesignToken(key) {
  return TOKEN_BY_KEY.get(key)
}

export function sanitizeDesignValue(token, rawValue) {
  if (token.type === 'range') {
    const number = Number(rawValue)
    if (!Number.isFinite(number)) return null
    return Math.min(token.max, Math.max(token.min, number))
  }
  if (token.type === 'color') {
    const color = String(rawValue).trim().toLowerCase()
    return /^#[0-9a-f]{6}$/.test(color) ? color : null
  }
  return null
}
