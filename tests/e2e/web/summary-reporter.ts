import { appendFileSync } from 'node:fs'
import type { FullConfig, Reporter, Suite, TestCase } from '@playwright/test/reporter'

/**
 * Atlanan senaryoları geçenlerden ayrı sayar ve nedenleriyle listeler (#54). GitHub Actions'ta aynı
 * özet job sayfasına yazılır; atlanan senaryo varsa uyarı da eklenir. Sonucu değiştirmez.
 */
export default class SummaryReporter implements Reporter {
  private suite: Suite | undefined

  onBegin(_config: FullConfig, suite: Suite) {
    this.suite = suite
  }

  onEnd() {
    const tests = this.suite?.allTests() ?? []
    const by = (outcome: ReturnType<TestCase['outcome']>) =>
      tests.filter((item) => item.outcome() === outcome)
    const skipped = by('skipped')
    const counts = [
      `${by('expected').length} geçti`,
      `${by('flaky').length} tekrar denemede geçti`,
      `${by('unexpected').length} başarısız`,
      `${skipped.length} atlandı (geçmiş sayılmaz)`,
    ].join(', ')
    const rows = skipped.map((item) => {
      const project = item.parent.project()?.name ?? ''
      const reason = item.annotations.find((note) => note.type === 'skip')?.description
      return `[${project}] ${item.title}: ${reason ?? 'neden belirtilmedi'}`
    })

    console.log(`\nÖzet: ${counts}`)
    for (const row of rows) console.log(`  ATLANDI ${row}`)

    const summaryFile = process.env.GITHUB_STEP_SUMMARY
    if (!summaryFile) return
    const list = rows.length ? `\n\n**Atlanan senaryolar**\n\n${rows.map((row) => `- ${row}`).join('\n')}` : ''
    appendFileSync(summaryFile, `### Playwright\n\n${counts}${list}\n`)
    if (rows.length) console.log(`::warning title=Playwright::${rows.length} senaryo atlandı; kabul edilmiş sayılmaz.`)
  }
}
