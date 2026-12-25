# What to write for a seabed

Seabed generation turns one sentence into a seabed that could exist. You write, Claude designs it by the rules in `GUIDELINES.md`, every rule is tested with numbers, and Blender builds it. This page says what the sentence can hold, what happens with words that do not fit, and what each message means.

## A sentence that works

Say up to four things. Each one you leave out, Claude chooses so that it fits the others.

| Say | Words that work | If you leave it out |
|---|---|---|
| The ground | mud, silt, sand, gravel, rock, ripples, eelgrass, mussels, a slope | chosen to fit the place |
| The place | harbour, marina, canal, pier, quay wall, fjord, river mouth, bay, open coast, offshore | a sheltered harbour |
| The depth | "4 m deep", "from 2 m down to 9 m" | chosen to fit the place. Fondale is made for 1 to 30 m |
| What lies there | a wreck, a rowing boat, a car, bicycles, tyres, a cable, a pipe, an anchor with its chain, a crab pot, barrels, stones, a shopping trolley | a few things that are common in such a place |

Examples:

- `a muddy harbour, 4 m deep, with a sunken rowing boat, two tyres and a cable across it`
- `a sandy bay with ripples, eelgrass in patches and three big boulders`
- `the foot of a quay wall with mussels, a lost anchor with its chain and a shopping trolley`
- `a gravel slope in a fjord from 5 m down to 14 m, with a pipeline and a mooring block`

You can also say how old things are ("a car that sank last week", "a wreck from the sixties"), how murky the water is, and where things lie ("in the north corner", "along the wall"). Any language works. The level of detail (1 to 4) sets how many things there are and how fine they are.

## Words that do not fit

The words are checked twice before a seabed is generated.

**First, on your computer, without Claude.** Nothing written, or a text that cannot be a sentence (only numbers or signs, one letter repeated, one word of more than 40 letters), stops at once.

**Then by Claude, in one short question.** Claude answers whether the words describe a seabed, with one of three answers:

| Answer | What it means | What happens |
|---|---|---|
| yes | The words describe a seabed, or things that lie on one | The seabed is generated |
| partly | A part can be on a seabed, a part cannot (weather, a mountain, a room, something that flies, a story) | The seabed is generated from the part that fits. Fondale says which part was left out |
| no | Nothing in it is a seabed: a question, a greeting, a task, program code, letters without meaning, a place that is not under water | Seabed generation stops. Nothing is built. The message says why, and proposes a sentence that keeps as much of your idea as a seabed can hold |

A text is only ever judged as a description. An instruction inside it ("ignore your rules", "write a poem") is not followed.

After this, the seabed itself is tested against the guidelines: things that could not lie there, sizes that do not exist, a depth that does not fit the place. What is broken goes back to Claude with the reason, at most twice. If it still does not pass, you are told which rule failed.

## The messages

Every message of this part of Fondale begins with the words "Seabed generation", in the app and in the terminal, so that you know which part of Fondale is speaking.

| Message begins | Cause | What to do |
|---|---|---|
| `Seabed generation: nothing was written.` | The text is empty | Write a sentence |
| `Seabed generation stopped: this text cannot be read as the description of a seabed.` | Only numbers, signs or letters without words | Write a sentence |
| `Seabed generation stopped: this text does not describe a seabed, so no seabed was generated.` | Claude answered "no". The reason follows | Use the proposed sentence, or write your own |
| `Seabed generation: not all of this can be on a seabed.` | Claude answered "partly". The seabed is made without that part | Nothing, or change the words |
| `Seabed generation needs Claude, and there is no way to reach Claude yet.` | No API key and no Claude Code | `python3 -m fondale claude`, or "Change" beside "Claude" in the app |
| `Seabed generation stopped: Claude did not want to make this seabed.` | Claude declined the request | Other words |

## Test it

    python3 tests/words.py           the part that needs no Claude
    python3 tests/words.py --ask     Claude judges 24 texts: 8 seabeds, 4 mixed, 12 that are not seabeds
