// Speaks the narration of the promo film with Kokoro-82M (the kokoro-js package), on this machine.
// Nothing is downloaded: package, model and voices are read from a local folder, and remote models are switched off.
// Usage: KOKORO_MODULES=<node_modules folder that holds kokoro-js, with the model in the transformers cache>
//        node voice.mjs <narration.json> <out dir> <voice> [<voice> ...]     writes <out dir>/<voice>_<n>.wav
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';

const CACHE = process.env.KOKORO_MODULES;
if (!CACHE) { console.error('set KOKORO_MODULES to the node_modules folder that holds kokoro-js'); process.exit(1); }
const { env } = await import(`${CACHE}/@huggingface/transformers/dist/transformers.node.mjs`);
env.allowRemoteModels = false;
const { KokoroTTS } = await import(`${CACHE}/kokoro-js/dist/kokoro.js`);

const [narrationPath, outDir, ...voices] = process.argv.slice(2);
const lines = JSON.parse(readFileSync(narrationPath, 'utf8'));
mkdirSync(outDir, { recursive: true });
const tts = await KokoroTTS.from_pretrained('onnx-community/Kokoro-82M-v1.0-ONNX', { dtype: 'q8', device: 'cpu' });
const check = tts._validate_voice.bind(tts);
tts._validate_voice = v => { try { return check(v); } catch { return 'a'; } };   // a voice file of one's own, not in the package's list: read as American English
for (const voice of voices) {
  for (const [i, l] of lines.entries()) {
    const audio = await tts.generate(l.text, { voice, speed: Number(process.env.VOICE_SPEED || 0.95) });   // VOICE_SPEED: 1 = the voice's own pace
    writeFileSync(`${outDir}/${voice}_${i}.wav`, Buffer.from(audio.toWav()));
  }
  console.log(`${voice}: ${lines.length} lines`);
}
console.log('=== Summary === narration spoken');
