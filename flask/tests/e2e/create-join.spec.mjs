/**
 * The Create / Join screen: the only way into a game, so it can't be closed without one.
 */
import { test, expect } from '@playwright/test';
import { createJoinDialog, openApp } from './helpers.mjs';

test('Create / Join has no close button, which would leave a blank page', async ({ page }) => {
  await openApp(page);

  await expect(createJoinDialog(page).getByRole('button', { name: 'Close' })).toHaveCount(0);
});
