import { afterEach, describe, expect, it } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { MixedViewer3D, worldFrame } from './MixedViewer3D.tsx'
import { MIXED_FIXTURE_REQUEST, MIXED_FIXTURE_RESULT } from '../../test/mixedFixtures.ts'

const build = MIXED_FIXTURE_RESULT.builds[0]!
const skus = MIXED_FIXTURE_REQUEST.skus
const pallet = MIXED_FIXTURE_REQUEST.pallet

const baseProps = {
  skus,
  pallet,
  visibleLayers: 2,
  onVisibleLayersChange: () => {},
  topView: false,
  highlightedSku: null,
}

afterEach(cleanup)

describe('MixedViewer3D — empty state', () => {
  it('prompts to select a build when none is selected', () => {
    render(<MixedViewer3D {...baseProps} build={undefined} />)
    expect(screen.getByText('Select a build to see it in 3D.')).toBeInTheDocument()
  })
})

describe('MixedViewer3D — WebGL fallback', () => {
  // jsdom has no WebGL context (same real fallback path Viewer3D.test.tsx exercises), so this
  // never mounts <Canvas> — the layer slider, hover tooltip and per-SKU meshes are only
  // reachable with real WebGL (e2e/visual-pass coverage, not this unit suite).
  it('shows the WebGL-unavailable message instead of mounting a canvas, for a selected build', () => {
    render(<MixedViewer3D {...baseProps} build={build} />)
    expect(screen.getByText("3D view needs WebGL, which isn't available in this browser.")).toBeInTheDocument()
    expect(document.querySelector('canvas')).not.toBeInTheDocument()
    expect(document.querySelector('#viewer3d')).not.toBeInTheDocument()
  })
})

describe('worldFrame — vertical camera-framing span (R37b)', () => {
  const pallet = { length_mm: 1200, width_mm: 1000, height_mm: 150 }

  it('uses bounds.height directly, without adding the deck height a second time', () => {
    // `bounds.height` is already ground-to-top (mixedScene.ts's `boundsForBuild`: it's
    // `build.load_height_mm / 1000`, which itself is "pallet height + Σ layer heights",
    // R13) — the deck is already inside it. The buggy version computed
    // `deckHeight + bounds.height`, inflating the vertical span the camera fits to and
    // shrinking the build's apparent size in the frame (controller: ~35% fill instead of
    // ~70%). Regression guard: 0.6 must stay 0.6, not grow to 0.75 (0.6 + 0.15 deck).
    const frame = worldFrame({ minX: 0, maxX: 1, minZ: 0, maxZ: 0.8, height: 0.6 }, pallet)
    expect(frame.height).toBeCloseTo(0.6, 9)
  })

  it('still uses the full pallet footprint (not just the load) for the horizontal span', () => {
    // Unchanged behaviour: a load narrower than the pallet still frames the whole deck
    // (same convention Viewer3D.tsx's `viewBounds` uses for the Pallet tool).
    const frame = worldFrame({ minX: 0.2, maxX: 0.4, minZ: 0.1, maxZ: 0.3, height: 0.5 }, pallet)
    expect(frame.maxX - frame.minX).toBeCloseTo(1.2, 9)
    expect(frame.maxZ - frame.minZ).toBeCloseTo(1.0, 9)
  })
})
