// https://nuxt.com/docs/api/configuration/nuxt-config

export default defineNuxtConfig({
  ssr: false,

  // Write the generated static site straight to flask/dist instead of the default
  // .output/public. Nitro only symlinks dist -> output.publicDir when dist doesn't already
  // exist (see @nuxt/nitro-server's symlinkDist()); pointing publicDir at dist itself means
  // `npm run generate`/`npm run build` produce a real, populated flask/dist directly -- no
  // symlink at all, so pyset/server_app.py and every build/packaging path (Dockerfile,
  // generate_distrib_package.sh/.bat) can rely on it being real files without their own
  // workarounds. Scoped to $production only: `nuxt dev`'s startup also clears whatever
  // output.publicDir points at, so applying this unconditionally means simply running
  // `npm run dev` silently wipes an already-generated flask/dist (verified: it does).
  // Dev mode keeps Nitro's default .output/public, which dev's own cleanup already targets
  // harmlessly today.
  $production: {
    nitro: {
      output: {
        publicDir: '{{ rootDir }}/dist'
      }
    }
  },

  // The app calls its API on its own origin (assets/api.js). In production the Python server serves
  // both; in development the Nuxt dev server forwards /api to the backend.
  nitro: {
    devProxy: {
      '/api': { target: 'http://localhost:10000/api', changeOrigin: true },
    },
    // Nuxt 4.7 prerenders a client-only app's shell as both "/" and "/index.html" (its nitro-server
    // adds the latter), and both write dist/index.html at once: now and then the file ends up with
    // a second, partial copy of its tail after </html>, which the browser shows as text under the
    // navbar. One route is enough (tests/build/dist.test.mjs checks the output).
    prerender: {
      ignore: ['/index.html'],
    },
  },

  app: {
    head: {
      title: 'pySET',
      charset: 'utf-8',
      viewport: 'width=device-width, initial-scale=1',
      htmlAttrs: {
        lang: 'en',
        style: 'overflow-y: auto; height: -webkit-fill-available;'
      },
      meta: [
        { name: 'description', content: 'SET! game web app written in VUE 3 and Python 3.' },
        { name: 'author', content: 'Luraminaki' },
        // Read by link previews (Discord embeds and the like).
        { property: 'og:title', content: 'pySET' },
        { property: 'og:type', content: 'website' },
        { property: 'og:description', content: 'SET! game web app written in VUE 3 and Python 3.' }
      ],
      link: [
        { rel: 'icon', type: 'image/x-icon', href: 'favicon.ico' }
      ],
      bodyAttrs: { style: 'overflow-y: auto; min-height: 100vh; min-height: -webkit-fill-available;' }
    }
  },

  modules: ['@bootstrap-vue-next/nuxt', '@pinia/nuxt', '@nuxt/eslint'],
  css: ['bootstrap/dist/css/bootstrap.min.css'],

  components: true
})
