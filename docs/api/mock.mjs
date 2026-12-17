#!/usr/bin/env node
// Prism mock sunucusu (#20). Prism, openapi.yaml'daki yolları kökten sunar ve `servers` içindeki
// `/api/v1` önekini kullanmaz; web ve mobil ise her ucu `/api/v1` altında çağırır (sağlık uçları
// hariç). Bu betik sözleşmenin geçici bir kopyasında yolların başına `/api/v1` ekler, `/health` ve
// `/health/db` kökte kalır, ve Prism'i o kopyayla başlatır. openapi.yaml değişmez.
//
//   node docs/api/mock.mjs                    # http://127.0.0.1:4010
//   node docs/api/mock.mjs --host 0.0.0.0     # telefondan erişim için (aynı ağ)
//   node docs/api/mock.mjs --port 4011
//
// Ek bağımlılık yok: Prism `npx` ile indirilir. 5.14.2, Node 18+ ile çalışan son sürümdür
// (5.15 ve sonrası Node 24 ister; CI ve ekip Node 22 kullanıyor).

import { spawn } from 'node:child_process'
import { readFileSync, rmSync, writeFileSync } from 'node:fs'
import { networkInterfaces, tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'

const PRISM = '@stoplight/prism-cli@5.14.2'
const API_PREFIX = '/api/v1'
const ROOT_PATHS = new Set(['/health', '/health/db'])

const { values: args } = parseArgs({
  options: {
    host: { type: 'string', default: '127.0.0.1' },
    port: { type: 'string', default: '4010' },
  },
})

/** `paths:` bölümündeki yol anahtarlarına (iki boşluk girintili `/…:` satırları) önek ekler. */
function prefixPaths(yamlText) {
  let inPaths = false
  let count = 0
  const lines = yamlText.split('\n').map((line) => {
    if (/^\S/.test(line)) inPaths = line.startsWith('paths:')
    const match = inPaths && line.match(/^ {2}(\/[^:\s]*):(\s*)$/)
    if (!match || ROOT_PATHS.has(match[1])) return line
    count += 1
    return `  ${API_PREFIX}${match[1]}:${match[2]}`
  })
  if (count === 0) throw new Error('openapi.yaml içinde `paths:` altında yol bulunamadı.')
  return { text: lines.join('\n'), count }
}

function lanAddress() {
  for (const addresses of Object.values(networkInterfaces())) {
    for (const address of addresses ?? []) {
      if (address.family === 'IPv4' && !address.internal) return address.address
    }
  }
  return null
}

const source = join(dirname(fileURLToPath(import.meta.url)), 'openapi.yaml')
const { text, count } = prefixPaths(readFileSync(source, 'utf8'))
const mockSpec = join(tmpdir(), `getin-openapi-mock-${process.pid}.yaml`)
writeFileSync(mockSpec, text)

const listenAll = args.host === '0.0.0.0'
const localUrl = `http://${listenAll ? '127.0.0.1' : args.host}:${args.port}`
const lan = listenAll ? lanAddress() : null
const deviceUrl = lan ? `http://${lan}:${args.port}` : null

console.log(`GetIn mock API (Prism ${PRISM.split('@').pop()})`)
console.log(`  Sözleşme:   ${source} (${count} yol ${API_PREFIX} altında; /health ve /health/db kökte)`)
console.log(`  Dinliyor:   ${args.host}:${args.port}`)
console.log(`  Örnek:      ${localUrl}${API_PREFIX}/categories , ${localUrl}/health`)
console.log('  Web:        VITE_API_URL=' + localUrl)
if (deviceUrl) {
  console.log('  Mobil:      EXPO_PUBLIC_API_URL=' + deviceUrl + '   (telefon ve bilgisayar aynı ağda)')
} else {
  console.log(`  Mobil:      EXPO_PUBLIC_API_URL=${localUrl}   (iOS simülatörü)`)
  console.log(`              EXPO_PUBLIC_API_URL=http://10.0.2.2:${args.port}   (Android emülatörü)`)
  console.log('              Telefon için --host 0.0.0.0 ile başlatın.')
}
console.log('  İstemciler /api/v1 önekini kendileri ekler; env değerine önek yazmayın.\n')

const prism = spawn(
  'npx',
  ['--yes', PRISM, 'mock', mockSpec, '--host', args.host, '--port', args.port],
  { stdio: 'inherit', shell: process.platform === 'win32' },
)

const cleanup = () => rmSync(mockSpec, { force: true })
for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => prism.kill(signal))
}
prism.on('exit', (code, signal) => {
  cleanup()
  process.exit(signal ? 0 : (code ?? 0))
})
