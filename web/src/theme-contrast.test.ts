/// <reference types="node" />
import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'

// Vitest CSS'i işlemediği için (`css: false`) dosya doğrudan okunur; testler web/ kökünden koşar.
const css = readFileSync('src/index.css', 'utf8')

// WCAG 2.1 göreli parlaklık ve kontrast oranı.
function luminance(hex: string) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

function contrast(a: string, b: string) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

/** `fg` rengini `alpha` opaklıkla `bg` üzerine karıştırır (ör. bg-primary/10). */
function mix(fg: string, bg: string, alpha: number) {
  const channel = (hex: string, i: number) => parseInt(hex.slice(i, i + 2), 16)
  return (
    '#' +
    [1, 3, 5]
      .map((i) => Math.round(alpha * channel(fg, i) + (1 - alpha) * channel(bg, i)))
      .map((c) => c.toString(16).padStart(2, '0'))
      .join('')
  )
}

function tokens(selector: string) {
  const start = css.indexOf(`${selector} {`)
  const block = css.slice(start, css.indexOf('}', start))
  const value = (name: string) => {
    const match = block.match(new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})`))
    if (!match) throw new Error(`${selector} içinde --${name} yok`)
    return match[1].toLowerCase()
  }
  return value
}

const AA = 4.5

describe.each([
  ['koyu tema', ':root'],
  ['açık tema', ':root.light'],
])('%s renkleri WCAG 1.4.3 AA kontrastını sağlar (#54)', (_, selector) => {
  const t = tokens(selector)

  it.each(['primary', 'secondary'])('--$0-foreground, --$0 üzerinde en az 4.5:1', (name) => {
    expect(contrast(t(`${name}-foreground`), t(name))).toBeGreaterThanOrEqual(AA)
  })

  it.each(['primary', 'secondary'])('--$0 yazı olarak zemin, kart, muted ve %10 tint üzerinde en az 4.5:1', (name) => {
    const color = t(name)
    for (const bg of [t('background'), t('card'), t('muted'), mix(color, t('background'), 0.1)]) {
      expect(contrast(color, bg)).toBeGreaterThanOrEqual(AA)
    }
  })
})
