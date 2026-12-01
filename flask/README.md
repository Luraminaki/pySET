# pySET frontend

The pySET WebUI: [Nuxt 4](https://nuxt.com/docs/getting-started/introduction), Vue 3, Pinia and
bootstrap-vue-next, built as a static site (`ssr: false`) that the Python server serves from
`flask/dist`. It needs Node.js 24 or 26 (see `engines` in `package.json`) and uses npm, with the
dependency versions pinned in `package-lock.json`.

The full setup (prerequisites, backend, running, tests) lives in [INSTALL.md](../INSTALL.md).

## Commands

Run from this directory (`flask/`):

| Command                    | What it does                                                            |
|----------------------------|-------------------------------------------------------------------------|
| `npm ci`                   | Installs the dependencies, exactly as pinned in `package-lock.json`     |
| `npm run generate`         | Builds the static site into `flask/dist`, which the server serves        |
| `npm run dev`              | Nuxt dev server on `http://localhost:3000`, proxying `/api` to the backend on `:10000` |
| `npm run lint`             | ESLint with Nuxt's recommended rules (`npm run lint:fix` fixes what it can) |
| `npm run test:unit`        | `node --test` unit tests of the plain modules and the card drawing (`tests/unit/`) |
| `npm run test:dist`        | Checks the pages `npm run generate` wrote to `flask/dist` (`tests/build/`) |
| `npm run test:e2e`         | Playwright end-to-end tests (starts the dev server and the backend)     |
| `npm run test:e2e:ui`      | Same, in Playwright's interactive UI mode                               |
| `npm run test:e2e:report`  | Reopens the HTML report of the last run                                 |
