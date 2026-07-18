#!/usr/bin/env node
/* Public-surface extractor for vendure-ecommerce/vendure.
 *
 * Enumerates the exported symbol names reachable from each module's public
 * entrypoint(s) (source-level twins of the package.json main/exports targets),
 * using the TypeScript checker (export * chains resolved). Generated codegen
 * files (*generated*) are excluded per the repo's canonical exclusion list
 * (adapter delta logged in the module map).
 *
 * Usage: NODE_PATH=workdir/tools/node_modules node scripts/vendure_exports.cjs <repo-root> > out.json
 * Entrypoints are resolved relative to <repo-root> (run against the working
 * tree or a git worktree of a release tag for contract-stability diffs).
 */
const path = require('path');
const fs = require('fs');
const ts = require('typescript');

const repo = process.argv[2];
if (!repo) { console.error('usage: vendure_exports.cjs <repo-root>'); process.exit(1); }

const ENTRYPOINTS = {
  core: ['packages/core/src/index.ts'],
  common: 'GLOB:packages/common/src/*.ts', // every file is a sanctioned ./lib/* subpath
  'admin-ui': [
    'packages/admin-ui/src/lib/public_api.ts',
    'packages/admin-ui/src/lib/catalog/src/public_api.ts',
    'packages/admin-ui/src/lib/core/src/public_api.ts',
    'packages/admin-ui/src/lib/customer/src/public_api.ts',
    'packages/admin-ui/src/lib/dashboard/src/public_api.ts',
    'packages/admin-ui/src/lib/login/src/public_api.ts',
    'packages/admin-ui/src/lib/marketing/src/public_api.ts',
    'packages/admin-ui/src/lib/order/src/public_api.ts',
    'packages/admin-ui/src/lib/react/src/public_api.ts',
    'packages/admin-ui/src/lib/settings/src/public_api.ts',
    'packages/admin-ui/src/lib/system/src/public_api.ts',
  ],
  dashboard: [
    'packages/dashboard/src/lib/index.ts',
    'packages/dashboard/plugin/index.ts',
    'packages/dashboard/vite/index.ts',
  ],
  'admin-ui-plugin': ['packages/admin-ui-plugin/index.ts'],
  'asset-server-plugin': ['packages/asset-server-plugin/index.ts'],
  'email-plugin': ['packages/email-plugin/index.ts'],
  'graphiql-plugin': ['packages/graphiql-plugin/src/index.ts'],
  'harden-plugin': ['packages/harden-plugin/index.ts'],
  'job-queue-plugin': [
    'packages/job-queue-plugin/src/index.ts',
    'packages/job-queue-plugin/src/bullmq/index.ts', // documented ./package/bullmq subpath
  ],
  'telemetry-plugin': [
    'packages/telemetry-plugin/src/index.ts',
    'packages/telemetry-plugin/src/instrumentation.ts', // ./preload export
  ],
};

function listCommonFiles(dir) {
  return fs.readdirSync(dir)
    .filter(f => f.endsWith('.ts') && !f.includes('.spec.') && !f.includes('generated') && !f.endsWith('.d.ts'))
    .map(f => path.join(dir, f));
}

const result = {};
for (const [mod, spec] of Object.entries(ENTRYPOINTS)) {
  let entries;
  if (typeof spec === 'string' && spec.startsWith('GLOB:')) {
    entries = listCommonFiles(path.join(repo, path.dirname(spec.slice(5))));
  } else {
    entries = spec.map(p => path.join(repo, p)).filter(p => fs.existsSync(p));
  }
  if (!entries.length) { result[mod] = { entrypoints: 0, exports: [], missing: true }; continue; }
  const program = ts.createProgram(entries, {
    target: ts.ScriptTarget.ES2019,
    module: ts.ModuleKind.CommonJS,
    moduleResolution: ts.ModuleResolutionKind.NodeJs,
    allowJs: false,
    skipLibCheck: true,
    noResolve: false,
    jsx: ts.JsxEmit.ReactJSX,
  });
  const checker = program.getTypeChecker();
  const names = new Set();
  for (const e of entries) {
    const sf = program.getSourceFile(e);
    if (!sf) continue;
    const sym = checker.getSymbolAtLocation(sf);
    if (!sym) continue; // no exports (script file)
    for (const exp of checker.getExportsOfModule(sym)) {
      if (exp.name.includes('generated')) continue;
      names.add(exp.name);
    }
  }
  result[mod] = { entrypoints: entries.length, export_count: names.size,
                  exports: [...names].sort() };
}
console.log(JSON.stringify(result, null, 1));
