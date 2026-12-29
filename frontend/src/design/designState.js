import { reactive } from 'vue'
import {
  DESIGN_STORAGE_KEY,
  DESIGN_TOKENS,
  MANAGED_CSS_VARIABLES,
  getDesignToken,
  getThemeProperties,
  sanitizeDesignValue,
} from './designTokens.js'

function readStoredOverrides() {
  try {
    const stored = JSON.parse(window.localStorage.getItem(DESIGN_STORAGE_KEY) || '{}')
    const overrides = {}
    for (const token of DESIGN_TOKENS) {
      if (!Object.prototype.hasOwnProperty.call(stored, token.key)) continue
      const value = sanitizeDesignValue(token, stored[token.key])
      if (value !== null && value !== token.defaultValue) overrides[token.key] = value
    }
    return overrides
  } catch {
    return {}
  }
}

export const designState = reactive({
  overrides: readStoredOverrides(),
})

let initialized = false

function persistOverrides() {
  try {
    if (Object.keys(designState.overrides).length) {
      window.localStorage.setItem(DESIGN_STORAGE_KEY, JSON.stringify(designState.overrides))
    } else {
      window.localStorage.removeItem(DESIGN_STORAGE_KEY)
    }
  } catch {
    // 无痕模式或浏览器禁用存储时仍可在本次会话里预览。
  }
}

function applyThemeOverrides() {
  const root = document.documentElement
  for (const variable of MANAGED_CSS_VARIABLES) root.style.removeProperty(variable)
  for (const [key, value] of Object.entries(designState.overrides)) {
    const properties = getThemeProperties(key, value)
    for (const [variable, cssValue] of Object.entries(properties)) root.style.setProperty(variable, cssValue)
  }
}

/** 只在开发预览里调用，把本机保存的调节参数应用到页面。 */
export function initDesignState() {
  if (initialized) return
  initialized = true
  applyThemeOverrides()
}

export function setDesignOverride(key, rawValue) {
  const token = getDesignToken(key)
  if (!token) return
  const value = sanitizeDesignValue(token, rawValue)
  if (value === null) return
  const next = { ...designState.overrides }
  if (value === token.defaultValue) delete next[key]
  else next[key] = value
  designState.overrides = next
  persistOverrides()
  applyThemeOverrides()
}

export function resetDesignOverrides() {
  designState.overrides = {}
  persistOverrides()
  applyThemeOverrides()
}

export function buildDesignCss() {
  const declarations = []
  for (const token of DESIGN_TOKENS) {
    if (!Object.prototype.hasOwnProperty.call(designState.overrides, token.key)) continue
    const properties = getThemeProperties(token.key, designState.overrides[token.key])
    for (const [variable, value] of Object.entries(properties)) declarations.push(`  ${variable}: ${value};`)
  }
  return declarations.length ? `:root {\n${declarations.join('\n')}\n}` : ''
}
