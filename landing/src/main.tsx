import { createRoot } from 'react-dom/client'
import { KiboriLandingPage } from './shaders/kibori-landing-page/KiboriLandingPage'
import './shaders/threeui.css'

function supportsWorkshop() {
  const gl = document.createElement('canvas').getContext('webgl2')
  if (!gl) return false
  gl.getExtension('WEBGL_lose_context')?.loseContext()
  return true
}

// Preserve links saved before the workspace moved off the root page.
if (location.hash) {
  location.replace('/workspace' + location.hash)
} else {
  createRoot(document.getElementById('scene')!).render(
    supportsWorkshop()
      ? <div className="shader-frame"><KiboriLandingPage /></div>
      : <p className="unsupported">The Kibori workshop needs WebGL 2. You can still open Fabson.</p>
  )
}
