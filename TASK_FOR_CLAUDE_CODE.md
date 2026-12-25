# Task for Claude Code: get Fondale running on this computer, repair it, and leave results

Fondale turns words into a seabed (Claude writes a recipe, Blender builds it) and sails a boat with a forward-looking sonar over it, in a Unity app or in the browser. It should run on Linux, Mac and Windows. Another Claude, in my claude.ai chat, wrote it on a cloud machine that has no Unity and no key for the Claude API. So three things have never been run: the Unity project in the real Unity, the real Claude writing a recipe, and `start.py` on a Mac or on Windows. The rest was tested on Linux. You are the first to run these. That Claude will test your results later.

Read `README.md` first. Then do the steps in order and tell me in one line when each is done.

## Rules

- Never invent a result. If something does not work, write what happened.
- Change the code that is there and keep it short. Add no new layers, packages or files unless nothing else works.
- Everything the app shows: British spelling, no em dashes, plain words.
- My key for the Claude API stays in this computer's store of passwords. Never print it, read it out or copy it. If there is none, ask me to run `python3 start.py key` in my own terminal.
- Start with `git init && git add -A && git commit -qm "as delivered"`, so that your changes can be read later.

## 1. Set up and build

Run `python3 start.py` (Windows: `py start.py`). It prepares everything and opens Fondale: the Unity app if this computer has Unity 6, otherwise the browser version, which keeps the terminal busy. If Unity does not build the app, read `unity_build.log`, repair the scripts in `unity/Assets/Fondale`, and run it again. So far they were compiled only against a stand-in for Unity 6000.7.1f1, so a wrong name or a missing module in `unity/Packages/manifest.json` is the likeliest trouble. If the log speaks of a licence, ask me to open Unity Hub and sign in.

## 2. Let it sail and look at it

**With Unity:** run `python3 start.py trial`. The app sails by itself for a few minutes, photographs its window five times and writes `trial/report.txt`. **Without Unity:** open the browser version, go through the three tabs by hand and take the same pictures. Look at every picture yourself:

1. `open`: the Plan tab. Three tabs on top, seabed, sonar and path on the left, one orange button, the seabed from above on the right, lit and with things on it, not pink and not black. No text cut off or on top of other text.
2. `plan`: a drawn path with six points.
3. `mission`: the boat from behind, its beam, the tracks on the ground, and the sonar picture beside it: a grainy seabed with dark shadows behind things. What is left in the picture is left of the boat.
4. `results`: three numbers, what it found, and the map that the sonar drew.
5. `settings`: another sonar, and "More settings" open.

Repair what is wrong and repeat until the report says 0 errors and the pictures look right. Then use it by hand once, as I would: draw a path, move a point, sail, turn the view, change the sonar's tilt and range.

## 3. The real Claude writes seabeds

Needs the key, or Claude Code signed in. In this folder, after `. .venv/bin/activate` (Windows: `.venv\Scripts\activate`):

```
python seabed/make.py "a muddy harbour in Copenhagen with a sunken car, bicycles and shopping trolleys next to a quay wall" --detail 1
```

and the same words with `--detail 2`, `3` and `4`. Then at detail 3:

- a Roman wreck with amphorae on rippled sand, seagrass around it
- the foot of an offshore wind turbine with its ring of stones and the cable that leaves it
- an old wooden pier with mussels, lost crab pots and a sunken ladder

For each, note the seconds and the cost that it prints, and look at `preview.jpg` in its folder in `worlds/`. Does it show what the words say? Is anything floating, broken or the wrong size? Does the Plan tab say that it makes sense, and do you agree? If the same fault comes back, improve `seabed/GUIDELINES.md` or `seabed/SEABED.md`, not the code, make that seabed again, and write down what you changed and whether it helped. Stop when the whole of this step has cost 5 dollars.

Open one of them in the app, sail over it and take a picture of the window.

## 4. Numbers

```
python tests/physics.py > physics.txt
python tests/speed.py
python tests/guidelines.py > guidelines.txt
python tests/guidelines.py --ask 5 >> guidelines.txt
```

The third must end with 0 failures. The fourth asks Claude for 15 seabeds, five wishes in three ways, for about 3 dollars by estimate. Copy its table into the report as it is, also if the guidelines do not help.

## 5. Report

Write `report.md`, at most one page: which computer and system, what works, what does not, each repair in one line, a table of the seabeds with words, detail, seconds, cost and your honest judgement of the picture, and what you would improve first. Then:

```
git diff > changes.patch
zip -qr fondale_results.zip report.md changes.patch trial physics.txt guidelines.txt speed_fondale.json trial_guidelines $(for w in worlds/*/; do echo $w/recipe.json $w/asked.json $w/world.json $w/preview.jpg; done)
```

It should stay under 30 MB. Tell me to upload `fondale_results.zip` to the chat.
