// Patches smartbed-mqtt 1.1.22 at pod start. Runs in an initContainer, writing changed
// copies to /patched, which the main container mounts over the originals.
// Every edit must match exactly once, or the pod fails here instead of running unpatched.
const fs = require('fs');

const patches = {
  // Tempur's cloud answers 503 to the old app version.
  // https://github.com/richardhopton/smartbed-mqtt/pull/81
  'Sleeptracker/requests/shared/defaultPayload.js': [
    ["clientVersion: '1.9.47'", "clientVersion: '1.11.5'"],
  ],
  // Upstream only re-sends discovery when Home Assistant restarts. Availability and state
  // are not retained and are sent only on change, so every entity would stay unavailable.
  // The extra 5s lets Home Assistant subscribe to the topics it has just discovered.
  'HomeAssistant/base/Entity.js': [
    [
      'setTimeout(() => this.publishDiscovery(), (0, seconds_1.seconds)(15));',
      `setTimeout(() => {
                    this.publishDiscovery();
                    setTimeout(() => {
                        if (this.state !== undefined && this.sendState) this.sendState();
                        if (this.availability) this.sendAvailability(this.availability);
                    }, (0, seconds_1.seconds)(5));
                }, (0, seconds_1.seconds)(15));`,
    ],
    ['sendAvailability(availability) {', 'sendAvailability(availability) {\n        this.availability = availability;'],
  ],
  // Upstream logs a failed first login or lookup and then idles forever. Throwing exits the
  // process, so the kubelet retries with backoff and the failure is visible.
  'Sleeptracker/sleeptracker.js': [
    [
      "return (0, logger_1.logError)('[Sleeptracker] Could not load devices');",
      "throw new Error('[Sleeptracker] Could not load devices');",
    ],
    [
      "(0, logger_1.logError)('[Sleeptracker] Could not load helloData');",
      "throw new Error('[Sleeptracker] Could not load helloData');",
    ],
    // Upstream only polls on a timer (every 5 minutes here), so a move could start and end
    // without Home Assistant seeing it. Re-check after each command instead: soon, and again
    // at 40s because a preset can take that long. A new command restarts the sequence.
    [
      'setInterval(refreshDeviceData,',
      `let followUps = [];
    process.on('bedCommand', () => {
        followUps.forEach(clearTimeout);
        followUps = [3, 10, 20, 40].map((s) => setTimeout(refreshDeviceData, s * 1000));
    });
    setInterval(refreshDeviceData,`,
    ],
  ],
  'Sleeptracker/requests/sendAdjustableBaseCommand.js': [
    [
      'return body.snapshots || [];',
      `if (bedControlCommand !== Commands_1.Commands.Status) process.emit('bedCommand');
        return body.snapshots || [];`,
    ],
  ],
};

for (const [file, edits] of Object.entries(patches)) {
  let source = fs.readFileSync(`/smartbed-mqtt/${file}`, 'utf8');
  for (const [from, to] of edits) {
    const found = source.split(from).length - 1;
    if (found !== 1) throw new Error(`${file}: expected 1 match, found ${found}: ${from}`);
    source = source.replace(from, () => to);
  }
  fs.writeFileSync(`/patched/${file.split('/').pop()}`, source);
  console.log(`patched ${file}`);
}
