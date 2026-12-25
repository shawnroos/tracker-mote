"""Four playable modulation studies. M3 is a native macro, not an internal pattern."""
from dataclasses import dataclass
from math import isfinite

import bank
from themes import pair
from touch import Gesture


@dataclass(frozen=True)
class Study:
    name: str
    key: int
    description: str
    settings: dict
    gesture: Gesture
    slots: tuple
    macro: dict


STUDIES = [
    Study('55 Panic', 45, 'A slow pulse accelerates into a frantic buzz. Smooth pulls B out of tune behind the attack.',
        pair(('Shapes', .28, 'warp', .09, .08), ('Chrome', .37, 'fm', .12, .51, 7),
             'tz', .054, -.041, .25, 'ring', .16, (.008, .32, .78, .15, .38),
             **{'A Cut': .67, 'Delay': 19, 'Smooth Hz': 3.25}),
        Gesture('Panic', (3, 330, 0, 48, {'A Scan': .27}), (153, 391, .08, -154, {'B Scan': .25}),
                ('sine', .3, {'A Shape': .12}), ('tri', 1.35, {'A Cut': .1}),
                {'E1 > A Scan': .26}, motion=1),
        (('L2','L1 Rate',0), ('L1','B to A',.22), ('Smooth','B Tune',0), ('E1','A Edge',0),
         ('L1','Amp',.59), ('E2','Depth 2',.36), ('VxE1','L2 Level',.83), ('L1','L2 Rate',.19)),
        {'L1 Hz':46.7, 'R1 Depth':.85, 'Feedback':.78, 'R3 Depth':.5, 'R4 Depth':1}),
    Study('56 Sump', 38, 'A hollow low note drains into a moving feedback tap. The two filter stages push against one another.',
        pair(('Hollow', .15, 'warp', .087, .044), ('Throat', .35, 'pulse', .12, .093, 12),
             'phase', .014, -.041, .24, 'diff', .22, (.006, .25, .76, .18, .39),
             **{'Delay': 26, 'A Cut': .56, 'A Filter': 5, 'B Filter': 1, 'B Cut': .71, 'Smooth Hz': 2.5}),
        Gesture('Sump', (2, 92, 0, 23, {'Pitch': .056}), (281, 352, .24, -127, {'A Scan': .21}),
                ('tri', '1/4', {'A Cut': .11}), ('sine', 1.3, {'Balance': .07}), {'E1 > B to A': .1}),
        (('E2','Feedback',.03), ('L1','Delay',.31), ('L2','A Res',.05), ('E2','A Drive',.16),
         ('L1','B Res',-.29), ('Smooth','B Drive',.23), ('L2','Depth 1',.02), ('E1','L2 Rate',.52)),
        {'R1 Depth':.51, 'R3 Depth':.77, 'R4 Depth':.75, 'R7 Depth':.65, 'B to A':.25}),
    Study('57 Side Pull', 57, 'Two strings peel apart in opposite directions. A slow random curve bends one farther each time.',
        pair(('Bow', .08, 'warp', .02, .037), ('Hammer', .12, 'fm', .081, .46, .08),
             'scan', .06, -.11, .5, 'splice', .14, (.042, .21, .8, .19, .46),
             **{'A Pan': -.83, 'B Pan': .84, 'A Cut': .76, 'Smooth Hz': .86, 'Smooth Trig': 0, 'Legato': 1}),
        Gesture('Side Pull', (7, 132, 0, 36, {'A Scan': .11}), (628, 385, .21, -133, {'B Scan': .23}),
                ('sine', 1.51, {'Balance': .11}), ('tri', '1/8T', {'A Edge': .07}), {'E1 > A Edge': .15}),
        (('L1','A Tune',.01), ('L1','B Tune',-.01), ('Smooth','Depth 1',.008), ('L2','L1 Level',.33),
         ('E2','L1 Rate',.08), ('Smooth','A Scan',.25), ('Rand','B Scan',.09), ('Velocity','A Drive',.24)),
        {'R1 Depth':.31, 'R2 Depth':-.46, 'R3 Depth':.27, 'R5 Depth':.31, 'Smooth Hz':5.5}),
    Study('58 Shiver', 62, 'A clocked gate breaks into uneven bursts as the two LFOs bend each other’s speed.',
        pair(('Rotor', .16, 'pulse', .28, .024), ('Air', .2, 'warp', .06, .09, 12.06),
             'xfm', .018, -.009, .21, 'fold', .34, (.004, .36, .78, .13, .42),
             **{'A Cut': .77, 'Smooth Hz': 5}),
        Gesture('Shiver', (12, 710, 0, 28, {'B Scan': .2}), (44, 178, .18, -82, {'A Scan': .21}),
                ('square', '1/8', {'B Shape': .13}), ('saw', '1/8T', {'A Cut': .09}),
                {'E1 > A Edge': .15}, motion=1),
        (('L1','Amp',.39), ('L2','L1 Rate',0), ('L1','L2 Rate',0), ('Smooth','Depth 2',0),
         ('E1','Depth 3',.11), ('L2','A Shape',.12), ('L1','Depth 6',-.21), ('VxE2','B to A',.11)),
        {'R1 Depth':.61, 'R2 Depth':.44, 'R3 Depth':-.38, 'R4 Depth':.37, 'R6 Depth':.51}),
]


def encode(m, schema, study):
    # Resolve by the actual packed menu labels, so menu changes cannot silently reroute a patch.
    def menu(field):
        return {label:i for i,label in enumerate(schema['menus'][field])}
    sources, destinations=menu('Source'), menu('Dest')
    settings=study.settings.copy()
    assert len(study.slots)==8
    for i,(src,dest,depth) in enumerate(study.slots,1):
        settings[f'R{i} Source']=sources[src]
        settings[f'R{i} Dest']=destinations[dest]
        settings[f'R{i} Depth']=depth
    macros=[dict(mac,name=study.name[3:]) if mac['index']==2 else mac for mac in schema['macros']]
    return bank.patch(m,dict(schema,macros=macros),settings,study.macro,study.gesture)


def check(m, voice, schema):
    files={}
    m.set_tempo(120)
    for study in STUDIES:
        data,values=encode(m,schema,study)
        macros=bank.decode_patch(data)[0]['macros']
        assert macros[2]['name']==study.name[3:]
        def play(steps):
            bank.load(m,[voice],values)
            bank.perform(m,voice,values,macros,100)
            m.note_on(voice,study.key,100)
            chunks=[]
            for step in steps:
                bank.perform(m,voice,values,macros,100,rift=step)
                block=[sample for _ in range(10) for channel in m.render(voice) for sample in channel]
                assert all(isfinite(x) and abs(x)<1 for x in block)
                chunks.append(block)
            m.note_off(voice,study.key)
            return chunks
        dry=play([0]*8)
        live=play([0,.1,.25,.8,1,.4,.05,0])
        assert dry[0]==live[0] and max(abs(a-b) for a,b in zip(dry[4],live[4]))>.01,study.name
        held=play([0,.1,.25,.8,1,.4,.05,.05])
        assert live[:-1]==held[:-1] and live[-1]!=held[-1],study.name
        files[f'System/Synths/Patches/RIFT/{study.name}.patch']=data
        print('PASS held-note M3 changes:',study.name,flush=True)
    return files
