# Fondale in Docker, with ROS 2 Humble

One image holds ROS 2 Humble, the sonar message (`marine_acoustic_msgs`), Fast DDS and Cyclone DDS, Blender, Claude Code and Fondale. All commands are run from the folder of Fondale.

## Once

    cp docker/fondale.env.example docker/fondale.env
    docker compose -f docker/compose.yaml build
    docker compose -f docker/compose.yaml run --rm fondale examples

The first line makes the file for your key or token: open it and fill in one of its three ways. The second builds the image, about ten minutes and 3 GB. The third builds the example seabeds into `worlds/` with the image's Blender, a minute or two each.

If your user number is not 1000 (`id -u` says it), start every command with `FONDALE_UID=$(id -u) FONDALE_GID=$(id -g)`, or write both into a file `docker/.env`. New seabeds then belong to you.

## With the screen

    docker compose -f docker/compose.yaml up

Open http://localhost:8765 in your browser. Plan tab: the seabed from your words, the sonar, the vehicle, the path, and under **ROS 2** the domain, the namespace, the rates and the topic names. **Start it in ROS 2** streams the mission. **Save this plan as a config file** writes it into `config/`.

## Only the terminal

    docker compose -f docker/compose.yaml run --rm fondale launch config/example.yaml --check
    docker compose -f docker/compose.yaml run --rm fondale launch config/example.yaml

In a second terminal, on your computer or in your own container:

    ROS_DOMAIN_ID=0 ros2 topic hz /ouster/imu
    ROS_DOMAIN_ID=0 ros2 param set /fondale range_max 8.0

More that the container runs:

| Command after `run --rm fondale` | What it does |
|---|---|
| `claude` | says how seabed generation reaches Claude here |
| `seabed "a muddy harbour, 4 m deep, with two tyres"` | only generates a seabed |
| `test` | checks the seabed text and the ROS 2 link, with the real sonar message |
| `bag missions/NAME.json out.mcap` | writes a ROS 2 bag |
| `bash` or `ros2 topic list` | anything else, with ROS 2 switched on |

## The ROS 2 network

The container uses the network of your computer (`network_mode: host`), so its topics are seen by ROS 2 nodes on your computer and on its network, in the domain that the configuration file names. Everything about the network is in the part `ros2` of the configuration file: `domain_id`, `rmw`, `interface`, `localhost_only`. `ROS_DOMAIN_ID` and `RMW_IMPLEMENTATION` in `docker/fondale.env` hold for runs without a configuration file.

If `ros2 topic list` on your computer shows Fondale's topics but `ros2 topic hz` stays silent, Fast DDS is trying to share memory between two users. Either of these helps: `rmw: rmw_cyclonedds_cpp` on both sides, or `interface:` with the name of your network card (`ip -br addr` lists them), which makes Fondale send over the network only.

On a Mac or on Windows, Docker runs inside a small Linux machine, and host networking is an option of Docker Desktop that has to be switched on (Settings, Resources, Network). Without it, take `network_mode`, `ipc` and `pid` out of `compose.yaml`, add `ports: ["127.0.0.1:8765:8765"]` and `environment: [FONDALE_HOST=0.0.0.0]`, and run your own ROS 2 nodes as a second service in the same compose file. On a Mac with Apple silicon the image runs by emulation (`platform: linux/amd64`), which is slow: there `python3 start.py` on the Mac itself is the better way.

## Claude: key or subscription

`docker/fondale.env` takes one of three: `ANTHROPIC_API_KEY`, `ANTHROPIC_API_KEY_FILE` (the key in a file of its own), or `CLAUDE_CODE_OAUTH_TOKEN` with `FONDALE_CLAUDE=subscription` for your subscription. For the token run `claude setup-token` on your own computer: it opens the browser, you sign in, and it prints a token that is good for one year. In the app you can also paste a key or a token under **Change** beside "Claude": it is then kept until the container stops.

`docker/fondale.env` is in `.gitignore` and in `.dockerignore`: it is neither committed nor copied into the image.

## What was tested, and what was not

Tested outside Docker, on ROS 2 Humble: a launch from a configuration file, the domain (a listener on another domain hears nothing), the namespace, new topic names, the rates of sonar, IMU and pose, the time factor, both middlewares, one network card, this computer only, and a sonar ping as `marine_acoustic_msgs/ProjectedSonarImage`. `python3 tests/ros2.py` repeats it.

Not tested: building and running this image, because the machine on which Fondale was written has no Docker. The first build may need a correction. Two computers on one network were not tested either.
