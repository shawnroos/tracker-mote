"""Recreate the CUTS shortlist from local, digest-pinned source downloads."""
from array import array
from hashlib import sha256
import json
import re
from pathlib import Path
import subprocess
import sys
import wave

RATE = 44100


def selections():
    """Expand the editable profiles into a standalone, portable bank manifest."""
    data = json.loads(Path(__file__).with_name('crate.json').read_text(encoding='utf-8'))
    records = []
    for row in data['records']:
        name, ident = row['name'], row['source']
        if not re.fullmatch(r'[A-Za-z0-9 -]{1,20}', name) or not re.fullmatch(r'[a-z0-9-]+', ident):
            raise ValueError(f'Invalid record name or source: {name}, {ident}')
        source = dict(data['sources'][ident], id=ident)
        settings = {**data['hands'][row['hand']], **data['gear'][row['gear']],
                    'Travel': row.pop('travel')}
        records.append(dict(row, source=source, bank=source['bank'], settings=settings))
    if len(records) != 32 or len({r['name'].casefold() for r in records}) != 32:
        raise ValueError('Expected 32 unique patch names')
    return records


def prepare(raw, item):
    source = item['source']
    path = raw/source['id']
    if sha256(path.read_bytes()).hexdigest() != source['sha256']:
        raise ValueError(f'Source changed: {path}')
    start = item['source_frame'] - item['cue']
    end = start + item['frames']
    data = subprocess.check_output([
        'ffmpeg', '-nostdin', '-loglevel', 'error', '-threads', '1', '-i', str(path),
        '-vn', '-t', '120', '-ac', '1', '-ar', str(RATE), '-af', 'highpass=f=42',
        '-f', 's16le', '-'])
    # Leave space for the return stroke even on recordings with no lead-in.
    clip = array('h', [0])*max(0, -start)
    clip.frombytes(data[2*max(0, start):2*end])
    if sys.byteorder != 'little':
        clip.byteswap()
    if len(clip) != item['frames'] or not max(map(abs, clip)):
        raise ValueError(f'Missing audio: {path}')
    gain = 27500/max(map(abs, clip))
    pcm = array('h', (round(x*gain*min(1, i/88, (len(clip)-1-i)/880))
                      for i, x in enumerate(clip)))
    if sys.byteorder != 'little':
        pcm.byteswap()
    return pcm.tobytes()


def build(raw, folder):
    records = selections()
    samples = folder/'System/Synths/Samples/CUTS'
    samples.mkdir(parents=True, exist_ok=True)
    credits = ['CUTS / First pressing', '',
               'Marks are measured in the linked media file, not the full record.',
               'Edits: mono 44.1 kHz, 42 Hz high-pass, crop, lead-in, fades and peak gain.',
               'Citizen DJ Project, Library of Congress. Public-domain status is US-based.',
               'Freesound sources are CC0 HQ MP3 previews, not lossless masters.',
               'The software license does not cover third-party audio.']
    for item in records:
        name, source = item['name'], item['source']
        pcm = prepare(raw, item)
        wav = samples/(name+'.wav')
        with wave.open(str(wav), 'wb') as out:
            out.setparams((1, 2, RATE, 0, 'NONE', ''))
            out.writeframes(pcm)
        item['wav_sha256'] = sha256(wav.read_bytes()).hexdigest()
        credits.extend(['', name + ' / ' + item['bank'], source['name']+' — '+source['by'],
                        source['format'] + ' / mark %.4f s' % (item['source_frame']/RATE),
                        source['page'], source['rights']+' / '+source['licence'], source['url']])
    (folder/'bank.json').write_text(json.dumps(records, indent=2)+'\n', encoding='utf-8')
    (folder/'Credits.txt').write_text('\n'.join(credits)+'\n', encoding='utf-8')
    print(len(records), 'edited WAVs and source credits')


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
