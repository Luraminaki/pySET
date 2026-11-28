import { defineConfig } from '@playwright/test';
import { TEST_CONFIG_FILE, apiUrl } from './tests/e2e/backend.mjs';

const pythonBin = process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python';

export default defineConfig({
  testDir: './tests/e2e',
  timeout: 30000,
  // A single "click SET!, pick a player, submit" sequence chains several store actions, each
  // with its own network round-trip (submit -> game state refresh -> player state refresh),
  // on top of the dev server's on-demand compilation overhead. Playwright's 5s default
  // assertion timeout is occasionally too tight for the assertion right after such a chain,
  // even though the app itself is behaving correctly. 10s gives enough margin.
  expect: {
    timeout: 10000,
  },
  // The backend is one shared, stateful process for the whole run (in-memory game sessions) --
  // running tests serially keeps that simple instead of chasing cross-test interference.
  fullyParallel: false,
  workers: 1,
  // The list in the terminal, plus the HTML report `npm run test:e2e:report` opens (written to
  // playwright-report/, git-ignored, never opened on its own).
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: 'http://localhost:3000',
    trace: 'retain-on-failure',
  },
  webServer: [
    {
      // Runs against config.test.json (MAX_SESSIONS raised well above the real config's 5) so a
      // full test run never hits the session cap. reuseExistingServer is deliberately off here:
      // silently reusing a real dev backend (config.json, MAX_SESSIONS=5) would misconfigure the
      // whole suite without any visible error.
      //
      // server_app.py refuses to boot unless flask/dist exists, even though these tests exercise
      // the Vite dev server below (not Flask's static serving) -- so a clean checkout that never
      // ran `npm run generate` would otherwise fail here before a single test runs. The mkdirSync
      // call is a no-op if flask/dist already exists (e.g. a real build). server_app.py also
      // checks that the build has its 404.html, so an empty one is written when it's missing
      // (never over a real build's).
      command: `node -e "const fs=require('fs');fs.mkdirSync('flask/dist',{recursive:true});if(!fs.existsSync('flask/dist/404.html'))fs.writeFileSync('flask/dist/404.html','')" && "${pythonBin}" -m pyset.server_app -c ${TEST_CONFIG_FILE}`,
      cwd: '..',
      url: apiUrl('get_config'),
      reuseExistingServer: false,
      timeout: 15000,
    },
    {
      command: 'npm run dev',
      url: 'http://localhost:3000',
      reuseExistingServer: !process.env.CI,
      timeout: 30000,
    },
  ],
});
