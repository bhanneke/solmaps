"""Writes the narration as plain text, one paragraph per shot, for reading and for the phrase check."""
import json, pathlib, sys
lines = json.load(open(pathlib.Path(__file__).with_name('narration.json')))
pathlib.Path(sys.argv[1]).write_text('\n\n'.join(l['text'] for l in lines) + '\n')
print('=== Summary ===', sum(len(l['text'].split()) for l in lines), 'words')
