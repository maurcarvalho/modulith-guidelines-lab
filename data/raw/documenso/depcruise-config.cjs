/* dependency-cruiser config: documenso/documenso
 * Clone URL: https://github.com/documenso/documenso.git
 * Pinned SHA: 40472bc26c1a78f4c77507e967253a0b2a68d3e7
 * Clone date: 2026-07-17
 * Run from workdir/documenso (see data/raw/documenso/commands.sh).
 * Internal @documenso/* resolution relies on the workspace symlink farm
 * (node_modules/@documenso/<pkg> -> packages|apps/<pkg>), replicating npm
 * workspaces hoisting without a full `npm ci`. dependency-cruiser resolves
 * symlinks to real paths, so resolved targets appear as packages/... paths.
 * Exclusions mirror the canonical list in data/module-maps/documenso.json
 * (tests, stories, translations, prisma migrations/seed).
 */
module.exports = {
  options: {
    doNotFollow: { path: 'node_modules' },
    exclude: {
      path: '(\\.test\\.tsx?$|\\.spec\\.tsx?$|\\.stories\\.tsx?$|packages/lib/translations/|packages/prisma/migrations/|packages/prisma/seed/)',
    },
    tsPreCompilationDeps: true,
    enhancedResolveOptions: {
      exportsFields: ['exports'],
      conditionNames: ['import', 'require', 'node', 'default', 'types'],
      mainFields: ['main', 'types'],
      extensions: ['.ts', '.tsx', '.d.ts', '.js', '.jsx', '.json'],
    },
  },
};
