import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { Viewer3D, captureCanvasPng, hasWebGL } from './Viewer3D.tsx'
import { makeSolution } from '../test/factories.ts'
import { starterInputs } from '../lib/defaults.ts'
import { FALLBACK_PALLETS } from '../lib/defaults.ts'

const inputs = starterInputs('imperial', FALLBACK_PALLETS[0]!)

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('Viewer3D — empty state', () => {
  it('shows a prompt to select a solution when none is selected', () => {
    render(<Viewer3D solution={undefined} inputs={inputs} />)
    expect(screen.getByText('Select a solution to see it in 3D.')).toBeInTheDocument()
  })
})

describe('Viewer3D — WebGL fallback', () => {
  // jsdom has no WebGL context, so this exercises the real fallback path (no <Canvas> mount).
  it('shows the WebGL-unavailable message instead of mounting a canvas', () => {
    render(<Viewer3D solution={makeSolution()} inputs={inputs} />)
    expect(screen.getByText("3D view needs WebGL, which isn't available in this browser.")).toBeInTheDocument()
    expect(document.querySelector('canvas')).not.toBeInTheDocument()
  })
})

describe('hasWebGL', () => {
  it('returns false in jsdom (no WebGL context available)', () => {
    expect(hasWebGL()).toBe(false)
  })
})

describe('captureCanvasPng', () => {
  it('returns null when there is no #viewer3d canvas in the document', () => {
    document.body.innerHTML = ''
    expect(captureCanvasPng()).toBeNull()
  })

  it('returns the canvas data URL when #viewer3d contains a canvas', () => {
    document.body.innerHTML = '<div id="viewer3d"><canvas></canvas></div>'
    const canvas = document.querySelector('#viewer3d canvas') as HTMLCanvasElement
    canvas.toDataURL = vi.fn(() => 'data:image/png;base64,stub')
    expect(captureCanvasPng()).toBe('data:image/png;base64,stub')
  })
})
