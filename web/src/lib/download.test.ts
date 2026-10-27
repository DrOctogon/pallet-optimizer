import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { triggerDownload } from './download.ts'

describe('triggerDownload', () => {
  let clickSpy: ReturnType<typeof vi.spyOn>

  beforeEach(() => {
    clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
  })

  afterEach(() => {
    clickSpy.mockRestore()
  })

  it('creates a temporary anchor with the given href/download, clicks it once, then removes it', () => {
    const before = document.body.querySelectorAll('a').length

    triggerDownload('blob:fake-url', 'report.pdf')

    expect(clickSpy).toHaveBeenCalledTimes(1)
    // The anchor is appended, clicked and removed synchronously — nothing should remain.
    expect(document.body.querySelectorAll('a').length).toBe(before)
  })

  it('sets href and download on the anchor before clicking', () => {
    let seenHref = ''
    let seenDownload = ''
    clickSpy.mockImplementation(function (this: HTMLAnchorElement) {
      seenHref = this.href
      seenDownload = this.download
    })

    triggerDownload('data:image/png;base64,AAAA', 'pallet.png')

    expect(seenHref).toBe('data:image/png;base64,AAAA')
    expect(seenDownload).toBe('pallet.png')
  })
})
