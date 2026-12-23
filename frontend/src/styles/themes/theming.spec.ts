/**
 * @jest-environment node
 */
import { readdirSync, readFileSync, statSync } from 'fs';
import { join } from 'path';

/**
 * Example-based theming tests.
 * Validates: Requirements 11.1, 11.3, 11.5, 13.1, 13.2, 13.3
 */
const ROOT = process.cwd();
const THEME_DIR = join(ROOT, 'src/styles/themes');
const APP_DIR = join(ROOT, 'src/app');
const FA_METADATA = join(ROOT, 'node_modules/@fortawesome/fontawesome-free/metadata/icon-families.json');

const stripComments = (css: string) => css.replace(/\/\*[\s\S]*?\*\//g, '');

function parseTokens(file: string): Map<string, string> {
  const css = stripComments(readFileSync(file, 'utf8'));
  const tokens = new Map<string, string>();
  for (const m of css.matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)) {
    tokens.set(m[1], m[2].trim());
  }
  return tokens;
}

function walk(dir: string, ext: string, out: string[] = []): string[] {
  for (const name of readdirSync(dir)) {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) walk(full, ext, out);
    else if (name.endsWith(ext)) out.push(full);
  }
  return out;
}

const themeFiles = readdirSync(THEME_DIR).filter((f) => /^theme-.*\.css$/.test(f));
const canonical = parseTokens(join(THEME_DIR, 'theme-default.css'));

describe('Theme completeness (11.1, 11.3)', () => {
  it('ships the default and New Year\'s Eve themes', () => {
    expect(themeFiles).toEqual(
      expect.arrayContaining(['theme-default.css', 'theme-new-years-eve.css']),
    );
  });

  it('canonical theme defines a non-empty token set', () => {
    expect(canonical.size).toBeGreaterThan(0);
  });

  it.each(themeFiles)('%s defines a value for every canonical token', (file) => {
    const tokens = parseTokens(join(THEME_DIR, file));
    const missing = [...canonical.keys()].filter((k) => !tokens.get(k));
    expect(missing).toEqual([]);
  });
  
  it('canonical theme includes the --controls-background token (11.6)', () => {
    expect(canonical.has('--controls-background')).toBe(true);
  });

  it.each(themeFiles)('%s defines --controls-background (11.6)', (file) => {
    expect(parseTokens(join(THEME_DIR, file)).get('--controls-background')).toBeTruthy();
  });
});

describe('Controls panel background (11.6, 11.7)', () => {
  it('default theme sets --controls-background to transparent', () => {
    expect(canonical.get('--controls-background')).toBe('transparent');
  });

  it('New Year\'s Eve theme sets --controls-background equal to --color-surface', () => {
    const tokens = parseTokens(join(THEME_DIR, 'theme-new-years-eve.css'));
    expect(tokens.get('--controls-background')).toBeTruthy();
    expect(tokens.get('--controls-background')).toBe(tokens.get('--color-surface'));
  });
});

describe('Icon tokens (13.1, 13.2, 13.3)', () => {
  const families = JSON.parse(readFileSync(FA_METADATA, 'utf8')) as Record<
    string,
    { familyStylesByLicense: { free: { family: string; style: string }[] } }
  >;
  const iconTokenNames = [...canonical.keys()].filter((k) => k.startsWith('--icon-'));

  it('canonical theme defines at least the favorite icon token', () => {
    expect(iconTokenNames).toContain('--icon-favorite');
  });

  describe.each(themeFiles)('%s', (file) => {
    const tokens = parseTokens(join(THEME_DIR, file));
    it.each(iconTokenNames)('%s resolves to a valid FontAwesome 7 Free icon', (name) => {
      const value = tokens.get(name) ?? '';
      const m = value.match(/^['"]fa-(solid|regular|brands) fa-([a-z0-9-]+)['"]$/);
      expect(m).not.toBeNull();
      const [, style, icon] = m!;
      const free = families[icon]?.familyStylesByLicense?.free ?? [];
      expect(free.some((f) => f.style === style)).toBe(true);
    });
  });
});

describe('No hard-coded styling in component styles (11.5)', () => {
  const styleFiles = walk(APP_DIR, '.scss');
  const SPACING_PROPS =
    /^(margin|padding|gap|row-gap|column-gap|margin-[a-z]+|padding-[a-z]+)$/;
  const COLOR_PROPS =
    /^(color|background|background-color|border|border-[a-z-]*color|outline|outline-color|fill|stroke|box-shadow|text-shadow)$/;
  const FONT_PROPS = /^(font-family|font-size|font-weight|line-height|font)$/;
  const COLOR_LITERAL = /#[0-9a-fA-F]{3,8}\b|\b(rgba?|hsla?|hwb|lab|lch|oklab|oklch)\(/;
  const LENGTH_LITERAL = /(^|[\s(,])-?\d*\.?\d+(px|rem|em|%|vw|vh|pt)\b/;

  /** Remove var(...) expressions (including fallbacks) so only literals remain. */
  function stripVars(value: string): string {
    let out = value;
    let prev;
    do {
      prev = out;
      out = out.replace(/var\([^()]*\)/g, ' ');
    } while (out !== prev);
    return out;
  }

  function findViolations(scss: string): string[] {
    const violations: string[] = [];
    for (const m of stripComments(scss).matchAll(/([a-z-]+)\s*:\s*([^;{}]+);/g)) {
      const prop = m[1];
      const value = stripVars(m[2]);
      if (SPACING_PROPS.test(prop) && LENGTH_LITERAL.test(value)) violations.push(m[0]);
      else if (COLOR_PROPS.test(prop) && COLOR_LITERAL.test(value)) violations.push(m[0]);
      else if (FONT_PROPS.test(prop) && prop !== 'font' && value.trim() !== '' && !/^\s*(inherit|initial|unset)\s*$/.test(value)) violations.push(m[0]);
      else if (prop === 'font' && !/^\s*(inherit|initial|unset)\s*$/.test(value)) violations.push(m[0]);
    }
    return violations;
  }

  it('finds component style files', () => {
    expect(styleFiles.length).toBeGreaterThan(0);
  });

  it('detector flags color, font, and spacing literals', () => {
    expect(findViolations('a { color: #fff; }')).toHaveLength(1);
    expect(findViolations('a { background: rgba(0,0,0,.5); }')).toHaveLength(1);
    expect(findViolations('a { font-family: Arial; }')).toHaveLength(1);
    expect(findViolations('a { padding: 0.75rem 1rem; }')).toHaveLength(1);
    expect(findViolations('a { gap: var(--spacing-card); padding: calc(var(--spacing-card) / 2); color: var(--color-error, #fff); }')).toHaveLength(0);
  });

  it.each(styleFiles.map((f) => [f.replace(ROOT + '/', ''), f]))('%s has no literals', (_n, file) => {
    expect(findViolations(readFileSync(file, 'utf8'))).toEqual([]);
  });
});
