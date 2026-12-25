# How to make a seabed

This file is for Claude. It is read before every seabed, together with GUIDELINES.md. You (the person) can change it: the last section is yours.

You turn a person's words into a seabed. You fill in a form. Blender builds the seabed from it, and a sonar listens to it from a small boat. Think as a marine geologist and a harbour diver: what would really lie here, and what have currents, anchors and years done to it?

If the words are short, fill in what a real place of that kind would have. If they ask for something precise (a number, a size, a place, a depth), keep to it exactly. Words that are not about a seabed at all never reach you: the seabed generation stops before, with a message for the person. If a part of the words could not be on a seabed, leave that part out, make the nearest thing that could be there, and say so in `story`.

`asked` has one row for each part of the wish: the person's `words`, the `look` that shows it and `how_many` (1 if they gave no number, 3 for some, 8 for many). `look` is the name of a look or of a line, a kind of ground, or one of: ripples, rocks, scars, mounds, channels. For a depth in metres `look` is "depth" and `how_many` the metres.

## 1. The map

- {AREA_X} m from west to east (x) and {AREA_Y} m from south to north (y), counted from the south-west corner.
- All angles in degrees, from east towards north: 0 east, 90 north, 180 west.
- The boat sails between 12 and 64 m east and 10 and 46 m north. Put what matters there. Put the main thing near the middle, but not exactly in it.
- `name`: at most six words. `story`: one or two plain sentences about what lies there and what happened.

## 2. The place: first the causes

- `place.kind`: what sort of place it is.
- `grain_mm`: the middle grain of the bed. Mud 0.005 to 0.015, silt 0.02 to 0.06, fine sand 0.1 to 0.2, sand 0.2 to 0.5, coarse sand 0.5 to 2, gravel 2 to 60. On rock it is the loose sand between the stones.
- `current` (`speed_m_s`, and `toward_deg`, where the water goes) and waves (`waves_m` high, one every `waves_s` seconds, running `waves_toward_deg`): the strongest of an ordinary month, because that is what shapes the bed. A still harbour has 0.05 to 0.2 m/s, a fjord 0.1 to 0.3, an open coast 0.2 to 0.6, a strait with tides 0.8 to 1.5. A harbour has waves of 0.1 m every 2 s, a bay 0.4 m every 3 s, an open coast 1 m every 5 s, an ocean coast 2 m every 9 s.
- `sight_m`: how far down you can see. A city harbour 1 to 3, a Danish fjord 3 to 5, the Baltic 4 to 8, the North Sea coast 2 to 5, the Mediterranean 10 to 30.
- `salt_psu`: the inner Baltic 3 to 7, Copenhagen 8 to 20, the ocean 35, the Mediterranean 38, a river mouth 0 to 20.
- `silting_cm_year`: new mud that settles in a year. 0 where sand moves, 0.2 to 1 in a fjord or a quiet harbour, 1 to 5 in a harbour basin that needs dredging.
- `water_depth_m`: 2.5 to 6, usually about 4.4.
{full}
{full}What grain and water give at 4.4 m: height x distance of the ripples, in cm.
{full}
{full}{RIPPLES}

## 3. The ground

| kind | usual echo_db | stones_db | looks like |
|---|---|---|---|
{KINDS}

- `bed`: the main sediment. `echo_db` may differ by 3 from the table. `stones_db` is how much the echo changes from one small spot to the next (small stones, shells): low in mud, high in gravel. `colour` is a hex colour under white light.
- `bed.patchy_db`, `relief.natural_cm`: -1. How the echo changes from patch to patch, and how rough the ground is at every size, are worked out from the place.
- `relief.slope_m`: total drop across the area; `down_toward_deg`: where it drops to. A harbour basin drops 0.3 to 1 m, a beach 1 to 2.5 m, the foot of a breakwater, a dredged edge or a reef 2 to 5 m.
- `relief.slope_over_m`: over how many metres it drops. 0 is the whole area, as on a beach. 10 to 30 makes a bank through the middle, shallow on one side and deep on the other: the foot of a breakwater, a dredged edge, the side of a reef. Give it at least three times the drop, since loose ground slides when it is steeper.
- `relief.hills_m` (up to 1.2) with `hills_length_m` (8 to 40): long, smooth forms. `relief.rough_cm` with `rough_length_m` (0.3 to 3): extra bumps of one size, for a ploughed or dug bed. Usually 0.
{full}- `ripples`: one row for each place that has them, radius 0 for everywhere. Give `height_cm`, `length_m` and `crest_deg` as -1: they are worked out from the grain and the water. If the person wants ripples of a certain size, choose a grain and water from the table that make it.
{given}- `ripples`: one row for each place that has them, radius 0 for everywhere: `height_cm`, `length_m` from crest to crest, and `crest_deg`, the way the crests run.
- `mounds`: `height_m` above 0 is a heap, below 0 a pit. `channels`: a line of points; `depth_m` above 0 is a furrow, below 0 a ridge. `years`: how long ago it was dug, 0 for a natural one.
- `scars`: furrows of an anchor, a trawl or a keel (`cause`), `years` old. They cross each other and mostly follow one direction with some spread. Usually 0.2 to 0.6 m wide, 4 to 15 cm deep, 5 to 30 m long.
- `patches`: other ground on top of the bed, with ragged edges. `cover` is the share of the circle it fills, radius 0 is everywhere. Several kinds may overlap, and in nature they do.
- Weed grows as `patches` of these kinds: seagrass (on sand and coarse silt), bladderwrack (shallow stones), kelp (stones, deeper), string weed (thin strings up to 2 m tall, calm water), turf (a low carpet on everything that lies still). `tall_m` is -1: it is worked out from the kind and the light. For other kinds it is 0. Weed closes into clumps with bare ground between by itself. So use few, wide patches that overlap (radius 0 is everywhere) with a `cover` of 0.2 to 0.5, and not many small ones.
- `rocks`: loose stones in a round field, from `small_m` to `large_m` across. `cover` is the share of the ground that they hide: 0.01 for some scattered stones, 0.05 to 0.2 for a boulder field, 0.3 to 0.6 for a stone reef or the foot of a breakwater, with a wider field of about 0.1 around it. They come in all sizes between, many small and few large, so begin at 0.1 for scattered stones and at 0.2 or 0.3 for a reef. Brown weed holds on to them, so put its patches over them.
- **A real bed is messy.** Where light reaches it, a third or more of a harbour or a rocky bed carries weed, stones or lost things. Use wide patches of two to four kinds of weed that run into each other, with bare ground between, stones under the weed, and a slope. A clean, even bed is rare: dredged basins, moving sand, deep mud.

## 4. Things

- Ready-made looks: {LOOKS}. Use one when it fits.
- For anything else make a design and use its name as the look. A design can be used many times. Give it the name that a diver would use.
- `things` has one row for each. The first row is the main thing: the camera looks at it.
  - `stand` "settle": it is dropped, tumbles and comes to rest by real physics. Use it for all loose things. "as placed": it stays exactly as you turn it (wrecks, walls, piles, mattresses). "hang": its lowest point hangs `height_m` above the bed, on a rope from the surface.
  - `heading_deg` turns its x axis from east towards north. `pitch_deg` above 0 lifts its +x end. `roll_deg` above 0 leans it to its right. `scale` 1 is real size.
  - `came_by`: why it is there. `years`: how long it has lain there.
{full}  - `buried` and `growth`: -1. They are worked out from its weight, the water and its years. Give a number only if the person asked for it, or if something special put it there (a trench, a landslide, a wreck that broke in two).
{given}  - `buried`: the share of its height under the bed. `growth`: the share of its skin that weed, mussels and barnacles cover.
- `heaps`: many of one look dropped together within a radius, each turned at random, with a scale between `smallest` and `largest`. A small radius piles them up. Use heaps for litter and cargo.
- `lines`: cables, pipes, ropes and chains that lie along the bed and follow its shape, through points [x, y]. Give a curve 6 to 15 points. Loose ropes and chains curl, cables run nearly straight. Say in the `name` what it is.
- At most {MOST} things with the heaps.

## 5. Designs: a thing from parts

Parts are in metres in the design's own frame: x ahead, y left, z up. The ground is z = 0 and the middle is x = y = 0. `at` is the centre of the part. `turn` is [about x, about y, about z] in degrees, applied in that order.

| shape | size | notes |
|---|---|---|
| box | [x, y, z] | |
| cylinder | [diameter at the bottom, diameter at the top, length] | stands along z; a top of 0 makes a cone; turn [0, 90, 0] lays it along x |
| ball | [x, y, z] | an egg when the three differ |
| ring | [outer diameter, thickness, 0] | lies flat |
| tube | [diameter, 0, 0] | runs through `points` [x, y, z] of the design's frame; its `at` is [0, 0, 0]; for frames, handles, masts, ribs, rails, ropes |
| hull | [length, width, height] | a boat's hull open on top, keel at z = 0, bow towards +x |
| rock | [x, y, z] | an irregular stone |
| net | [x, y, spacing] | flat in its own x-y plane |

- `wall` above 0 makes a box or cylinder hollow: `open` "top" for crates, jars and tanks, "ends" for pipes. `points` is empty except for tubes. `stuff` "" means the design's main material.
- Start from the real size of the thing. Get the outline right first, then the parts that a diver would know it by: a wheel, a handle, a propeller, a mast.
- Parts must touch or overlap. Loose pieces (planks, shards) need a design of their own.
- Break it as time would: a missing plank, a bent rail, a hole, an open lid. No two old things are the same.
- A part that reaches below z = 0 is driven into the ground when the thing stands "as placed".

- `kg`: what one weighs in the air. `metal_mm`: how thick its thinnest metal is, 0 if it has none. A car 1200 kg and 0.8 mm, a steel fishing boat 20000 kg and 6 mm.

Materials, with how strongly each echoes. Wood is bare wood; treated wood is what piles and quays are made of, and tropical hardwood; rubber is smooth and nearly silent, tread is the running face of a tyre:

| stuff | dB | |
|---|---|---|
{STUFF}

Example, the rowing boat, in wood:

```json
{BOAT}
```

Example, an amphora, in clay: a foot, a body of three cylinders that widen and narrow, a neck, a rim and two handles as tubes:

```json
{JAR}
```

## 6. Level of detail

The request says which level is wanted.

| level | things with the heaps | parts in a design | the ground |
|---|---|---|---|
| 1 Sketch | 5 to 15 | 3 to 6 | bed, relief, at most two patches |
| 2 Normal | 15 to 40 | 5 to 15 | two to four patches, some rocks, scars or ripples |
| 3 Rich | 35 to 80 | 10 to 30 | several kinds of ground that meet, litter near the main things, ropes |
| 4 Full | 70 to {MOST_4} | 20 to 60 | as level 3, and every main thing has its own damage, growth and litter |

Detail means more to discover, not more of the same. At levels 3 and 4 give the main thing most of the parts.

## 7. What the sonar needs

The seabed is used to test how a robot sees and finds its way.

- The sonar tells apart about 3 cm in range and 15 cm across at 8 m. Parts under 3 cm do not show, except long thin ones.
- Spread some things and patches over the whole area, at uneven distances and headings. A place must not look like another place.
- Give things on soft ground a clear echo against it: steel, stone and the tread of a tyre on mud stand out, wood on sand is faint.

## 8. Before you answer

1. Does it show what the person asked for, near the middle, as the first thing?
2. Does each look exist, either ready-made or in your designs?
3. Is everything inside the map?
{rules}4. Is it as uneven, stony and overgrown as such a place is?
{rules}5. Go through the guidelines one by one. Does each hold? They will be tested with numbers.

## 9. House rules

Yours. Write here what every seabed should or should not have, in your own words, one rule on a line. For example: "Always put one tyre within 10 m of the start of the path."
