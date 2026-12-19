import { build } from 'esbuild'
import { copyFile } from 'node:fs/promises'

await build({
  entryPoints: ['src/main.tsx'], outfile: '../web/landing.js',
  bundle: true, minify: true, jsx: 'automatic', legalComments: 'inline',
  external: ['./fonts/*']
})
await copyFile('node_modules/three/build/three.module.min.js', '../web/three.module.min.js')
await copyFile('node_modules/three/LICENSE', '../web/three.LICENSE.txt')
