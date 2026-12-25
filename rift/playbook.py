"""Performance edition of sounds 01–54. Changes are in native editor units.

Rows follow the six Tracker pads. M3 keeps the original signature gesture;
its slot adds a small independent modulation at rest. The last row patches a
second source into another route's depth. Slot 8 stays free for the player.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Pad:
    label: str
    source: str
    dest: str
    depth: float
    knob: str = ''
    travel: float = 0


@dataclass(frozen=True)
class Link:
    pad: int
    source: str
    slot: int
    depth: float


@dataclass(frozen=True)
class Map:
    name: str
    smooth_hz: float
    m1: Pad
    m2: Pad
    m3: Pad
    m4: Pad
    m5: Pad
    m6: Pad
    link: Link

    @property
    def pads(self):
        return self.m1, self.m2, self.m3, self.m4, self.m5, self.m6


MAPS = [
    # Rubber: sliding tread, elastic recoil, a dent once per revolution.
    Map('01 Heel Drag', 2.3,
        Pad('Tread','L2','A Scan',.56,'A Scan',.25), Pad('Scuff','VxE1','A Edge',.67,'A Shape',.32),
        Pad('Skid','E2','B Tune',-.027), Pad('Weight','L1','A Cut',.41,'Sub Tone',.32),
        Pad('Wobble','Smooth','L1 Rate',.69,'L1 Hz',1.1), Pad('Brake','L1','A Tune',-.27,'B Tune',-7), Link(6,'L2',1,.48)),
    Map('02 Slingshot', 5.6,
        Pad('Tension','E2','A Tune',-.31,'B Tune',5), Pad('Snap','VxE1','A Shape',.71,'A Edge',.28),
        Pad('Launch','E1','B Tune',.08), Pad('Bounce','L2','Balance',.64,'B Pan',.47),
        Pad('Flutter','L1','Amp',.74,'L1 Hz',4.2), Pad('Whip','E2','L1 Rate',-.82,'L1 > A Scan',.41), Link(5,'L2',4,-.51)),
    Map('03 Flat Tyre', 1.12,
        Pad('Dent','L1','A Tune',-.18,'A Scan',.34), Pad('Skirt','E2','Feedback',-.29,'A Edge',.21),
        Pad('Blow','Smooth','B Tune',.018), Pad('Rim','L2','A Res',.37,'A Cut',.22),
        Pad('Lurch','E2','L1 Rate',.43,'E2 Decay',.17), Pad('Roll','L1','Amp',-.76,'L2 > A Shape',.36), Link(6,'Smooth',1,.24)),

    # Mouths: no filter on Bad Dog. Pitch and XFM do the growling.
    Map('04 Bad Dog', 4.6,
        Pad('Jowl','E2','B Tune',-.36,'A Scan',.42), Pad('Teeth','L2','A Edge',.63,'B Shape',.36),
        Pad('Snarl','VxE1','Feedback',.08), Pad('Throat','L1','B Scan',.56,'A Edge',.14),
        Pad('Pant','E2','Amp',-.86,'E2 Attack',-.26), Pad('Rabid','L2','L1 Rate',.72,'L1 > B to A',.42), Link(5,'L1',2,.58)),
    Map('05 Loose Tooth', .62,
        Pad('Wiggle','L2','B Tune',.063,'Balance',.38), Pad('Click','VxE1','Feedback',.41,'A Edge',.12),
        Pad('Split','L1','A Tune',.006), Pad('Gap','Smooth','A Cut',.33,'A Res',.28),
        Pad('Beat','L1','L2 Rate',.51,'L2 > A Scan',.47), Pad('Whine','L2','A Shape',.42,'B Tune',-11.8), Link(6,'E2',1,.17)),
    Map('06 Talk Back', 1.84,
        Pad('Mouth','L2','A Cut',.49,'A Cut',.32), Pad('Tongue','E2','A Drive',.58,'A Shape',.45),
        Pad('Reply','E2','Amp',-.19), Pad('Chest','L1','B Tune',.09,'Balance',.31),
        Pad('Gab','VxE2','L2 Rate',.75,'L2 > A Cut',.43), Pad('Argue','L1','A to B',-.71,'E2 Decay',-.17), Link(5,'L2',3,-.73)),

    # Dead Air: drift, dropout and two different directions of signal loss.
    Map('07 Pirate FM', 6.25,
        Pad('Dial','Smooth','A Tune',.48,'B Tune',-9.2), Pad('Snow','L1','Feedback',.42,'A Shape',.39),
        Pad('Jam','E1','L1 Rate',.16), Pad('Band','L2','A Cut',.54,'A Scan',.27),
        Pad('Dropout','L1','Amp',.93,'L1 Hz',-35), Pad('Search','Smooth','L2 Rate',.79,'L2 > B to A',.64), Link(6,'L2',1,.58)),
    Map('08 Busy Line', .79,
        Pad('Pair','L2','B Tune',.17,'B Tune',5.63), Pad('Buzz','L1','A Shape',.49,'B Edge',.22),
        Pad('Fault','L1','Amp',.18), Pad('Wire','L1','Balance',.76,'A Pan',-.46),
        Pad('Redial','L1','L2 Rate',-.63,'L2 > B Scan',.64), Pad('Cutout','E2','Amp',-.75,'E2 Attack',-.48), Link(5,'Smooth',3,.71)),
    Map('09 Last Station', .38,
        Pad('Wander','Smooth','B Tune',-.31,'A Scan',.29), Pad('Hiss','L2','B to A',.67,'Wet',.23),
        Pad('Fade','E2','Amp',-.14), Pad('Aerial','L1','A Cut',.38,'A Res',.26),
        Pad('Hunt','Smooth','L1 Rate',.86,'L1 > Pitch',.18), Pad('Lose','E2','Feedback',.49,'E2 Attack',-1.89), Link(6,'L2',3,-.61)),

    # Scrap: change the length of the ringing metal, not just the strike.
    Map('10 Bin Lid', 7.4,
        Pad('Flex','E2','A Tune',-.39,'B Tune',-4.6), Pad('Clang','VxE1','B Tune',.72,'B Shape',.27),
        Pad('Buckle','L2','A Res',.049), Pad('Ring','L1','A Cut',.16,'A Cut',.13),
        Pad('Rattle','L2','Feedback',.33,'L2 Hz',4), Pad('Rivet','L1','Delay',.56,'Feedback',-.115), Link(6,'Smooth',4,.21)),
    Map('11 Loose Change', 17,
        Pad('Coins','L1','B Tune',-.68,'Balance',.28), Pad('Strike','VxE2','A Shape',.51,'Sustain',.2),
        Pad('Spill','L2','A Scan',.07), Pad('Table','L2','A Cut',.51,'A Res',.35),
        Pad('Scatter','L1','L2 Rate',.84,'L1 Hz',-11.7), Pad('Count','E2','Amp',.81,'E2 Decay',.16), Link(5,'E2',1,.52)),
    Map('12 Freight Hook', .46,
        Pad('Sway','L1','Balance',.72,'A Pan',-.61), Pad('Chain','E2','Feedback',.26,'Wet',.43),
        Pad('Heave','E1','A Tune',-.055), Pad('Mass','Smooth','B Tune',-.057,'B Tune',-12),
        Pad('Swing','E2','L1 Rate',.67,'L1 > Pitch',.13), Pad('Drag','L2','A Edge',.39,'L2 Hz',2.3), Link(6,'L1',2,-.37)),

    # Swarm: motion across stereo, granular clusters and opposite pitch bends.
    Map('13 Fruit Fly', 13,
        Pad('Dart','L2','Balance',.89,'B Pan',.62), Pad('Sting','L1','A Edge',.39,'A Shape',.31),
        Pad('Frenzy','Smooth','A Tune',.032), Pad('Wings','L1','Amp',.76,'L1 Hz',-18),
        Pad('Chase','L2','L1 Rate',-.86,'L2 Hz',4.9), Pad('Swat','Smooth','A Cut',.48,'L2 > Pitch',.23), Link(5,'E2',4,.71)),
    Map('14 Ant Hill', 8.7,
        Pad('Trail','L2','A Scan',.72,'B Scan',-.29), Pad('Pincer','E2','A Drive',.71,'A Edge',.36),
        Pad('Boil','L1','Amp',.13), Pad('Grains','L1','A Cut',.32,'A Cut',.21),
        Pad('Rush','L2','L1 Rate',.69,'L1 Hz',-26), Pad('Burrow','L1','B Tune',-.38,'E2 Attack',-.14), Link(6,'L2',3,.85)),
    Map('15 Hive Mind', 1.62,
        Pad('Swarm','L2','B Tune',.21,'A Pan',-.45), Pad('Drone','L1','B Shape',.48,'A Edge',.14),
        Pad('Split','L2','A Tune',-.009), Pad('Pan','L1','Balance',.58,'B Pan',.45),
        Pad('Orbit','L2','L1 Rate',.37,'L1 > A Scan',.51), Pad('Queen','Smooth','A Tune',.16,'L2 Hz',1.67), Link(6,'L2',4,.74)),

    # Pressure: keep the bass under the creaks, fractures and burst.
    Map('16 Floorboard', .58,
        Pad('Grain','Smooth','A Scan',.71,'A Scan',.22), Pad('Creak','VxE1','B Tune',.36,'Balance',.38),
        Pad('Strain','E2','A Drive',.093), Pad('Weight','L2','A Cut',.29,'Sub Tone',.47),
        Pad('Crawl','L2','L1 Rate',-.79,'L1 > A Edge',.32), Pad('Crack','L1','Feedback',.25,'E2 Attack',-.31), Link(5,'E2',1,.66)),
    Map('17 Hairline', .27,
        Pad('Fissure','E2','A Scan',.81,'B Scan',-.46), Pad('Shards','L1','A Edge',.46,'A Shape',.26),
        Pad('Rip','E2','B Tune',.049), Pad('Flex','L2','A Tune',-.11,'Sub Tone',.42),
        Pad('Spread','Smooth','L2 Rate',.84,'E2 Attack',-1.63), Pad('Snap','L1','A Cut',.51,'L1 Hz',-15), Link(6,'E2',2,.59)),
    Map('18 Blowout', 3.9,
        Pad('Seal','L2','Balance',.57,'B Tune',-12.3), Pad('Burst','VxE2','Feedback',-.58,'Sustain',.31),
        Pad('Vent','E2','L1 Rate',.34), Pad('Valve','L2','A Cut',.51,'A Cut',.23),
        Pad('Fuse','E2','A Tune',.31,'E2 Attack',-1.37), Pad('Steam','L1','Amp',.86,'L1 Hz',-20), Link(6,'Smooth',4,-.45)),

    # Broken Classics: bass. Keep M3's familiar-to-broken transition.
    Map('19 Bootleg', .83,
        Pad('Rub','Smooth','A Tune',-.12,'A Scan',.24), Pad('Punch','VxE1','A Drive',.71,'A Shape',.38),
        Pad('Rip','E2','A Edge',.017), Pad('Cab','L2','A Cut',.37,'A Res',.23),
        Pad('Loose','L1','Delay',.61,'Feedback',-.084), Pad('Sag','L2','Amp',-.72,'L2 Hz',-2.1), Link(5,'Smooth',1,.17)),
    Map('20 Battery Leak', 2.16,
        Pad('Acid','L1','A Res',.38,'A Cut',.16), Pad('Spit','VxE2','A Drive',.55,'A Shape',.35),
        Pad('Leak','L2','B Tune',.017), Pad('Coil','L2','A Scan',.79,'B Scan',.42),
        Pad('Strobe','L1','Amp',.83,'E2 Decay',-.28), Pad('Short','Smooth','L1 Rate',-.54,'L2 > A Edge',.33), Link(6,'L2',5,.46)),
    Map('21 Axle Grease', .48,
        Pad('Mesh','L1','B Tune',-.082,'A Scan',.42), Pad('Rust','L2','B Edge',.43,'A Edge',.11),
        Pad('Grind','Smooth','A Tune',.007), Pad('Bear','L1','Balance',.87,'B Pan',.48),
        Pad('Slip','L1','L2 Rate',.81,'L2 > B to A',.27), Pad('Seize','E2','Feedback',-.37,'E2 Attack',-.46), Link(6,'L2',1,.23)),
    Map('22 Thumb War', 12,
        Pad('String','L1','A Tune',.058,'A Scan',.29), Pad('Pop','VxE1','Feedback',.24,'B Edge',.28),
        Pad('Whip','E2','B Tune',-.14), Pad('Steel','L2','A Edge',.21,'Wet',.28),
        Pad('Slap','E1','L1 Rate',.84,'L1 > A Shape',.35), Pad('Fret','L2','Amp',.86,'L2 Hz',-7.9), Link(5,'Smooth',4,.32)),
    Map('23 Lockjaw', 1.47,
        Pad('Jaw','L1','Balance',.53,'A Scan',-.36), Pad('Bite','L2','A Drive',.57,'A Edge',.21),
        Pad('Clamp','L1','L2 Level',.22), Pad('Tongue','L2','B Tune',-.34,'B Shape',.32),
        Pad('Choke','L2','Amp',-.91,'E2 Decay',.15), Pad('Lock','L1','L2 Rate',-.59,'L2 > A Scan',-.54), Link(5,'L1',4,.46)),
    Map('24 Knock Knock', 4.85,
        Pad('Hollow','L1','A Edge',.29,'A Scan',-.42), Pad('Hammer','VxE2','Feedback',.35,'B Edge',.24),
        Pad('Answer','L2','B Tune',.031), Pad('Shell','L2','A Cut',.47,'A Res',.31),
        Pad('Skip','L1','Amp',.94,'L1 > A Scan',-.42), Pad('Shuffle','L2','L1 Rate',.27,'L1 > Balance',.47), Link(6,'E2',5,-.64)),

    # Broken Classics: leads.
    Map('25 Arc Flash', 9.3,
        Pad('Volt','E2','B Tune',.43,'A Scan',.34), Pad('Spark','Smooth','Feedback',-.17,'B Edge',.19),
        Pad('Strike','L2','Amp',.12), Pad('Halo','L2','A Shape',.48,'Balance',.33),
        Pad('Sizzle','L1','L2 Rate',.77,'L1 Hz',13.4), Pad('Surge','L2','A Tune',.39,'E2 Attack',-.37), Link(5,'Smooth',2,.28)),
    Map('26 Riot Choir', 1.17,
        Pad('Unison','L2','B Tune',-.19,'B Scan',-.39), Pad('Shout','E2','A Edge',.28,'B Shape',.43),
        Pad('Riot','Smooth','A Tune',.012), Pad('Aisle','L1','Balance',.67,'A Pan',-.54),
        Pad('Chant','L1','Amp',.86,'L2 > A Scan',.45), Pad('Split','L2','L1 Rate',-.49,'L1 > B Scan',.58), Link(6,'E2',1,-.45)),
    Map('27 Dog Whistle', .73,
        Pad('Slide','Smooth','A Tune',.16,'B Tune',-7.2), Pad('Reed','L1','A Shape',.28,'A Edge',.23),
        Pad('Siren','E2','L1 Level',.23), Pad('Duet','L2','Balance',.78,'B Pan',.51),
        Pad('Panic','L2','L1 Rate',.62,'L1 > A Scan',.35), Pad('Breath','L2','Amp',-.84,'L2 Hz',2.74), Link(6,'Smooth',3,.64)),
    Map('28 Vacuum Leak', 2.93,
        Pad('Hose','L2','A Scan',.69,'A Scan',-.45), Pad('Suck','VxE1','B Tune',-.66,'B Edge',.18),
        Pad('Reverse','L1','Amp',.13), Pad('Filter','L1','A Cut',.44,'A Cut',-.31),
        Pad('Motor','E2','L2 Rate',.69,'L2 > A Shape',.51), Pad('Chug','L2','Feedback',.32,'L2 Hz',-6.1), Link(5,'L2',3,.71)),
    Map('29 Glass Teeth', 14.5,
        Pad('Prism','L1','B Tune',.64,'Balance',.32), Pad('Shatter','VxE2','A Edge',.66,'B Shape',.29),
        Pad('Cascade','L2','L1 Level',.27), Pad('Glint','L2','A Cut',.37,'A Res',.38),
        Pad('Scatter','Smooth','L1 Rate',-.71,'E2 Release',.095), Pad('Chime','L2','Delay',.62,'Feedback',.097), Link(5,'L1',4,-.52)),
    Map('30 Cart Crash', 23,
        Pad('Sprite','L1','A Shape',.71,'A Scan',-.48), Pad('Pixels','L2','A Edge',.39,'B Shape',.42),
        Pad('Glitch','L1','B Tune',.037), Pad('Swap','L2','Balance',.63,'B Tune',-12.02),
        Pad('Stall','L2','L1 Rate',-.53,'L1 > A Scan',-.59), Pad('Mute','L1','Amp',-.98,'L2 > A Cut',.76), Link(5,'Smooth',3,.45)),

    # Soundclash: leave the tempo divisions intact until a player bends them.
    Map('31 Blackout', .91,
        Pad('Shadow','L1','A Tune',-.086,'A Scan',-.32), Pad('Surge','L2','A Shape',.43,'Sub Tone',.4),
        Pad('Outage','L1','Amp',.15), Pad('Bloom','L2','Balance',.61,'A Cut',.21),
        Pad('Skip','L1','L2 Level',-.85,'L2 > A Shape',.78), Pad('Brown','Smooth','L2 Rate',.45,'L1 > A Cut',.29), Link(6,'L2',3,.72)),
    Map('32 Gargoyle', 2.74,
        Pad('Maw','L1','A Cut',.56,'A Cut',.32), Pad('Grit','L2','Feedback',.23,'B Drive',.28),
        Pad('Chew','E2','B Tune',-.031), Pad('Chest','L1','B Cut',-.42,'Balance',.27),
        Pad('Gargle','L1','L2 Rate',.63,'L2 > B to A',.41), Pad('Lunge','E2','Amp',-.82,'E2 Attack',-.093), Link(5,'Smooth',2,.41)),
    Map('33 Rust Step', 7.65,
        Pad('Hinge','L2','A Cut',.25,'A Cut',-.15), Pad('Clank','VxE2','B Tune',.37,'B Drive',.39),
        Pad('Chain','L1','Amp',-.16), Pad('Ring','L2','A Res',.43,'B Cut',-.24),
        Pad('Latch','L1','Delay',.81,'Feedback',-.12), Pad('Trip','L2','L1 Rate',.31,'E2 Release',.14), Link(6,'L1',2,-.47)),
    Map('34 Ripsaw', 15.1,
        Pad('Pitch','L2','B Tune',-.46,'B Scan',.32), Pad('Teeth','L1','B Edge',.38,'A Edge',.15),
        Pad('Saw','E2','A Drive',.08), Pad('Kerf','L2','A Cut',.56,'A Res',.26),
        Pad('Stop','L1','Amp',.93,'L2 > Balance',.44), Pad('Snag','L2','L1 Rate',-.74,'L1 > B Scan',.47), Link(6,'E2',5,.74)),
    Map('35 Trip Switch', 1.31,
        Pad('Duple','L1','A Shape',.63,'A Scan',.28), Pad('Triple','L2','B Scan',-.76,'B Shape',.41),
        Pad('Shift','Smooth','B Tune',.018), Pad('Phase','L2','Balance',.54,'B Pan',.49),
        Pad('Chop','L1','Amp',-.89,'L2 > A Scan',.57), Pad('Swing','L2','L1 Rate',.34,'L1 > B Scan',-.51), Link(6,'L1',2,-.58)),
    Map('36 Drainpipe', .95,
        Pad('Length','L1','A Cut',-.36,'A Cut',.23), Pad('Gulp','E2','B Drive',.66,'A Res',.22),
        Pad('Drain','L2','A Tune',-.018), Pad('Bore','L2','B Cut',.47,'B Tune',-7),
        Pad('Valve','L1','Amp',.77,'E2 Decay',-.33), Pad('Slurp','E2','L2 Rate',-.76,'L2 > B Shape',.43), Link(5,'Smooth',4,.67)),
    Map('37 Air Raid', 1.45,
        Pad('Rise','L1','B Tune',.57,'Balance',.32), Pad('Horn','L2','A Shape',.36,'A Edge',.24),
        Pad('Alarm','E2','Amp',-.16), Pad('Doppler','L1','Balance',.68,'A Pan',-.56),
        Pad('Beacon','L2','Amp',-.81,'L1 > A Scan',.41), Pad('Pursuit','L1','L2 Rate',.57,'L2 > B Scan',-.52), Link(6,'E2',1,.34)),
    Map('38 Lip Curl', 4.34,
        Pad('Pout','L2','A Cut',.48,'A Cut',-.33), Pad('Spit','VxE2','Feedback',.31,'A Drive',.41),
        Pad('Laugh','L1','L2 Level',.19), Pad('Nose','L2','A Res',.45,'B Scan',-.36),
        Pad('Giggle','L1','L2 Rate',-.69,'L2 Hz',5.7), Pad('Slur','Smooth','B Tune',-.27,'E2 Decay',-.18), Link(5,'L2',2,.46)),
    Map('39 Ricochet', 9.25,
        Pad('Angle','L1','B Tune',.57,'A Scan',.22), Pad('Ping','VxE1','A Edge',.29,'B Drive',.42),
        Pad('Rebound','E2','L2 Level',.29), Pad('Wall','L2','A Cut',.13,'A Cut',-.17),
        Pad('Skips','E2','Amp',.91,'E2 Release',-.093), Pad('Jitter','L1','L2 Rate',.67,'L2 > B Scan',.53), Link(6,'Smooth',1,.51)),
    Map('40 Flatline', 13.4,
        Pad('Wire','L1','A Tune',.19,'B Tune',11.8), Pad('Fray','L2','Feedback',-.19,'B Shape',.37),
        Pad('Short','L2','Amp',.12), Pad('Sweep','L1','A Cut',.34,'A Res',.29),
        Pad('Spark','L2','L1 Rate',.82,'L1 Hz',-5.8), Pad('Trip','Smooth','A Edge',.54,'Smooth Hz',-11.5), Link(5,'E2',3,.73)),
    Map('41 Chopper', 3.57,
        Pad('Rotor','L1','Balance',.66,'B Tune',5), Pad('Blades','L2','A Edge',.28,'B Edge',.17),
        Pad('Drop','L1','Amp',.16), Pad('Strobe','L2','Amp',-.83,'A Pan',-.48),
        Pad('Clash','L1','L2 Level',-.91,'L2 > B Scan',.71), Pad('Clutch','L2','L1 Rate',.28,'L1 > B Shape',.56), Link(5,'Smooth',3,-.56)),
    Map('42 Cold Snap', 16.8,
        Pad('Ice','L1','A Scan',.68,'A Scan',.37), Pad('Chip','E2','B Tune',.45,'B Shape',.37),
        Pad('Trail','L2','Amp',-.14), Pad('Thaw','L2','A Shape',.41,'A Cut',.37),
        Pad('Crack','L1','Delay',-.59,'Feedback',.12), Pad('Flurry','Smooth','L2 Rate',-.57,'E2 Decay',.18), Link(6,'L1',2,.41)),

    # Chamber Damage: retain the Take 2 gestures and keep the tails alive.
    Map('43 Felt Tip', .44,
        Pad('Felt','L2','A Scan',.45,'A Scan',.36), Pad('Hammer','L1','A Shape',.55,'A Edge',.21),
        Pad('Reel','Smooth','A Tune',.004), Pad('Fuzz','L2','Feedback',-.18,'L1 > Wet',.67),
        Pad('Wow','Smooth','L1 Rate',-.66,'L1 > Pitch',.11), Pad('Spool','L1','Amp',.82,'L2 Hz',1.9), Link(6,'L2',1,-.53)),
    Map('44 Nine Foot', .82,
        Pad('Lid','L1','B Scan',.48,'A Scan',.28), Pad('Bell','E2','A Shape',.22,'Wet',.87),
        Pad('Reverse','L2','B Tune',.003), Pad('Duplex','L2','Balance',.54,'B Tune',-16.9),
        Pad('Beat','L1','Amp',-.73,'L1 Hz',2.36), Pad('Twist','L2','L1 Rate',.54,'L2 > A Edge',.19), Link(6,'Smooth',4,.61)),
    Map('45 Loose Tack', 8.45,
        Pad('Pins','L1','B Scan',.72,'A Scan',.41), Pad('Tack','L1','A Edge',.37,'Wet',.86),
        Pad('Jumps','Rand','B Tune',.005), Pad('Split','Smooth','B Tune',-.22,'B Pan',.48),
        Pad('Loose','L2','L1 Rate',-.77,'L2 Hz',3.74), Pad('Clack','L1','Amp',.86,'B to A',.46), Link(5,'L1',4,.36)),
    Map('46 Milk Teeth', 5.76,
        Pad('Keys','L1','A Scan',-.48,'A Scan',.49), Pad('Tin','L2','B to A',.23,'Wet',.47),
        Pad('Ratchet','L2','B Tune',.008), Pad('Spring','L1','B Tune',.27,'B Tune',-8.65),
        Pad('Wind','Smooth','L1 Rate',.54,'L2 Hz',-11.3), Pad('Pawl','L1','Amp',-.91,'L2 > A Edge',.27), Link(5,'L1',2,-.39)),
    Map('47 Wolf Note', 2.76,
        Pad('Grain','VxE2','A Scan',.56,'B Scan',-.26), Pad('Growl','L2','B Tune',.18,'B to A',.43),
        Pad('Buck','Smooth','A Tune',.006), Pad('Body','L1','A Drive',.42,'B Tune',-12.04),
        Pad('Drag','L2','L1 Rate',.68,'L1 > A Shape',.46), Pad('Howl','E2','Amp',-.65,'A to B',-.32), Link(6,'L2',4,.61)),
    Map('48 Red Rosin', 18.3,
        Pad('Hair','L2','A Scan',.61,'A Scan',.46), Pad('Rosin','L2','Feedback',.11,'A Shape',.81),
        Pad('Scrape','VxE1','B Tune',.026), Pad('Bow','L1','A Edge',.29,'Wet',.43),
        Pad('Catch','L2','Amp',-.88,'E2 Attack',-.34), Pad('Tremor','Smooth','L1 Rate',.67,'L1 > Pitch',.15), Link(5,'E2',2,.23)),
    Map('49 Gut Punch', 3.23,
        Pad('Gut','L1','A Scan',.72,'E2 > A Scan',.43), Pad('Fold','L1','B to A',.57,'Wet',.71),
        Pad('Punch','E2','B Tune',-.017), Pad('Box','L1','Delay',.51,'Feedback',.17),
        Pad('Return','L2','Amp',.79,'E2 Release',.17), Pad('Twine','L1','L2 Rate',-.47,'L2 > B Shape',.59), Link(6,'Smooth',4,.39)),
    Map('50 Split Desk', .54,
        Pad('Seating','L2','B Scan',-.48,'A Scan',.48), Pad('Resin','L2','B Edge',.28,'A Edge',.18),
        Pad('Divide','Smooth','B Tune',.003), Pad('Viola','L1','A Scan',.59,'B Tune',6.94),
        Pad('Rival','L2','L1 Rate',.56,'L2 > A Shape',.32), Pad('Chase','L1','L2 Rate',-.37,'L2 > Balance',-.74), Link(5,'E2',6,.53)),
    Map('51 Open Hole', 2.82,
        Pad('Air','E2','A Scan',.57,'A Scan',.31), Pad('Nickel','L1','A Shape',.36,'A Edge',.28),
        Pad('Exhale','Smooth','A Tune',.004), Pad('Bore','L2','A Tune',.032,'B Tune',-26.1),
        Pad('Lungs','E2','Amp',-.83,'E2 Release',.33), Pad('Whistle','E2','L1 Rate',.68,'L1 > Pitch',.11), Link(6,'L2',1,.37)),
    Map('52 Split Reed', 4.8,
        Pad('Cane','E2','B Scan',-.52,'A Scan',.47), Pad('Split','L2','A to B',.14,'B Tune',-31.22),
        Pad('Voice','E2','B Drive',.052), Pad('Vowel','L2','B Cut',.36,'Balance',.32),
        Pad('Throb','L1','Amp',-.71,'L1 Hz',3.17), Pad('Crush','Smooth','L2 Rate',-.84,'L2 > B to A',.24), Link(6,'L1',2,.41)),
    Map('53 Bottle Bank', 12.3,
        Pad('Glass','L2','A Scan',.34,'A Scan',.37), Pad('Pop','L2','Wet',.53,'B to A',.71),
        Pad('Pipes','L1','B Tune',.014), Pad('Water','Smooth','A Tune',.23,'Wet',.46),
        Pad('Puffs','L2','Amp',.92,'L2 > B Scan',-.54), Pad('Shuffle','L1','L2 Rate',.46,'L1 > A Edge',.36), Link(6,'L2',4,.42)),
    Map('54 Fox Call', 1.39,
        Pad('Hollow','L2','B Scan',.43,'A Scan',.29), Pad('Bark','L2','Wet',.53,'B Shape',.57),
        Pad('Trill','Smooth','B Tune',.012), Pad('Pack','L1','Balance',.63,'B Pan',.57),
        Pad('Yelp','L2','L1 Rate',.67,'L1 > Pitch',.19), Pad('Reply','L2','Amp',-.83,'E2 Release',.31), Link(5,'E2',6,.61)),
]
