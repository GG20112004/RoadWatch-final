// Independently execute the original TFjs graph on cached real numeric pose windows.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const tf = require(path.join(root, 'work/teammate-model-check/tfjs-4.22.0.cjs'));
const modelDir = path.join(root, 'third_party/teammate-hads/public/models/cnn-lstm');
const hash = data => crypto.createHash('sha256').update(data).digest('hex');

function normalize(sequence) {
  // Same hip/shoulder operation as the upstream browser classifier.
  return sequence.map(frame => {
    const cx = (frame[11][0]+frame[12][0])/2;
    const cy = (frame[11][1]+frame[12][1])/2;
    const shoulder = Math.hypot(frame[5][0]-frame[6][0], frame[5][1]-frame[6][1]);
    const torso = Math.hypot(frame[5][0]-frame[11][0], frame[5][1]-frame[11][1]);
    const scale = Math.max(shoulder > 1e-4 ? shoulder : torso, 1e-4);
    return frame.map(([x,y,score]) => [(x-cx)/scale, (y-cy)/scale, score]);
  });
}

async function main() {
  const inputPath = path.resolve(process.argv[2]);
  const outputPath = path.resolve(process.argv[3]);
  assert.ok(inputPath.startsWith(root+path.sep) && outputPath.startsWith(root+path.sep));
  const bytes = fs.readFileSync(inputPath);
  const input = JSON.parse(bytes);
  for (const [name,digest] of Object.entries(input.model_files)) {
    assert.ok(name === path.basename(name));
    assert.equal(hash(fs.readFileSync(path.join(modelDir,name))), digest);
  }
  const spec = JSON.parse(fs.readFileSync(path.join(modelDir,'model.json')));
  assert.deepEqual(JSON.parse(fs.readFileSync(path.join(modelDir,'class_names.json'))), ['normal','fighting','fall']);
  await tf.setBackend('cpu');
  await tf.ready();
  const model = await tf.models.modelFromJSON({modelTopology: spec.modelTopology});
  const tensors = [];
  try {
    const lookup = new Map();
    const role = name => name.split('/').at(-1);
    for (const group of spec.weightsManifest) {
      const raw = Buffer.concat(group.paths.map(name => {
        assert.ok(name === path.basename(name));
        return fs.readFileSync(path.join(modelDir,name));
      }));
      const weights = tf.io.decodeWeights(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength), group.weights);
      for (const item of group.weights) {
        tensors.push(weights[item.name]);
        const pieces = item.name.split('/');
        const middle = pieces.slice(1,-1);
        for (const name of middle.length ? middle : [pieces[0]]) lookup.set(`${name}::${role(item.name)}`,weights[item.name]);
      }
    }
    const ordered = [];
    for (const property of ['trainableWeights','nonTrainableWeights']) {
      for (const layer of model.layers) {
        for (const weight of layer[property]) {
          const key = `${layer.layer?.name ?? layer.name}::${role(weight.name)}`;
          assert.ok(lookup.has(key), `Missing weight: ${key}`);
          ordered.push(lookup.get(key));
        }
      }
    }
    model.setWeights(ordered);
    assert.deepEqual(model.inputs[0].shape,[null,30,17,3]);
    assert.ok(input.cases.length > 0 && input.cases.length <= 12);
    const cases = [];
    for (const item of input.cases) {
      assert.equal(item.raw_poses.length,30);
      assert.ok(item.raw_poses.every(frame => frame.length === 17 && frame.every(point => point.length === 3 && point.every(Number.isFinite))));
      const normalized = normalize(item.raw_poses);
      const tensor = tf.tensor([normalized],[1,30,17,3]);
      const prediction = model.predict(tensor);
      cases.push({name:item.name, normalized:await tensor.array(), scores:await prediction.array()});
      tensor.dispose();
      prediction.dispose();
    }
    fs.writeFileSync(outputPath,JSON.stringify({input_sha256:hash(bytes),tfjs_version:tf.version.tfjs,cases}));
    console.log(`Original TFjs graph checked ${cases.length} real pose windows.`);
  } finally {
    model.dispose();
    tensors.forEach(tensor => tensor.dispose());
  }
}
main().catch(error => {console.error(error);process.exitCode=1;});
