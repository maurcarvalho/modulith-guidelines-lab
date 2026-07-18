/* strapi/strapi -- dependency-cruiser config (Phase 3 graph extraction)
 * URL: https://github.com/strapi/strapi.git
 * SHA: 878314aff3a80bfd0671ab10875193bf4def82ca
 * Clone date: 2026-07-17
 * Run from workdir/strapi (see data/raw/strapi/commands.sh).
 * Exclusions mirror the canonical list in data/module-maps/strapi.json.
 * Cross-workspace imports (@strapi/*) are left unresolved here on purpose
 * (no node_modules install); scripts/strapi_graph.py resolves them against
 * each package's manifest name + exports/source map.
 */
module.exports = {
  options: {
    doNotFollow: { path: 'node_modules' },
    exclude: {
      path: [
        'node_modules',
        '\\.yarn',
        '(^|/)dist/',
        '(^|/)build/',
        '(^|/)coverage/',
        '__tests__',
        '__mocks__',
        '(^|/)tests?/',
        '(^|/)e2e/',
        '\\.test\\.',
        '\\.spec\\.',
        '(^|/)fixtures/',
        '\\.d\\.ts$',
        '^packages/admin-test-utils',
        '^packages/utils/api-tests',
        '^packages/utils/eslint-config-custom',
        '^packages/utils/tsconfig',
        '^packages/utils/vitest-config'
      ]
    },
    tsPreCompilationDeps: true,
    moduleSystems: ['es6', 'cjs', 'tsd'],
    progress: { type: 'none' }
  }
};
