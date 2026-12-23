import { expect, Page, test } from '@playwright/test';

async function columnCount(page: Page): Promise<number> {
  return page
    .locator('.drink-menu__grid')
    .evaluate((el) => getComputedStyle(el).gridTemplateColumns.split(' ').filter(Boolean).length);
}

async function expectNoHorizontalScroll(page: Page): Promise<void> {
  const fits = await page.evaluate(
    () => document.documentElement.scrollWidth <= document.documentElement.clientWidth,
  );
  expect(fits).toBe(true);
}

async function expectTouchTargets(page: Page): Promise<void> {
  const controls = page.locator('.drink-menu select, .drink-menu input, .drink-menu button');
  const count = await controls.count();
  expect(count).toBeGreaterThan(0);
  for (let i = 0; i < count; i++) {
    const box = await controls.nth(i).boundingBox();
    expect(box).not.toBeNull();
    expect(box!.width).toBeGreaterThanOrEqual(44);
    expect(box!.height).toBeGreaterThanOrEqual(44);
  }
}

const seed = {
  drinks: [
    { id: 1, name: 'Mojito', image_url: null, abv: 100, is_favorite: true, recipe_type: 'inline' },
    { id: 2, name: 'Negroni', image_url: null, abv: 240, is_favorite: false, recipe_type: 'inline' },
    { id: 3, name: 'Gin Fizz', image_url: null, abv: 120, is_favorite: false, recipe_type: 'inline' },
    { id: 4, name: 'Daiquiri', image_url: null, abv: 150, is_favorite: false, recipe_type: 'inline' },
  ],
  ingredients: [
    { id: 1, name: 'Rum', in_cabinet: true },
    { id: 2, name: 'Gin', in_cabinet: true },
  ],
  drink_ingredients: [
    { drink_id: 1, ingredient_id: 1 },
    { drink_id: 2, ingredient_id: 2 },
    { drink_id: 3, ingredient_id: 2 },
    { drink_id: 4, ingredient_id: 1 },
  ],
  recipes: [1, 2, 3, 4].map((id) => ({ drink_id: id, instructions: 'Mix', url: null })),
  sessions: [],
};

test.beforeEach(async ({ page }) => {
  await page.addInitScript((data) => {
    localStorage.setItem('drink-menu-mock-store', JSON.stringify(data));
  }, seed);
});

const sizes = [
  { name: 'Phone_Portrait', width: 390, height: 700, columns: 1 },
  { name: 'Phone_Landscape', width: 700, height: 390, columns: 2 },
  { name: 'Tablet (iPad)', width: 1024, height: 1366, columns: 3 },
];

for (const { name, width, height, columns } of sizes) {
  test(`${name} ${width}x${height}: ${columns} column(s), no horizontal scroll, 44px targets`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height });
    await page.goto('/');
    await page.locator('.drink-menu__grid').waitFor();
    expect(await columnCount(page)).toBe(columns);
    await expectNoHorizontalScroll(page);
    await expectTouchTargets(page);
  });
}

test('rotation 390x700 to 700x390 reflows to 2 columns and keeps sort and filter', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 700 });
  await page.goto('/');
  await page.locator('.drink-menu__grid').waitFor();
  expect(await columnCount(page)).toBe(1);

  const sort = page.locator('.drink-menu__sort-button');
  const filterInput = page.locator('.drink-menu app-multi-select input');
  const selectedChips = page.locator('[data-testid=selected-options] li');
  await sort.click();
  await sort.click();
  await filterInput.click();
  await page.locator('[role=option]').first().click();

  await page.setViewportSize({ width: 700, height: 390 });
  await expect.poll(() => columnCount(page)).toBe(2);
  await expect(sort).toHaveAttribute('data-sort', 'abv-desc');
  await expect(selectedChips).toHaveCount(1);
});
