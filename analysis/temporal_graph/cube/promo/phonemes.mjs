// Prints how the speech model's pronunciation step (the "phonemizer" library, espeak rules) reads the words I cannot listen to.
// kokoro-js splits a year before this step: 2026 becomes "20 26", 2100 becomes "21 hundred"; the list below uses that form.
// Usage: KOKORO_MODULES=<node_modules folder that holds kokoro-js> node phonemes.mjs <language: en-us | en>
const K = process.env.KOKORO_MODULES;
const { phonemize } = await import(`${K}/phonemizer/dist/phonemizer.js`);
const lang = process.argv[2] || 'en-us';
for (const t of ['Ceres', 'L one', 'from 20 26 to 21 hundred', 'until 20 77', 'the Moon', 'Mars', 'launch windows', 'four and a half years', 'cargo', 'refuels', 'forty places', 'Mercury out to Pluto', 'planets, moons and asteroids', 'fifteen hundred and sixty routes', 'billions of computed flights'])
  console.log(t.padEnd(24), (await phonemize(t, lang)).join(' '));
console.log('=== Summary === pronunciation listed for', lang);
