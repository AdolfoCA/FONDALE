# Fondale

You write what the seabed should be. Claude designs it, Blender builds it, and a boat or an AUV with a forward-looking sonar goes over it, along the path you draw, while its SLAM tries to know where it is.

    your words  →  Claude writes a recipe, following seabed/GUIDELINES.md
                →  every guideline is tested, and Claude repairs what does not make sense
                →  Blender shapes the ground and drops the things, with real physics
                →  the app shows the seabed, you draw the path and choose the sonar
                →  our C engine makes each sonar picture and runs the SLAM

## Start it, on Linux, Mac or Windows

In a terminal, in this folder:

    python3 start.py          on Windows: py start.py

The first time it prepares everything: Python, the sonar engine, your Claude key, the example seabeds with your Blender, and the app with your Unity. After that the same line only opens Fondale.

| You need | Where it comes from |
|---|---|
| Python 3.10 or newer | Linux: `sudo apt install python3-venv gcc`. Mac: `brew install python@3.13` and `xcode-select --install`. Windows: python.org |
| Blender, for new seabeds | `start.py` fetches it from blender.org if it is not there, about 400 MB, without a password |
| Unity 6, for the Unity app | Unity Hub, opened and signed in once |

**Without Unity** Fondale opens in your browser, with the same three tabs, the same engine and the same seabeds. `python3 start.py browser` opens that one also when the Unity app is there.

**For the other systems.** `python3 start.py build linux windows` builds the Unity app for them too, if your Unity has their modules (Unity Hub, Installs, the wheel, Add modules, Build Support with Mono). Copy this whole folder to the other computer and run `start.py` there once. A Mac app can only be built on a Mac.

**Claude.** Seabed generation needs an API key from platform.claude.com or your Claude subscription. `start.py` asks for the key once and puts it into your computer's own store of passwords, never into this folder or the app. The section "Claude: an API key or your subscription" below has every way.

`python3 start.py trial` lets the Unity app sail by itself and photograph its own window, a quick check that all is well. To let Claude Code do the whole set-up and repair what does not fit your computer, open it in this folder and say: *Read TASK_FOR_CLAUDE_CODE.md and do everything in it.*

## One file for a whole run

A configuration file holds everything of a run: the seabed (one that is built, or a sentence from which it is generated), the path, the vehicle, the sonar, and how ROS 2 is reached. `config/example.yaml` explains every line.

    python3 -m fondale launch config/example.yaml            sails it and sends everything into ROS 2, only in the terminal
    python3 -m fondale launch config/example.yaml --check    reads the file and says what it would do
    python3 -m fondale launch config/example.yaml --gui      opens the app, with the file's ROS 2 settings

| Part | What it sets |
|---|---|
| `seabed` | `folder`, a seabed that is built, or `words`, a sentence for the seabed generation, with `detail` and `model` |
| `path`, `vehicle` | the points in metres, the speed, USV or AUV, height over the bed, waves |
| `sonar` | `type` (one of `python3 -m fondale sonars`), `ping_rate`, range, tilt, size of the picture, and the maker's own `settings` |
| `ros2` | `domain_id`, `namespace`, `rmw` (Fast DDS or Cyclone DDS), `interface` (one network card), `localhost_only`, `time_factor`, `imu_rate`, `pose_rate`, the name of every topic, `reliability`, `wait_for_start`, `steer` |
| `run` | `gui`, `port`, or `bag` to write a ROS 2 bag and stop |

A wrong line stops the run before it starts, with the name of the key and what would be right. In the app the same settings are under **ROS 2** in the Plan tab. **Start it in ROS 2** streams the planned mission, and **Save this plan as a config file** writes it into `config/`, so that the same run can be started from a terminal.

The rates are in the time of the mission, which `/clock` gives. `time_factor: 2` runs it twice as fast if the computer can. `python3 tests/ros2.py` checks all of this in a ROS 2 that is running: the domain, the namespace, a new topic name and the three rates.

## In Docker, with ROS 2 Humble

    cp docker/fondale.env.example docker/fondale.env          then put your key or token into it
    docker compose -f docker/compose.yaml build               once, about ten minutes
    docker compose -f docker/compose.yaml run --rm fondale examples     once: builds the example seabeds
    docker compose -f docker/compose.yaml up                  the app, at http://localhost:8765
    docker compose -f docker/compose.yaml run --rm fondale launch config/example.yaml     only the terminal

The image holds ROS 2 Humble, the sonar message `marine_acoustic_msgs`, both middlewares, Blender, Claude Code and Fondale. Seabeds, missions and configuration files stay on your computer, in `worlds/`, `missions/` and `config/`. `docker/README.md` says the rest: your own user, the network, a Mac or Windows.

## Claude: an API key or your subscription

Seabed generation asks Claude. `python3 -m fondale claude` says which way Fondale would take now. There are three, and the first that is there is taken:

1. **An API key** from platform.claude.com. `python3 -m fondale claude key` puts it into your computer's own store of passwords (keychain, GNOME Keyring or KWallet, Windows Credential Manager). Or set `ANTHROPIC_API_KEY`, or `ANTHROPIC_API_KEY_FILE` with the path of a file that holds only the key.
2. **Your subscription** (Pro, Max, Ultra, Team): install Claude Code and sign in once by running `claude`. Seabeds then count towards your plan's limits.
3. **Your subscription in Docker or on a server:** run `claude setup-token` on your own computer and give what it prints as `CLAUDE_CODE_OAUTH_TOKEN`, with `FONDALE_CLAUDE=subscription`.

In the app, **Change** beside "Claude" in the Plan tab does the same: paste a key or a token, or choose your subscription. `FONDALE_CLAUDE=subscription` takes the subscription even when a key is there. A key or token is never written into a configuration file, a mission, a seabed or this folder.

## What you can write

One sentence about a seabed: the ground, the place, the depth, what lies there. `seabed/WHAT_TO_WRITE.md` has the words that work and examples, and the app shows them under **What can I write?**

Words are checked before a seabed is generated. A text that is not about a seabed stops with a message that begins with "Seabed generation", says why, and proposes a sentence that keeps as much of the idea as a seabed can hold. If only a part cannot be on a seabed, that part is left out and Fondale says which. `python3 tests/words.py` tests this.

## The three tabs

**Plan.** 1, the seabed: write it in words and press **Make this seabed**, or choose one. 2, the sonar: one of 44. 3, the vehicle: a USV at the surface, or an AUV that goes up and down. 4, the path: a ready one, or click on the chart to add points, drag a point to move it, click it to take it away. Then **Start the mission**, or **Start it in ROS 2** to stream it to your own nodes. Under **More settings**: the sonar's tilt and range, the boat's height above the bed, the water, and the buttons to change a seabed with words or by hand in Blender.

**The AUV** keeps the height you set over the bed and what stands on it, so it rises and sinks with the ground. The small picture shows its dive from the side: drag a point of the path up or down to give it a depth of its own, and the AUV goes from depth to depth instead. It heaves at 0.35 m/s at most, stays 0.8 m off the bed and 0.3 m under the surface, and feels less of the waves the deeper it is. **Follow the bed again** takes your depths away.

**Mission.** The boat or the AUV sails, and the sonar picture is computed as it goes, at real speed, four times faster, or as fast as the computer can. **Stop** is a pause: **Go on** sails on from the same place, **Start again** begins anew. A changed path, seabed, sonar or vehicle also begins anew. Drag to turn the view, Shift and drag to slide, scroll to zoom.

**Sonar settings,** under the sonar's picture, opens what can be turned on that sonar, with the names its maker uses. An Oculus or a Gemini has gain, Gain Assist and gamma; a BlueView has gain, TVG slope, sensitivity, intensity, gamma and smoothing; the others have gain, TVG slope and gamma. All take a speed of sound, which may be wrong, as at sea. The settings work while the boat sails, and each sonar keeps its own. In a mission file they are for instance `"knobs": {"gamma": 0.5, "gain": 60}`.

**Results.** How far the robot was from where it believed it was, the same if it had never recognised a place, what it found, and the map it drew. White is the real path, orange the one it believed. **Save as a ROS 2 bag** writes the mission for BRINA into `missions/`.

## The guidelines

`seabed/GUIDELINES.md` holds 29 rules for a seabed that could exist: how ripples follow from grain and water, how deep eelgrass gets light, what the shipworm leaves of a wreck, how fast thin steel rusts, what people throw in and where. Each has its reason and its source.

1. **Claude chooses the causes:** the place, the grain, the current and waves, the light, the salt, and for every thing how long it has lain there and how it came.
2. **The consequences follow by law:** ripples, hollows, burial and growth are worked out with published formulas.
3. **Every rule is tested with numbers** before Blender starts. What is broken goes back to Claude with the reason, at most twice.

The Plan tab then says for instance *Makes sense: all 29 guidelines hold*. Click on it to read why the seabed looks as it does, or what is still broken.

Claude and the test read the same file. The numbers in it that are links are the limits of the test: change one, and both follow. `seabed/SEABED.md` tells Claude how to fill in the form. Its last section, House rules, is yours: write what every seabed should or should not have.

`python tests/guidelines.py` tests the test: 57 mistakes made on purpose must each be caught. With `--ask 10` it asks Claude for ten seabeds in three ways, with the form alone, with the guidelines to read, and with everything, and counts the broken rules. That alone goes round in a circle, so `--pictures` then builds them all and mixes the pictures, for divers and geologists to mark without knowing which is which, and `--judged` reads their marks.

**Detail** goes from 1 to 4: Sketch, Normal, Rich, Full. It sets how many things there are, how many parts each has, how fine the ground is and how long Claude may think. The app shows what each seabed cost.

## The same without the app

In the terminal, in this folder, after `. .venv/bin/activate` (Windows: `.venv\Scripts\activate`):

| Command | What it does |
|---|---|
| `python seabed/make.py "a wreck with amphorae" --detail 3` | makes a seabed in `worlds/` |
| `python seabed/make.py "turn the wreck on its side" --change worlds/NAME` | makes a changed one |
| `python seabed/make.py --again worlds/NAME` | takes over what you changed in Blender |
| `python seabed/make.py --recipe worlds/NAME/recipe.json --out pictures` | builds the same seabed again with its underwater picture, which takes some minutes |
| `python seabed/survey.py POINTS.csv --name "Mission G"` | turns what a sonar measured into a seabed, see below |
| `python -m fondale run missions/NAME.json` | sails a mission and compares four ways of recognising places |
| `python -m fondale bag missions/NAME.json out.mcap` | writes it as a ROS 2 bag |
| `python -m fondale live missions/NAME.json` | sails it inside a ROS 2 that is running, so that your own algorithm works on it, see below |
| `python -m fondale launch config/NAME.yaml` | a whole run from one configuration file: seabed, path, sonar and the ROS 2 network |
| `python -m fondale examples` | builds the example seabeds that are missing |
| `python -m fondale claude` | how seabed generation reaches Claude: API key or subscription |
| `python -m fondale what BAG --at X Y` | says what lies at a place of a recording, see below |
| `python -m fondale sonars` | lists the sonars |
| `python -m fondale app` | opens Fondale in the browser |
| `python tests/realism.py BAG` | tests how real the simulated pings look, against a recording of yours |
| `python tests/physics.py` | checks the sonar against theory |
| `python tests/settings.py` | checks gain, TVG, gamma and the other settings against theory |
| `python tests/guidelines.py` | checks that the guidelines catch what is wrong |
| `python tests/words.py` | checks that words which are not a seabed are stopped, with the right message |
| `python tests/ros2.py` | checks domain, namespace, topic names and rates in a ROS 2 that is running |
| `python tests/speed.py` | how long a picture takes on this machine |

## Together with your own ROS 2 program

    python3 -m fondale live missions/NAME.json

`python3 -m fondale launch config/NAME.yaml` does the same from a configuration file, which also sets the ROS 2 domain, the namespace, the middleware, the network card, the topic names and the rates (see "One file for a whole run"). `live` takes the ROS 2 of the terminal as it is.

Run this in a terminal where ROS 2 works, for instance inside your container, with this folder mounted (`docker run -it --net=host -v ~/fondale:/fondale YOUR_IMAGE`, then `cd /fondale`). The simplest is the container in which your algorithm runs. It needs `numpy` and `scipy` there (on a Mac with Apple silicon `gcc` too), and `marine_acoustic_msgs` for the sonar message. It was tested with ROS 2 Humble.

The mission runs in real time and sends the topics of the table "The bag" below, plus `/clock`, `/tf` and `/fondale/picture`, the sonar picture as the app shows it, for RViz or Foxglove. Give your own nodes `use_sim_time:=true`. On two processor cores without a graphics card it keeps real time with 768 beams at 10 pings a second. `--rate 2` is twice as fast if the computer can, `--rate 0` as fast as it can, `--rate 0.5` half as fast; `--wait` waits until you call `/fondale/start`.

**The sonar can be changed while it runs.** Every setting is a parameter of the node `/fondale` and holds from the next ping on:

    ros2 param list /fondale
    ros2 param set /fondale range_max 8.0
    ros2 param set /fondale gain 6.0
    ros2 param set /fondale sonar oculus750

| Parameter | What |
|---|---|
| `sonar` | another sonar, by its name (`python -m fondale sonars`). It begins with its own settings |
| `range_min`, `range_max`, `tilt` | how near and far it looks (m), how far down (degrees) |
| `beams`, `ranges`, `ping_rate` | size of the picture, pings a second |
| `gain`, `tvg`, `gamma` and more | what the maker of this sonar lets you turn. `ros2 param describe /fondale gain` says what it does and from where to where it goes |
| `rate` | speed of time |

Your own program does the same with the service `/fondale/set_parameters`; `/fondale/set_parameters_atomically` changes several at once. `tests/ros2_example.py` shows it in 30 lines. `/fondale/stop`, `/fondale/start` and `/fondale/restart` (std_srvs/Trigger) hold the mission, let it go on, and begin again.

**Your program can steer.** With `--steer` the boat leaves the path of the mission and follows `/cmd_vel`: `linear.x` ahead (m/s), `angular.z` to the left (rad/s), and for an AUV `linear.z` upwards. It starts where the mission starts.

## A seabed from your own sonar

`python seabed/survey.py POINTS.csv --name "Mission G"` goes the other way: from a recording to a seabed in Blender. POINTS holds the first echoes as BRINA's leading edge gives them, one to a line: x, y, z in metres and, if you have it, the echo in dB. Ready maps work too, as an `.npz` with `z`, `stand` (how high things stand on the bed), `solid` (1 where they throw a shadow), `echo` (dB over the usual) and `known`, on cells of 10 cm.

The app takes the part of 76 by 56 m that was seen most. Depth, height and echo go to their measured places. What is finer than the map is made up: grains, small stones, single plants. From the points alone the depth of the bed is good (half of Mission G within 10 cm of the multibeam), but what stands on it is not known. That needs the maps.

A map does not say how many plants there are, nor how loud the bare bed is. Two numbers set that: `--thin` (share of the plants of a full meadow, .15) and `--echo` (dB, -20). Change them until a ping over the seabed is as loud as a real one. If you know the kind of weed, name it: `--plants seagrass`.

Quay, piles and decks can come from a LiDAR: `--built BUILT.npz`. It holds `v` (corners: metres from the south-west corner of the maps, and height over the middle of the bed), `f` (four corners to a face) and, for every part, `names`, `stuff` (a material such as `rust` or `treated wood`), `heard` (1 under water, 0 above it), `nv` and `nf` (how many corners and faces it has). The sonar hears only what is under water.

## What lies there?

`python -m fondale what missionA.mcap --ref missionA_ref.txt --at 35.7 -11.3` looks at one place of a recording. X and Y are metres in the frame of the reference track. More to look at is welcome: `--pictures satellite.png lidar.png camera.jpg`.

1. It takes every ping that sees the place. The first echoes tell how deep the bed lies there.
2. From these pings alone it builds a 3D model: each point of space is looked up in all of them. Where they agree, something is.
3. Claude sees the model, some of the pings, a map of the surroundings made from many pings, and your pictures. It names four or five things that could lie there and builds each one from simple parts. This sends these pictures to Claude, with your API key or through Claude Code.
4. Fondale hears each of them from where the boat was and changes place, turn, size and loudness until the pings fit. How well they fit, and how likely Claude found it, give its probability.
   Each pass of the boat may move a little as well. So the thing becomes a landmark that puts the track right, and with the better track the 3D model is built again.
5. The form of the best one is laid on the 3D model. With few looks that is nearer to the truth than the pings alone.
6. The next look should come from the side that is farthest from all looks so far. A small network that learnt in Fondale where to look did better on real pings for the second and third look, but not later, and only for things on a turntable. So here the simple rule stays.

To try it without a recording of your own (a rowing boat lies in the weed of the harbour that comes with Fondale):

    python -m fondale bag missions/round_the_rowing_boat.json boat.mcap --hz 3
    python -m fondale what boat.mcap --at 38 29

It takes one to three minutes and writes `what/X_Y/report.html`, with the model in `model.npz` and all numbers in `answer.json`. With `--list` it works without Claude: then Fondale's own twenty things are the candidates. `--size 1.3` is half the width of the place in metres, `--pings 8` how many pings are compared.

How good is it? On a simulated mission over uneven sand with fifteen things, heard by a BlueView at 900 kHz from 7 to 11 m away, it named 11 right among twenty kinds with eight looks, and 13 were among the first three. There the list holds the very same forms as the seabed, so this is the best case. In the weed of the harbour 7 of 12 were right, and 9 among the first three. On 22 real things on a turntable (Marine Debris data set, ARIS Explorer 3000), with 19 kinds to choose from, the first name was right for 10 and the right one was among the first three for 15. Two looks with a candidate laid on them gave a model as good as four looks without; from the fifth look on the candidate hardly helps any more. So take the name as a proposal and the 3D form as a measurement.

The track need not be perfect: every pass of the boat may lie wrong by some decimetres, 35 cm at most. It is only touched when the 3D model gets clearer by it. On the simulated mission passes with an error of 25 cm were put right to 12 cm, and the 3D model rose from 0.60 to 0.85 (1 would be the model with the true track); an exact track stayed as it was. Laying the pings on each other without any candidate left 17 cm. On real pings of the 22 things, with errors put in by hand, 4.7 cm went down to 1.5, against 2.0 when simply the middle of the echo is taken as the thing, and 4.0 with the pings alone. An error that all passes share cannot be seen.

## Changing a seabed in Blender

Open `worlds/NAME/seabed.blend`. Move, turn, copy or delete what is in the collection `Things`, or shape the object `Seabed` with the sculpt tools. A new object is heard too: put it in `Things` and close its surface. How strongly it echoes is the number `echo_db` of its material (Material, Custom Properties): steel -8, stone -14, wood -18, plastic -20. Then save and press **Take over what I did in Blender**.

## How real is it?

`python tests/realism.py BAG` takes pings from a recording of yours. The first half tunes a natural seabed: weed, stones, roughness, echo patches, things in the water. The second half then judges new simulated pings, in five ways:

1. **Statistics:** some fifty numbers of a picture, from the grain of the speckle to how the seabed fades in.
2. **Pieces of the picture:** 64 beams by 64 cm, before the first echo, on it, on the bed and far out.
3. **Sonar algorithms:** BRINA's leading edge and three others, AKAZE, ORB, SIFT and BRISK features, CFAR, speckle filters.
4. **A machine** that learns to tell real from simulated and is tested on pings it has not seen.
5. **You:** `blind.html` shows 24 pings, half of them real, and counts how often you are right.

Every distance is read against the first half of your recording compared with the second. That is how much the sea itself changes, and no simulator needs to be closer. It writes `results/realism/report.md` in some minutes.

With a second recording, `python tests/realism.py BAG --judge BAG2`, the first day tunes and the second one judges, and the distance between the two days is the yardstick. That is the fair test for a paper. The test needs two more packages: `pip install opencv-contrib-python-headless scikit-learn`.

## Sonar and water

A mission names its sonar, for instance `"sonar": "m1200d"`. Settings of your own go into `"tune"`, for instance `{"r1": 8, "tilt": 20}` for a range of 8 m and a tilt of 20 degrees. For an AUV write `"auv": true`, `"over": 3` for its height over the bed, and, if points have a depth of their own, `"dive": [null, 1.5, null]`, one value for each point of the path. The list of sonars is in `make_sonars.py`, with the address of each data sheet. To add a sonar, add a line there and run it: `python make_sonars.py`.

The two BlueViews of 0.9 and 2.25 MHz, 130 degrees wide, are set as measured on real pings: beam and its shoulders, pulse, noise, the loud rays where two arrays meet, the frequency by which each array steers, and what the driver does to an echo. The other BlueViews of these two frequencies take the same beam, noise and driver. The picture shows the driver's own numbers. Nobody has measured the others here: they follow their data sheets, with the seabed 24 dB above the noise at 8 m, or 20 dB at 0.8 of the longest range for short-range sonars (`"tune": {"snr": 18}` changes it).

`"water": 0.3` is the harbour water of a September day, as measured at 900 kHz and 2.25 MHz: a faint haze and a few dozen small things in each cubic metre. 0 is clear, 1 very murky.

## The bag

| Topic | Type | Notes |
|---|---|---|
| `/blueview_message_polar` | marine_acoustic_msgs/ProjectedSonarImage | rows are ranges, first beam is the leftmost; azimuth = atan2(y, z). BlueView: 16 bit, the numbers of the real driver, 768 beams. Others, or with `--bits 8`: echo amplitude from 0 to 255 |
| `/ouster/imu` | sensor_msgs/Imu | 100 Hz, x ahead, y left, z up, +9.81 on z at rest; gyro bias 0.01 deg/s (one sigma) |
| `/ground_truth/odom` | nav_msgs/Odometry | the true track, for scoring only |
| `/depth` | std_msgs/Float64 | of an AUV only: metres under the surface, as a pressure sensor gives it, 1 cm noise |
| `/tf_static` | tf2_msgs/TFMessage | IMU 0.42 m above the sonar, sonar pitched down by its tilt |

The boat rests for 10 s first, so BRINA can measure the gyro bias. Set the IMU axes and the lever arm above in BRINA's config file. Play it with `ros2 bag play NAME.mcap -s mcap --clock`.

## A real recording

    python -m fondale slam missionA.mcap --ref missionA_ref.txt         runs it through this SLAM
    python -m fondale recognise missionA.mcap --ref missionA_ref.txt    are places recognised from other sides?
    python -m fondale find missionA.mcap --ref missionA_ref.txt         lists the objects heard
    python -m fondale what missionA.mcap --ref missionA_ref.txt --at X Y    says what lies at one place

Give the reference track as text (`t x y z qx qy qz qw`), or name a topic with `--ref-topic` (Odometry, PoseStamped or NavSatFix). `--tilt 30` and `--vbeam 20` say how the sonar was mounted (bags from Fondale carry their tilt), `--axes -y,x,z` which IMU axes point ahead, left and up, `--still 8` how many seconds it rested at the start, `--sonar` and `--imu` name the topics. A bag can be an `.mcap`, a `.db3` or a bag folder. `recognise` also needs `pip install matplotlib`. If the bag's beam table is wrong (the 70 degrees of the Oculus at Vodice), correct the bag first.

## What it does not do yet

* Sound that goes over the bed to a wall and back is left out in the app, because a natural bed is too rough to act as a mirror. For a tank with a smooth floor the engine has it: `sw_mesh_corner`. Inside bottles, tins and other thin hollow things it does bounce: they show the lines behind the first one that real ones show.
* The networks were trained on the older seabeds, without small stones and 3D shapes. They work on the new ones, but were not trained on them.
* The echo strengths of the materials come from tables, not from your sonar. One recording over a known bed would settle them.

## Folders

* `seabed/` words to seabed: the guide, the form Claude fills in (`recipe.py`), the shapes and the Blender builder.
* `start.py` set-up and start. `unity/` the Unity app, and in its `StreamingAssets` what all parts share: the engine for each system, the sonars and the trained networks. `web/` the same app for the browser. `src/` the engine in C: `world.c` ground, `mesh.c` 3D things, `sonar.c` one ping, `boat.c` boat and IMU, `front.c` altitude and odometry, `close.c` comparing places, `graph.c` pose graph, `nn.c` networks, `finder.c` object finder, `plan.c` choosing where to go.
* `fondale/` Python around the engine. `worlds/` your seabeds. `missions/` your bags. `config/` configuration files for whole runs. `docker/` the image with ROS 2 Humble.
* `train/` how each network was trained. `tests/` the physics checks and the tests on real sonar pictures (those need the pictures in `real/`: github.com/mvaldenegro/marine-debris-fls-datasets and github.com/Jorwnpay/NK-Sonar-Image-Dataset).
