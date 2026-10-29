// Offline compatibility check. Reads model data; never starts the upstream app.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const tf = require(path.join(root, 'work/teammate-model-check/tfjs-4.22.0.cjs'));
const modelDir = path.join(root, 'third_party/teammate-hads/public/models/cnn-lstm');
const reportPath = path.join(root, 'storage/integration/teammate_model_check.json');
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');

async function main() {
  const report = {
    test: 'Offline shipped TFjs model compatibility on generated numeric inputs; not accuracy evaluation',
    checked_at: new Date().toISOString(),
    tfjs_version: tf.version.tfjs,
    status: 'failed',
    live_model_replaced: false,
    external_alerts: 'disabled',
    limitations: 'No camera, MoveNet extraction, labelled video evaluation, training or probability calibration is tested.',
  };
  let model;
  const decoded = [];
  try {
    await tf.setBackend('cpu');
    await tf.ready();
    const jsonBytes = fs.readFileSync(path.join(modelDir, 'model.json'));
    const namesBytes = fs.readFileSync(path.join(modelDir, 'class_names.json'));
    const json = JSON.parse(jsonBytes);
    const names = JSON.parse(namesBytes);
    report.classes = names;
    report.model_json_sha256 = hash(jsonBytes);
    report.class_names_sha256 = hash(namesBytes);
    report.shards = [];
    model = await tf.models.modelFromJSON({modelTopology: json.modelTopology});
    const lookup = new Map();
    const roleOf = name => name.split('/').at(-1);
    for (const group of json.weightsManifest) {
      const bytes = Buffer.concat(group.paths.map(relative => {
        const file = path.resolve(modelDir, relative);
        assert.ok(file.startsWith(modelDir + path.sep), 'Weight path escapes model directory');
        const content = fs.readFileSync(file);
        report.shards.push({path: relative, bytes: content.length, sha256: hash(content)});
        return content;
      }));
      const tensors = tf.io.decodeWeights(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), group.weights);
      for (const spec of group.weights) {
        const tensor = tensors[spec.name];
        decoded.push(tensor);
        assert.ok(Array.from(tensor.dataSync()).every(Number.isFinite), `Nonfinite weights: ${spec.name}`);
        const segments = spec.name.split('/');
        const middle = segments.slice(1, -1);
        for (const name of middle.length ? middle : [segments[0]]) {
          lookup.set(`${name}::${roleOf(spec.name)}`, tensor);
        }
      }
    }
    // Same layer-role ordering used by the upstream positional loader.
    const ordered = [];
    for (const property of ['trainableWeights', 'nonTrainableWeights']) {
      for (const layer of model.layers) {
        for (const weight of layer[property]) {
          const key = `${layer.layer?.name ?? layer.name}::${roleOf(weight.name)}`;
          assert.ok(lookup.has(key), `Missing weight: ${key}`);
          ordered.push(lookup.get(key));
        }
      }
    }
    model.setWeights(ordered);
    report.weight_tensors = ordered.length;
    report.input_shape = model.inputs[0].shape;
    report.output_shape = model.outputs[0].shape;
    assert.deepEqual(report.input_shape, [null, 30, 17, 3]);
    assert.equal(report.output_shape.at(-1), names.length);
    report.generated_input_checks = [];
    const reference = {model_files: {
      'model.json': report.model_json_sha256,
      'class_names.json': report.class_names_sha256,
      'group1-shard1of1.bin': report.shards[0].sha256,
    }, cases: []};
    // Normalized synthetic values exercise the graph; they carry no incident labels.
    for (const [caseName, batchSize] of [['oscillating_single', 1], ['oscillating_pair', 2], ['zero_input', 1]]) {
      const values = new Float32Array(batchSize * 30 * 17 * 3);
      if (caseName !== 'zero_input') {
        for (let i = 0; i < values.length; i++) values[i] = i % 3 === 2 ? 0.9 : Math.sin(i * 0.07);
      }
      const input = tf.tensor(values, [batchSize, 30, 17, 3]);
      const start = performance.now();
      const output = model.predict(input);
      const scores = await output.array();
      for (const row of scores) {
        assert.ok(row.every(value => Number.isFinite(value) && value >= 0 && value <= 1));
        assert.ok(Math.abs(row.reduce((a, b) => a + b, 0) - 1) < 1e-5);
      }
      report.generated_input_checks.push({case: caseName, batch_size: batchSize, output_shape: output.shape, finite_softmax_output: true, inference_ms: performance.now() - start});
      reference.cases.push({name: caseName, shape: input.shape, values: Array.from(values), scores});
      input.dispose();
      output.dispose();
    }
    fs.mkdirSync(path.dirname(reportPath), {recursive: true});
    fs.writeFileSync(path.join(path.dirname(reportPath), 'teammate_tfjs_reference.json'), JSON.stringify(reference));
    report.status = 'passed';
  } catch (error) {
    report.error = String(error.stack ?? error);
    process.exitCode = 1;
  } finally {
    model?.dispose();
    decoded.forEach(tensor => tensor.dispose());
    fs.mkdirSync(path.dirname(reportPath), {recursive: true});
    fs.writeFileSync(reportPath, JSON.stringify(report, null, 2) + '\n');
    console.log(JSON.stringify(report, null, 2));
    console.log(`Report: ${reportPath}`);
  }
}
main().catch(error => {console.error(error); process.exitCode = 1;});
