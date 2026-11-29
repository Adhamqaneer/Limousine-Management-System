/* Check browser script syntax without npm dependencies. */
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const browserDirectory = path.resolve(
  __dirname,
  '../src/limousine/presentation/web/static/web',
);
const scripts = fs.readdirSync(browserDirectory).filter((name) => name.endsWith('.js')).sort();

for (const name of scripts) {
  const script = path.join(
    browserDirectory,
    name,
  );
  const result = spawnSync(
    process.execPath,
    ['--check', script],
    { stdio: 'inherit' },
  );
  if (result.error || result.status !== 0) {
    process.exitCode = 1;
  }
}

console.log(`${scripts.length} browser scripts checked.`);
