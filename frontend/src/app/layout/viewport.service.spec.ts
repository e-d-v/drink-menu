import { TestBed } from '@angular/core/testing';
import { ViewportClassification } from './models/viewport-classification';
import { ViewportService } from './viewport.service';

/** Minimal matchMedia fake that evaluates the three queries against a width and height. */
class FakeMedia {
  width = 0;
  height = 0;
  private lists: { query: string; matches: boolean; listeners: Set<() => void> }[] = [];

  private eval(query: string): boolean {
    if (query.includes('min-width: 768px')) return this.width >= 768;
    if (query.includes('max-width: 575.98px')) return this.width <= 575.98;
    if (query.includes('orientation: portrait')) return this.height >= this.width;
    throw new Error(`Unexpected query ${query}`);
  }

  matchMedia = (query: string) => {
    const entry = { query, matches: this.eval(query), listeners: new Set<() => void>() };
    this.lists.push(entry);
    return {
      get matches() {
        return entry.matches;
      },
      media: query,
      addEventListener: (_: string, fn: () => void) => entry.listeners.add(fn),
      removeEventListener: (_: string, fn: () => void) => entry.listeners.delete(fn),
    };
  };

  resize(width: number, height: number): void {
    this.width = width;
    this.height = height;
    for (const l of this.lists) {
      const next = this.eval(l.query);
      if (next !== l.matches) {
        l.matches = next;
        l.listeners.forEach((fn) => fn());
      }
    }
  }
}

describe('ViewportService', () => {
  let media: FakeMedia;

  function create(width: number, height: number): ViewportService {
    media = new FakeMedia();
    media.width = width;
    media.height = height;
    window.matchMedia = media.matchMedia as unknown as typeof window.matchMedia;
    TestBed.resetTestingModule();
    return TestBed.inject(ViewportService);
  }

  const cases: [string, number, number, ViewportClassification][] = [
    ['portrait 575', 575, 900, 'phone-portrait'],
    ['portrait 576', 576, 900, 'phone-landscape'],
    ['portrait 767', 767, 1000, 'phone-landscape'],
    ['portrait 768', 768, 1000, 'tablet'],
    ['landscape 767', 767, 500, 'phone-landscape'],
    ['landscape 768', 768, 500, 'tablet'],
  ];

  it.each(cases)('classifies %s px', (_name, w, h, expected) => {
    expect(create(w, h).classification()).toBe(expected);
  });

  it('updates the signal on change events (rotation)', () => {
    const service = create(390, 700);
    expect(service.classification()).toBe('phone-portrait');
    media.resize(700, 390);
    expect(service.classification()).toBe('phone-landscape');
    media.resize(1024, 1366);
    expect(service.classification()).toBe('tablet');
  });
});
