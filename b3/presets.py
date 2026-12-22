"""Factory voicings. Use real console order for the nine drawbar positions."""
from dataclasses import dataclass, replace

from patch_codec import new_message, default_sequencer

ENGINE = 'System/Synths/B3K.psyn'
PATCHES = 'System/Synths/Patches/B3K/'
PATHS = ('Soul','Classic','Air','Dub','Rock','Bass')


@dataclass(frozen=True)
class Sound:
    bars: str
    scanner: str
    cab: str
    drive: float
    volume: float
    perc: str = 'Off'
    click: float = .46
    leak: float = .25
    width: float = .68
    distance: float = .38
    balance: float = .5
    inertia: float = .5
    expression: float = 1.
    tone: float = .5
    reflections: float = .5
    bloom_ms: float = 0
    release_ms: float = 0
    # Wow, flutter, wear. None retains the original M6 Leak assignment.
    tape: tuple[float, float, float] | None = None
    path: str = 'Soul'
    settings: tuple[tuple[str, float | str], ...] = ()
    routing: tuple[tuple[str, str, float], ...] = ()


BANK = {
    'Jazz Trio': Sound('888000000','C3','Slow',.14,.79,'3 Soft Fast'),
    'Bare Eight': Sound('008000000','Off','Direct',0,1.,path='Classic'),
    'Blue Room': Sound('838000000','C1','Slow',.08,.89,'2 Soft Slow',.35,.33,.48,.67,tone=.34,reflections=.68,path='Classic'),
    'Brushwork': Sound('808000000','C2','Slow',.12,.85,'3 Soft Fast',.65,.19,.58),
    'Glass Answer': Sound('008400000','V1','Stop',.03,.97,'2 Normal Slow',.42,path='Air'),
    'Gospel Swell': Sound('888800008','C3','Slow',.22,.68,width=.82,expression=.76),
    'Hot Gospel': Sound('888868668','C3','Fast',.36,.61,click=.58,width=.84,distance=.24,path='Rock'),
    'Sunday Air': Sound('008600004','C2','Slow',.05,.92,click=.27,width=.87,distance=.82,path='Air'),
    'Deep Velvet': Sound('808400000','V2','Slow',.18,.85,click=.26,balance=.31,path='Dub'),
    'Rock Chord': Sound('888888888','Off','Fast',.69,.66,click=.61,width=.76,distance=.17,tone=.65,reflections=.26,path='Rock'),
    'Clipped Lead': Sound('888000008','C1','Fast',.54,.72,click=.71,inertia=.22),
    'Cabinet Brake': Sound('888800000','Off','Stop',.37,.75,click=.5,leak=.48,path='Classic'),
    'Fuzz Swell': Sound('868600046','V3','Fast',.9,.79,click=.38,expression=.73,path='Rock'),
    'Quiet Chapel': Sound('006543210','C1','Slow',.025,.94,click=.14,leak=.14,distance=.86,tone=.32,reflections=.82,path='Air'),
    'Bass Walk': Sound('808000000','Off','Direct',.12,.86,click=.38,leak=.11,path='Bass'),
    'Night Train': Sound('888000000','Off','Slow',.26,.8,'3 Normal Fast',.66,.32,.57,.26,path='Dub'),
    'Still': Sound('508400002','Off','Direct',.07,.84,click=.17,leak=.09,tone=.43,
                   tape=(0,0,0),path='Air'),
    'Tide': Sound('508500003','C1','Slow',.12,.78,click=.08,leak=.16,width=.79,
                  distance=.78,balance=.39,tone=.38,bloom_ms=850,release_ms=2400,
                  tape=(.30,.275,.18),path='Air'),
    'Cut': Sound('718530000','Off','Stop',.25,.75,'3 Soft Fast',.51,.16,.56,.39,
                 tone=.46,release_ms=42,tape=(.09,.0875,.26),path='Dub'),
    'Roots': Sound('805000000','Off','Direct',.07,.95,click=.09,leak=.04,tone=.16,
                   bloom_ms=9,release_ms=90,tape=(0,0,.08),path='Bass'),
}


# These six variations use the modulation matrix in the same factory bank.
EXPERIMENTS = {
    'Prism': replace(BANK['Sunday Air'], bars='008000000', volume=.74,
        settings=(('LFO 1 Rate','2 bars'),('Bar Morph',.5),('Drift Rate','1 Hz')),
        routing=(('LFO 1','Drawbars',.5),('Smooth Random','Width',-.6))),
    'Chopper': replace(BANK['Cut'], expression=.56, volume=.86,
        settings=(('LFO 1 Rate','1/8'),('LFO 1 Shape','Square'),
                  ('LFO 2 Rate','1/4 dot'),('LFO 2 Shape','Fall'),('Bar Morph',.46)),
        routing=(('LFO 1','Expression',.43),('LFO 2','Drawbars',.42),
                 ('LFO 2','Drive',.24))),
    'Frayed': replace(BANK['Still'], bars='808400003', release_ms=230,
        settings=(('Drift Rate','0.5 Hz'),('LFO 2 Rate','0.25 Hz')),
        routing=(('Smooth Random','Tape Age',.96),('LFO 2','Tone',.34),
                 ('Chord Random','Drawbars',.58))),
    'Loose Hands': replace(BANK['Night Train'], click=.22, volume=.72,
        routing=(('Chord Random','Humanize',1.),('Note Random','Key Click',.72),
                 ('Velocity','Drawbars',.37),('Chord Random','Drive',.38))),
    'Ember': replace(BANK['Roots'], bars='808000000', path='Classic', volume=.73,
        settings=(('Mod Attack',8),('Mod Decay',780)),
        routing=(('Envelope','Drive',.9),('Envelope','Drawbars',.93),
                 ('Envelope','Tone',.62),('Pressure','Drawbars',.76))),
    'Undertow': replace(BANK['Blue Room'], volume=.68, expression=.71, release_ms=410,
        settings=(('LFO 1 Rate','1 bar'),('LFO 2 Rate','1/8 dot'),
                  ('Drift Rate','0.5 Hz'),('Mod Attack',420),('Mod Decay',1200)),
        routing=(('Envelope','Drawbars',.72),('LFO 1','Balance',.44),
                 ('LFO 2','Expression',.22),('Smooth Random','Wow',.74),
                 ('Note Random','Key Click',.42),('Chord Random','Humanize',.73),
                 ('Velocity','Drive',.31),('Pressure','Drawbars',.28))),
}


BANK.update(EXPERIMENTS)


def make_patch(device, sound):
    meta = device.metadata
    p = new_message('Patch')
    p['instrumentTypeId'] = device.header.type_id_play_tracker
    p['sequencer'] = default_sequencer()
    harmonic, soft, fast = ('0','Soft','Fast') if sound.perc == 'Off' else sound.perc.split()
    values = [*map(int,sound.bars), sound.click, sound.leak, {'0':0,'2':1,'3':2}[harmonic],
              int(soft == 'Soft'), int(fast == 'Fast'), sound.expression, sound.volume,
              ('Off','V1','V2','V3','C1','C2','C3').index(sound.scanner), sound.drive,
              {'Direct':0, 'Stop':1, 'Slow':2, 'Fast':2}[sound.cab], int(sound.cab == 'Fast'),
              sound.width, sound.distance, sound.balance, sound.inertia, sound.tone, sound.reflections,
              sound.bloom_ms, sound.release_ms, *(sound.tape or (0,0,0)),
              PATHS.index(sound.path), 1., 0., 0., 0.]
    ids = device.param_ids()
    if len(values) != ids['LFO 1 Rate'] or len(sound.routing) > 8:
        raise ValueError('unexpected modulation layout')
    values.extend(meta['params'][i]['default'] for i in range(len(values),meta['param_count']))

    def set_control(name, value):
        i = ids[name]
        if isinstance(value,str):
            labels = [device.format_param(i,j) for j in range(int(meta['params'][i]['max'])+1)]
            value = labels.index(value)
        values[i] = value

    for name, value in sound.settings:
        set_control(name,value)
    for slot, (source,target,depth) in enumerate(sound.routing,1):
        set_control(f'{slot} Source',source)
        set_control(f'{slot} Target',target)
        set_control(f'{slot} Depth',depth)
    if len(values) != meta['param_count']:
        raise ValueError('bank and engine have different schemas')
    for i, value in enumerate(values):
        spec = meta['params'][i]
        if not spec['min'] <= value <= spec['max'] or (spec['is_enum'] and value != int(value)):
            raise ValueError((i, value))
        p['params'].append({'value': float(value)})

    # Tracker injects Voice Sleep after the plugin parameters.
    p['params'].append({'value': 1.})
    for i in range(6):
        macro = meta['macros'][i]
        mods = list(macro['modifiers'])
        # A fast patch starts fast and M1 takes it down to slow. M1 on
        # Direct/Stop brings the rotors in as well as commanding fast.
        if i == 0:
            if sound.cab == 'Fast':
                mods = [(19,-1.)]
            elif sound.cab in ('Direct','Stop'):
                mods.append((18, 1. if sound.cab == 'Direct' else .5))
        label = macro['name']
        if i == 5 and sound.tape is not None:
            label = 'Tape Age'
            mods = [(ids[name], 1. - base)
                    for name, base in zip(('Wow','Flutter','Wear'), sound.tape)]
        dest = p['macros'][i]
        dest.update(name=label, bipolar=macro['bipolar'], modifiersCount=len(mods))
        for j, (pid, amount) in enumerate(mods):
            dest['modifiers'][j].update(paramId=pid, amount=amount)
    p['macros'][6]['name'] = 'Velocity'
    # The host consumes poly aftertouch and updates its per-voice macro.
    # Save the mapping in patches, not plugin metadata (which replaces
    # CE's perVoice/system flags on a default macro).
    pressure = p['macros'][7]
    pressure.update(name='Pressure', modifiersCount=1)
    pressure['modifiers'][0].update(paramId=ids['Pressure In'], amount=1.)
    return p
