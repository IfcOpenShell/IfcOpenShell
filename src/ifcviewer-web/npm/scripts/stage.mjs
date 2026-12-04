// This file was generated with the assistance of an AI coding tool.
//
// Copies a finished ifcviewer-web build into dist/ for the npm package.
//
// IfcViewerWeb.js (the Emscripten glue) requests IfcViewerWeb.wasm from its own
// URL directory, so the two are kept side by side. ifcviewer.js is the plain
// script that wraps the module into the IfcViewer API. dist/build.json records
// the commit and the .ifcview format version that the wasm reads, because a
// .ifcview baked at a different format version is refused.
//
// The build directory defaults to build-web at the repository root, the
// directory used in src/ifcviewer-web/CMakeLists.txt. Set IFCVIEWER_WEB_DIR to
// use another one.

import { copyFileSync, existsSync, mkdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const PACKAGE_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const REPO_ROOT = resolve(PACKAGE_ROOT, '..', '..', '..');
const BUILD_DIR = resolve(process.env.IFCVIEWER_WEB_DIR || join(REPO_ROOT, 'build-web'));
const DIST = join(PACKAGE_ROOT, 'dist');

const SOURCES = {
  'IfcViewerWeb.js': join(BUILD_DIR, 'IfcViewerWeb.js'),
  'IfcViewerWeb.wasm': join(BUILD_DIR, 'IfcViewerWeb.wasm'),
  'ifcviewer.js': join(REPO_ROOT, 'src', 'ifcviewer-web', 'web', 'ifcviewer.js'),
};
const LICENSES = ['COPYING', 'COPYING.LESSER'];

function requireFile(path) {
  if (!existsSync(path) || statSync(path).size === 0) {
    throw new Error(`Missing or empty file: ${path}. Build src/ifcviewer-web first, or set IFCVIEWER_WEB_DIR.`);
  }
}

function formatVersion() {
  const header = readFileSync(join(REPO_ROOT, 'src', 'ifcviewer', 'IfcViewFormat.h'), 'utf8');
  const match = header.match(/IFCVIEW_VERSION\s*=\s*(\d+)/);
  if (!match) {
    throw new Error('IFCVIEW_VERSION not found in src/ifcviewer/IfcViewFormat.h');
  }
  return Number(match[1]);
}

function commit() {
  if (process.env.GITHUB_SHA) {
    return process.env.GITHUB_SHA;
  }
  try {
    return execFileSync('git', ['rev-parse', 'HEAD'], { cwd: REPO_ROOT, encoding: 'utf8' }).trim();
  } catch {
    return '';
  }
}

for (const path of [...Object.values(SOURCES), ...LICENSES.map((name) => join(REPO_ROOT, name))]) {
  requireFile(path);
}

rmSync(DIST, { recursive: true, force: true });
mkdirSync(DIST, { recursive: true });
for (const [name, path] of Object.entries(SOURCES)) {
  copyFileSync(path, join(DIST, name));
}
for (const name of LICENSES) {
  copyFileSync(join(REPO_ROOT, name), join(PACKAGE_ROOT, name));
}

const { name, version } = JSON.parse(readFileSync(join(PACKAGE_ROOT, 'package.json'), 'utf8'));
const build = { package: name, version, commit: commit(), ifcviewFormatVersion: formatVersion() };
writeFileSync(join(DIST, 'build.json'), JSON.stringify(build, null, 2) + '\n');

console.log(`Staged ${name}@${version} from ${BUILD_DIR}`);
console.log(`ifcviewFormatVersion=${build.ifcviewFormatVersion} wasm=${statSync(join(DIST, 'IfcViewerWeb.wasm')).size} bytes`);
