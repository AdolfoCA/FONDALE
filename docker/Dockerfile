# Fondale with ROS 2 Humble, in one image.
#
#   docker compose -f docker/compose.yaml build                                         once, about 10 minutes
#   docker compose -f docker/compose.yaml up                                            the app, at http://localhost:8765
#   docker compose -f docker/compose.yaml run --rm fondale launch config/example.yaml   only the terminal
#
# docker/README.md says the rest.
FROM ros:humble-ros-base

ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1 PYTHONUTF8=1 PIP_NO_CACHE_DIR=1 \
    HOME=/home/fondale DISABLE_AUTOUPDATER=1 FONDALE_DOCKER=1

# The sonar message, a second middleware, a C compiler for the sonar engine, and what Blender needs to run without a screen.
RUN apt-get update && apt-get install -y --no-install-recommends \
        ros-humble-rmw-cyclonedds-cpp ros-humble-rosbag2-storage-mcap \
        python3-pip gcc libc6-dev git curl ca-certificates xz-utils iproute2 \
        libgl1 libegl1 libx11-6 libxi6 libxxf86vm1 libxfixes3 libxrender1 libxkbcommon0 libsm6 libice6 \
    && (apt-get install -y --no-install-recommends ros-humble-marine-acoustic-msgs \
        || (echo "marine_acoustic_msgs is not in the package index: building it from source" \
            && git clone --depth 1 -b ros2 https://github.com/apl-ocean-engineering/marine_msgs.git /opt/marine_ws/src/marine_msgs \
            && cd /opt/marine_ws && . /opt/ros/humble/setup.sh \
            && colcon build --packages-select marine_acoustic_msgs --cmake-args -DBUILD_TESTING=OFF -DCMAKE_BUILD_TYPE=Release)) \
    && rm -rf /var/lib/apt/lists/*

# Python packages. numpy stays below 2: the ROS 2 Humble messages were built against numpy 1.
RUN pip3 install "numpy<2" "scipy<1.16" anthropic certifi mcap lz4 zstandard opencv-python-headless pyyaml

WORKDIR /fondale
RUN mkdir -p /home/fondale && chmod 1777 /home/fondale

# Blender, the version Fondale was tested with, checked against blender.org's own checksum. It lands in /opt.
COPY seabed/ seabed/
RUN HOME=/opt python3 seabed/make.py --blender && /opt/blender-*/blender -b --version | head -1

# Claude Code, for seabed generation with a subscription (a token from: claude setup-token).
# With an API key it is not needed: build with  --build-arg CLAUDE_CODE=0  to leave it out.
ARG CLAUDE_CODE=1
RUN if [ "$CLAUDE_CODE" = "1" ]; then curl -fsSL https://claude.ai/install.sh | bash && /home/fondale/.local/bin/claude --version; fi; \
    chmod -R a+rwX /home/fondale

COPY . .
# Build the sonar engine for this processor now, and check that it starts and that ROS 2 and the sonar message are there.
RUN . /opt/ros/humble/setup.sh && if [ -f /opt/marine_ws/install/setup.sh ]; then . /opt/marine_ws/install/setup.sh; fi \
    && python3 -c "from fondale import engine as E; print(len(E.SONARS), 'sonars are ready')" \
    && python3 -c "import rclpy; from marine_acoustic_msgs.msg import ProjectedSonarImage; print('ROS 2 and the sonar message are ready')" \
    && python3 tests/words.py \
    && mkdir -p worlds missions config && chmod -R a+rX /fondale && chmod a+rwx /fondale /fondale/fondale /fondale/worlds /fondale/missions /fondale/config

EXPOSE 8765
ENTRYPOINT ["/fondale/docker/entrypoint.sh"]
CMD ["app"]
