import { afterEach, describe, expect, it } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { MixedViewer3D } from './MixedViewer3D.tsx'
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
