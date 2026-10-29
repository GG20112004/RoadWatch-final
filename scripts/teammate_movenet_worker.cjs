// Local numeric protocol; image pixels stay in memory and are never saved.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const readline = require('node:readline');
const root = path.resolve(__dirname, '..');
const hash = data => crypto.createHash('sha256').update(data).digest('hex');
console.log = (...args) => console.error(...args);
const tf = require(path.join(root, 'work/teammate-model-check/tfjs-4.22.0.cjs'));
const write = value => process.stdout.write(JSON.stringify(value) + '\n');

async function main() {
  await tf.setBackend('cpu');
  const directory = path.join(root, 'artifacts/models/teammate_movenet');
  const source = JSON.parse(fs.readFileSync(path.join(directory, 'source.json')));
  for (const [name, expected] of Object.entries(source.files)) {
    if (path.basename(name) !== name || hash(fs.readFileSync(path.join(directory, name))) !== expected) {
      throw new Error('MoveNet fingerprint mismatch');
    }
  }
  const json = JSON.parse(fs.readFileSync(path.join(directory, 'model.json')));
  const specs = json.weightsManifest.flatMap(group => group.weights);
  const bytes = Buffer.concat(json.weightsManifest.flatMap(group => group.paths.map(name => fs.readFileSync(path.join(directory, name)))));
  const model = await tf.loadGraphModel(tf.io.fromMemory({modelTopology: json.modelTopology, weightSpecs: specs,
    weightData: bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength)}));
  async function infer(request) {
    const {width, height} = request;
    if (!Number.isInteger(width) || !Number.isInteger(height) || width < 1 || height < 1 || width * height > 3840 * 2160) throw new Error('Invalid frame dimensions');
    const pixels = Buffer.from(request.rgb, 'base64');
    if (pixels.length !== width * height * 3) throw new Error('Invalid RGB payload');
    // Match training's centered square resize_with_pad, including half-pixel sampling.
    const scale = Math.min(256 / width, 256 / height);
    const resizedWidth = Math.floor(width * scale), resizedHeight = Math.floor(height * scale);
    const left = Math.floor((256 - resizedWidth) / 2), top = Math.floor((256 - resizedHeight) / 2);
    const input = tf.tidy(() => {
      const rgb = tf.tensor3d(new Uint8Array(pixels), [height, width, 3], 'int32');
      const resized = tf.image.resizeBilinear(rgb, [resizedHeight, resizedWidth], false, true);
      return tf.pad(resized, [[top, 256 - resizedHeight - top], [left, 256 - resizedWidth - left], [0, 0]]).toInt().expandDims(0);
    });
    const started = performance.now();
    let output;
    try {
      output = await model.executeAsync(input);
      if (Array.isArray(output) || output.shape.join(',') !== '1,6,56') throw new Error('Unexpected MoveNet output');
      return {people: (await output.array())[0], inference_ms: performance.now() - started,
        transform: {left, top, resized_width: resizedWidth, resized_height: resizedHeight}};
    } finally { input.dispose(); output?.dispose(); }
  }
  if (process.argv.includes('--check')) {
    const result = await infer({width: 320, height: 180, rgb: Buffer.alloc(320 * 180 * 3).toString('base64')});
    write({test: 'Official MoveNet generated-pixel compatibility; not detection accuracy', ...result});
    model.dispose();
    return;
  }
  write({ready: true});
  const lines = readline.createInterface({input: process.stdin});
  for await (const line of lines) {
    try { write(await infer(JSON.parse(line))); }
    catch { write({error: 'MoveNet inference failed'}); }
  }
  model.dispose();
}
main().catch(error => {console.error(error.message); process.exitCode = 1;});
