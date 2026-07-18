'use strict';
/*
 * Measurement config for the ACTUAL module graph of TryGhost/Ghost
 * (https://github.com/TryGhost/Ghost.git, SHA 6e15b9d5bcceffcfef78e488f30692ce370ba928,
 * clone 2026-07-17). No rules: raw resolved graph only. Differences from the
 * repo's own .dependency-cruiser.cjs: node_modules is doNotFollow'd but NOT
 * excluded, so a cross-package import resolves to the importer's
 * node_modules/@tryghost/<pkg> symlink path (pnpm isolated layout): the edge is
 * kept and mapped back to the workspace package by name. Test/story/build dirs
 * are excluded per the frozen module-map exclusion list. The 'source' export
 * condition mirrors the kg-* packages' dual-resolution entrypoints.
 * Run from the repo root (workdir/ghost):
 *   node_modules/.bin/depcruise ghost apps koenig packages \
 *     --config ../../data/raw/ghost/depcruise-graph.cjs --output-type json
 */
module.exports = {
    options: {
        doNotFollow: {path: 'node_modules'},
        exclude: {
            path: '(^|/)(coverage|coverage-next|test|tests|__tests__|__mocks__|mocks|fixtures|built|dist|build|umd|es|types)/|\\.(test|spec|stories)\\.[cm]?[jt]sx?$'
        },
        tsPreCompilationDeps: true,
        enhancedResolveOptions: {
            exportsFields: ['exports'],
            conditionNames: ['source', 'import', 'require', 'node', 'default'],
            mainFields: ['main', 'module']
        }
    }
};
