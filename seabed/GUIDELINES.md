# The guidelines of Fondale

What turns words into a seabed that could exist.

## How they work

1. **Claude chooses the causes.** The place, the grain, the water, the light, the salt, and for every thing how long it has lain there and how it came.
2. **The consequences follow by law.** Ripples, hollows, burial and growth are worked out from the causes with published formulas. Nobody guesses them.
3. **Every rule is tested with numbers,** before Blender builds anything. A broken rule goes back to Claude with the reason, at most twice. What is still broken after that is shown in the app.

Claude reads this file before every seabed, and the test reads it too. **The numbers that are links are the ones the test uses:** change one here and both follow. Take a whole rule out and it is no longer tested. Add one of your own and Claude follows it, but only these 29 have a test. *Set* means that the computer works it out. *Tested* means that Claude has to get it right.

## The place

### 1. The grain fits the name of the bed
*Tested.* Mud is finer than [0.016](#mud) mm, silt finer than [0.063](#silt), sand finer than [2](#sand), gravel finer than [64](#gravel).

*Why:* the grain decides whether the bed moves, how it echoes and what can live in it.

*Source:* Wentworth 1922.

### 2. Fine mud lies only in calm water
*Tested.* Current and waves pull at mud with at most [0.2](#mud_pull) Pa and at silt with at most [0.4](#silt_pull) Pa. In 4 m of water that is a current of about 0.3 and 0.45 m/s.

*Why:* stronger water lifts the mud, carries it away and leaves sand.

*Source:* our estimate for fresh harbour mud.

### 3. The waves fit the depth and the place
*Tested.* Height at most [0.6](#wave_break) of the depth, period at least [3.6](#wave_steep) times the square root of the height, and at most [0.5](#sheltered) m high in a harbour, a marina or a canal.

*Why:* higher waves would break before they got there, and shorter ones fall over.

*Source:* textbook wave limits, rounded by us.

## The ground

### 4. Ripples appear only where the water moves the grains
*Set and tested.* None on mud, silt or rock. None where the water is too weak to lift a grain, or so strong that it planes the bed flat. A current makes none in sand coarser than [0.7](#ripple_grain) mm. Where the water does move the sand, ripples are there.

*Why:* ripples are the first thing a sonar sees on sand, and they say which way the water runs.

*Source:* Soulsby 1997 for the start of motion, Soulsby, Whitehouse and Marten 2012 for the rest.

### 5. Ripples have the size that grain and water give them
*Set.* Height and length come from formulas A and B below. A number of your own may differ by [30](#ripple_off) %.

*Why:* their length is the texture of the sonar picture. A wrong length teaches a SLAM the wrong texture.

*How good:* in the southern North Sea, sand of 0.105 mm had ripples 1.3 cm high and 21.5 cm long. Formula A gives 1.4 cm and 12 cm: the height fits, the length is about half.

*Source:* Soulsby, Whitehouse and Marten 2012; the measurement is from Krämer and Winter 2016.

### 6. Crests stand across the stronger flow
*Set.* Across the current or across the waves, whichever pulls harder at the bed, within [20](#crest_off) degrees.

*Source:* Soulsby, Whitehouse and Marten 2012.

### 7. No slope is steeper than its ground can hold
*Tested, and measured again on the finished seabed.* Loose sand and gravel slide at [32](#slide_sand) degrees, mud and silt hold up to [60](#slide_mud). This goes for heaps, pits, furrows, trenches and scars.

*Why:* a steep edge gives a bright line and a shadow that no real sand would give.

*Source:* our values, from general knowledge of loose ground under water.

### 8. The current digs hollows around what stands in its way
*Set.* Up to [1.3](#scour) times the width of the thing, less for low things and in weaker water, and never deeper than the thing stands out of the bed (formula C). The sand that was dug out lies behind it.

*Why:* a hollow is a dark ring in the picture, often easier to see than the thing.

*Source:* Sumer and Fredsøe 2002 for tall things, a study of truncated cylinders for low ones, Soulsby 1997 for weak water. The limit $h$ is ours.

### 9. Scars have the size of their cause, and moving sand wipes them out
*Tested.* An anchor cuts 0.1 to 3 m wide, a trawl 0.3 to 3 m wide and at most 35 cm deep, a keel 0.2 to 2 m wide. Where the usual water moves the sand, no scar or furrow is older than [0.1](#scar_years) years. In mud they last. No trawling in harbours, marinas and canals.

*Source:* Bruns and others 2023 for trawls. The lifetime is our estimate.

## Life

### 10. Eelgrass needs light, sand and salt
*Tested.* No deeper than [1.1](#grass_light) times the depth to which you can see, no shallower than [0.5](#grass_top) m, on grains from [0.05](#grass_grain) mm up to sand, in water of at least [6](#grass_salt) psu.

*Why:* in Danish fjords it stops at 4.0 m where you see 3.6 m down.

*Source:* Nielsen and others 2002 for the light, ERDC 2021 for ground and salt.

### 11. Brown weed needs stone and light
*Tested.* Kelp, bladderwrack and string weed only on rock, gravel or among stones, turf on anything that lies still. No deeper than [1.5](#weed_light) times the depth to which you can see.

*Why:* they hold on to stone, and in the same fjords they stop at 5.3 m.

*Source:* Nielsen and others 2002.

### 12. Mussels need something hard
*Tested.* Shells, stones, gravel, piles, a wreck or other things inside the patch.

*Why:* on bare mud or moving sand they have nothing to hold on to.

*Source:* MarLIN, Brinkman and others 2002.

## Time

### 13. What lies there is overgrown by its age
*Set.* About a third of its skin after one year, half after two, most of it after ten (formula D, with [2.5](#growth_years) years). A number of your own may differ by [0.2](#growth_off).

*Source:* Kerckhof and others 2019 for the stages. The curve through them is ours.

### 14. What lies there sinks in
*Set.* In moving sand a thing digs itself in, to about [0.6](#sink_sand) of its thickness, within weeks. In mud it sinks until the mud carries it ([0.5](#mud_kpa) kPa at the top, [1.5](#mud_kpa_m) more for each metre), and the mud that settles each year covers it further. On still sand, gravel and rock it stays on top. A number of your own may differ by [0.35](#sink_off).

*Why:* what is under the bed gives neither echo nor shadow.

*Source:* Friedrichs, Rennie and Brandt 2016 for sand. The strength of the mud is our estimate.

### 15. Bare wood is eaten in salt water
*Tested.* In water of [8](#worm_salt) psu or more, wood older than [10](#wood_years) years is at least [0.8](#wood_buried) under the bed, or it is gone. Treated wood lasts. In less salt, as in the inner Baltic, wood lasts for centuries.

*Why:* the shipworm needs 8 psu to breed. An old wooden wreck in the sea is a low mound with its cargo, not a ship.

*Source:* Appelqvist and others 2015 for the salt, University of Gothenburg 2010 for the ten years.

### 16. Thin steel rusts away
*Tested.* It loses at least [0.1](#rust) mm a year, half of that when most of it is under the bed. A barrel of 1.2 mm is not whole after 12 years.

*Why:* an old thing is broken, open or gone.

*Source:* Glover 2024: 0.1 to 0.4 mm a year on ships' hulls.

### 17. Nothing is older than its invention
*Tested.* Electric scooters 10 years, plastic 75, shopping trolleys 90, bicycles 140. An amphora is at least 1300 years old.

*Source:* general knowledge.

## People

### 18. Every thing has a reason to be there
*Tested.* What comes from land (bicycles, trolleys, scooters, cars, road signs) lies only where people stand above the water: harbour, marina, canal, pier. What fell off a wreck or a pier lies within [15](#fell_m) m of it. What the water carried there is light enough to be carried.

*Source:* Sherow and others 2022: piers are hotspots of litter.

### 19. Open seabed is nearly empty, a harbour is not
*Tested.* On an open coast and offshore at most [10](#open_litter) lost things to a hectare, which is 4 on this map, besides wrecks, what was built and what was asked for. Harbours hold a hundred times more, so fill them as far as the level of detail allows.

*Source:* Pham and others 2014: 0.4 to 9.7 items a hectare on two European shelves. A survey of harbours in Germany and North Africa (Applied Sciences 2023): 0.1 to 0.7 items a square metre.

### 20. Known things have their real size
*Tested.* Within [25](#size_off) % of what such things measure. Data cables are 0.015 to 0.06 m thick, power cables 0.06 to 0.3 m, ropes 0.008 to 0.1 m, chains 0.02 to 0.25 m, pipes 0.03 to 1.6 m.

*Why:* a robot that learned a bicycle of 3 m does not find the real one.

*Source:* International Cable Protection Committee for the cables, general knowledge for the rest.

### 21. Light things do not stay in strong water
*Tested.* If the strongest water of the month could push it along, it is heavier, or at least [0.3](#held) under the bed.

*Source:* drag against friction, with a drag coefficient of [1](#drag) and a friction of [0.5](#friction).

## Shape, wish and sonar

### 22. Parts touch, and things do not pass through each other
*Tested.* No gap over [3](#gap_cm) cm, or a hundredth of its length, between the parts of one thing. Placed things share at most [30](#overlap) % of their skin.

### 23. What was asked for is there
*Tested.* In the number asked, at the depth asked, and the first thing within [14](#middle_m) m of the middle.

### 24. The main thing stands out, and the bed is free
*Tested.* It rises at least [0.2](#main_up) m above the bed or echoes at least [3](#main_db) dB more. At least [67](#free) % of the bed is free.

*Why:* the seabed is there to test how a robot sees and finds its way.

## Nature

What makes a seabed look real to a sonar. The numbers of 25, 28 and 29 are measured on two multibeam surveys and three sonar mosaics of real places.

### 25. No ground is smooth
*Set and tested.* Two points a metre apart differ in height by [4.5](#rough_shut) cm in a harbour, a marina or a canal, by [3](#rough_near) cm at a pier, in a fjord, a river mouth or on rock, and by [2](#rough_open) cm on open sand. Over $x$ metres it is $x^{0.67}$ times that.

*Why:* a smooth bed gives a clean, straight first echo, which no real ping has.

*Source:* measured on multibeam surveys of a marina and a port near Copenhagen, on the ground between the weed: 4.0 and 4.3 cm. Spectra of seabed roughness from other places give exponents from 0.25 to 0.75 (Jackson and Richardson 2007). The other two values are our estimates.

### 26. Many small stones, few large ones
*Set.* Of the stones in a field, the number larger than $D$ falls as $D^{-p}$ with $p$ = [2.6](#stone_power). They lie a tenth to a half in the ground, closer together here and further apart there. In a dense field brown weed grows on the stones, and little between them. *Tested.* What is called a stone reef has stones on at least [25](#reef_cover) % of the ground in its middle.

*Source:* in Denmark a stone reef is a place where stones cover at least 25 % of the core, and 10 to 25 % around it (Aarhus University, guide M14). The law of the sizes is our choice. Sizes in geoscience often follow such a law, with $p$ from about 1.4 to more than 3 (a review of 2018). The boulders of the Great Belt were counted by Ditlevsen (2006), and in the German Baltic a dense field holds up to 22 of them on 100 m² (Frontiers in Remote Sensing 2026).

### 27. Weed closes into clumps with sharp edges, as tall as its kind
*Set.* Eelgrass about 0.45 m, kelp 0.9, bladderwrack 0.5, string weed 1.3, turf 0.12. Less where the light ends, and less where waves of more than 0.3 m pull at it. Where weed grows, the plants touch each other. Clumps of every size up to 12 m run into each other, they end within 20 cm, and the ground between them is bare. String weed stands in bunches of about five threads, and each thread has about eight pieces that echo. A fifth of these, and a quarter of the pieces of bladderwrack, are filled with gas, but not on a coast with waves over 1 m. *Tested:* at most [1.6](#weed_tall) times as tall as its kind.

*Why:* the sonar hears each plant: bright dashes in front of the bed, and a dark strip behind. A leaf shines only when it faces the sonar, and a thin one is about 16 dB fainter at 900 kHz than at 2.25 MHz. A gas bladder is a small round mirror: it is as bright at both, and stays bright from one ping to the next.

*How good:* a seabed made from "the bottom of a marina, thick weed in clumps" was measured like a survey, with 17 numbers for its shape. It is 0.31 away from the real survey of a marina. Before this rule, when the plants were spread evenly, it was 0.99. The survey of a port is 0.70 away from that of the marina, and one half of the marina 0.22 from its other half.

*Source:* measured on two multibeam surveys near Copenhagen: in the clumps the weed is 0.49 m high on average, and a square metre of clump has 5.5 to 5.9 m of edge. The heights of the species are general knowledge. In the Finnish archipelago the tallest bladderwrack stands where it is sheltered (Marine Biology, 1999), and on exposed coasts it usually has no bladders (MarLIN). Threads and bladders were fitted on real pings of one day: there 40 % of the bright dots before the bed stay from ping to ping at 900 kHz, and 8 % at 2.25 MHz.

### 28. The echo changes from patch to patch
*Set.* By [4.5](#patchy_db) dB, in patches from 0.5 to 5 m. On each square metre of sand some 300 shells, stone edges and ripple crests shine when they look at the sonar, fewer on mud and more on gravel. At 900 kHz they are 8 dB fainter than at 2.25 MHz, as small flat mirrors are.

*Why:* without patches the bed is one even grey. A real ping is not.

*Source:* real pings of one day near Copenhagen fit best with 6.6 dB at 2.25 MHz and with 0.8 dB at 900 kHz. We took a value between. Mosaics, where every place is the mean of many looks, show 1.8 to 2.9 dB. The shining faces are our choice: in our test of realism they are worth almost nothing.

### 29. Where light reaches a harbour bed, little of it is bare
*Tested.* At least [25](#alive) % of the ground carries something taller than 10 cm: weed, stones, mussels, lost things.

*Source:* measured on the same two surveys: 41 % and 29 %.

## What belongs where

**City harbour.** Mud or silt, uneven, with anchor scars. Where light reaches the bed, bladderwrack, string weed and turf on every stone and on the lost things. Most things lie within 5 m of the quay, because people throw them in: bicycles, tyres that were fenders, shopping trolleys, scooters, barrels, pallets, bottles, bricks. Shells and mussels under the quay. Ropes and chains on the bed.

**Open sand.** Ripples, long low hills, shell patches, few things. One or two lost pots or an anchor is enough.

**Rocky shore, stone reef.** Rock or gravel, boulders from 0.2 to 2 m that hide a third to a half of the ground, bladderwrack in the shallow part, kelp and string weed below, turf in between, sand in the gaps. Often on a slope.

**Eelgrass meadow.** Sand, eelgrass over 40 to 80 % of large patches, bare paths and anchor scars between.

**Wreck.** Settled on its keel or leaning 10 to 40 degrees, partly buried, its lightest parts gone. Broken pieces, cargo and rigging lie down the current and on the side it leans to. A steel wreck keeps its shape for decades, with holes and a collapsed deckhouse. A wooden one is a mound with its cargo, except where the water is nearly fresh. The load tells the age: amphorae, stone, coal, cars.

**Cable or pipe.** In a trench 0.5 to 2 m wide and 0.1 to 0.4 m deep, sometimes under stones or concrete mattresses, sometimes free above a hollow. Give trench and line the same points. A dragged anchor leaves a furrow 0.5 to 3 m wide that runs across it and pulls it sideways.

**Pier, piles, wind turbine.** Piles stand in rows 3 to 5 m apart, driven into the bed. Mussels and dropped tools below. A turbine pile is 4 to 8 m wide, with a ring of stones around its foot.

**Fishing ground.** Trawl scars, lost pots, a net caught on a stone, ropes.

## The laws

For people. The computer has them in `sense.py`.

$d$ is the grain, $s$ the density of sand over that of water, $\nu$ the viscosity, $U$ the current. Under waves, $U_w$ is the speed of the water at the bed, $A$ how far it swings and $T$ the period. $\theta$ is the pull of the water on a grain compared with its weight. The sand moves when $\theta > \theta_{cr}$:

$$D_* = \left[\frac{g(s-1)}{\nu^2}\right]^{1/3} d$$

$$\theta_{cr} = \frac{0.30}{1+1.2\,D_*} + 0.055\left(1-e^{-0.020\,D_*}\right)$$

**A. Ripples of a current,** full below $\theta = 1.66\,D_*^{-1.3}$, gone above $2.26\,D_*^{-1.3}$. Height and length:

$$\eta = 202\,d\,D_*^{-0.554}$$

$$\lambda = d\left(500 + 1881\,D_*^{-1.5}\right)$$

**B. Ripples of waves,** with $\Delta = A/d$. Length and height:

$$\lambda = \frac{A}{1 + 1.87\cdot10^{-3}\,\Delta\left(1-e^{-(2.0\cdot10^{-4}\Delta)^{1.5}}\right)}$$

$$\eta = 0.15\left(1-e^{-(5000/\Delta)^{3.5}}\right)\lambda$$

**C. Hollows** around a thing that is $D$ wide and stands $h$ out of the bed. The deeper of the two counts, the first from the current, the second from waves with $KC = U_wT/D$ above 6, and never more than $h$:

$$S = 1.3\,D\left(1-e^{-1.2h/D}\right)^{0.7}\,\min\left(1,\;2\sqrt{\theta/\theta_{cr}}-1\right)$$

$$S = 1.3\,D\left(1-e^{-1.2h/D}\right)^{0.7}\left(1-e^{-0.03(KC-6)}\right)$$

**D. Growth** after $t$ years, as a share of the skin:

$$g = 0.9\left(1-e^{-t/2.5}\right)$$

## Sources

Read in full or in the part that is used:

- [Krämer and Winter 2016](https://doi.org/10.5194/os-12-1221-2016), which gives and tests the ripple formulas of Soulsby, Whitehouse and Marten
- [Appelqvist and others 2015](https://doi.org/10.1371/journal.pone.0119217), the salt that the shipworm needs (PubMed Central)
- [Borges and others 2014](https://doi.org/10.1186/1742-9994-11-13), shipworms of Europe, from 7 psu (PubMed Central)
- [Pham and others 2014](https://doi.org/10.1371/journal.pone.0095839), litter on the European seabed (PubMed Central)

Not read in full, so check the number before you quote it:

- [Wentworth 1922](https://doi.org/10.1086/622910), grain sizes
- [Soulsby 1997](https://doi.org/10.1680/doms.25844), start of motion
- [Soulsby, Whitehouse and Marten 2012](https://doi.org/10.1016/j.csr.2012.02.016), ripples
- [Sumer and Fredsøe 2002](https://doi.org/10.1142/4942), hollows; for low things *Scour development around truncated cylinders*, in the library of the ISSMGE
- Friedrichs, Rennie and Brandt 2016, *Self-burial of objects on sandy beds by scour*, 761 observations
- [Nielsen and others 2002](https://doi.org/10.1007/BF02691349), how deep eelgrass and brown weed grow in Danish waters
- ERDC/EL SR-21-6 (2021), what eelgrass needs
- [Brinkman and others 2002](https://doi.org/10.1007/s10152-001-0093-8) and MarLIN habitat 36, mussel beds
- Kerckhof, Rumes and Degraer 2019, ten years of growth on wind turbines
- [Bruns and others 2023](https://doi.org/10.3389/feart.2023.1233163), trawl marks in the North Sea
- University of Gothenburg 2010, a large bare wooden wreck can be gone in ten years
- [Glover 2024](https://doi.org/10.1007/978-3-031-57960-8_4), rust on steel wrecks
- [Sherow and others 2022](https://doi.org/10.1371/journal.pone.0274512), piers and litter
- Applied Sciences, October 2023, litter in marinas and harbours
- International Cable Protection Committee, sizes of cables
- Jackson and Richardson 2007, *High-Frequency Seafloor Acoustics*, spectra of roughness, as cited in [arXiv:2106.05909](https://arxiv.org/abs/2106.05909)
- *Power-law size distributions in geoscience revisited*, [arXiv:1810.07868](https://arxiv.org/abs/1810.07868)
- Ditlevsen 2006, *A story about distributions of dimensions and locations of boulders*, Probabilistic Engineering Mechanics 21, the Great Belt
- [Aarhus University, guide M14](https://ecos.au.dk/fileadmin/ecos/Fagdatacentre/Marin/TA_M14__Makroalger_og_bundfauna_paa_sten-_og_boblerev_ver1.pdf), in Danish, what a stone reef is
- [Boulders of the German Baltic, 2026](https://doi.org/10.3389/frsen.2026.1672398), how many there are
- [Marine Biology, 1999](https://doi.org/10.1007/s002270050532), how bladderwrack grows with more and less waves in the Finnish archipelago
- [MarLIN, bladderwrack](https://www.marlin.ac.uk/species/detail/1330), its bladders and its height
