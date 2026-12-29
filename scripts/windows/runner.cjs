'use strict';
// Runs the official n8n CLI in this process. On Windows the manager requests
// a shutdown with a file, not an unsupported external POSIX signal.
// If the CLI never registers its normal shutdown handler, leave it running
// and report a timeout rather than force-kill an active database.
const fs = require('node:fs');
const { pathToFileURL } = require('node:url');
const [cli, stopFile] = process.argv.slice(2);
if (!cli || !stopFile) throw new Error('Missing CLI or stop marker');
if (fs.existsSync(stopFile)) {
  console.log('Stop marker exists; refusing to start.');
  process.exit(0);
}
process.argv = [process.execPath, cli, 'start'];
let requested = false;
const poll = setInterval(() => {
  if (!requested && fs.existsSync(stopFile)) {
    if (process.listenerCount('SIGTERM') > 0) {
      requested = true;
      console.log('Manager requested normal n8n shutdown.');
      process.emit('SIGTERM', 'SIGTERM');
    }
  }
}, 750);
poll.unref();
import(pathToFileURL(cli).href).catch(error => {
  console.error(error);
  process.exitCode = 1;
});
