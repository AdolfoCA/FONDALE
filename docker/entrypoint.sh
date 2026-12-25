#!/bin/bash
# What the container runs. The first word chooses:
#   app                      the app in the browser, at http://localhost:8765          (the default)
#   launch FILE [--check]    a whole run from a configuration file, only in the terminal
#   examples                 build the example seabeds that are missing (once, some minutes)
#   claude                   how seabed generation reaches Claude here
#   seabed "WORDS"           only generate a seabed from a sentence
#   test                     the checks of the seabed text and of the ROS 2 link
#   run, bag, live, sonars, slam, recognise, find, what      the other commands of Fondale
#   anything else            is run as it stands, with ROS 2 switched on:  bash,  ros2 topic list
set -e
source /opt/ros/humble/setup.bash
if [ -f /opt/marine_ws/install/setup.bash ]; then source /opt/marine_ws/install/setup.bash; fi
cd /fondale
case "${1:-app}" in
  app) shift || true; exec python3 -m fondale app --quiet "$@" ;;
  launch|examples|claude|run|sonars|bag|live|slam|recognise|find|what) exec python3 -m fondale "$@" ;;
  seabed) shift; exec python3 seabed/make.py "$@" ;;
  test) python3 tests/words.py; exec python3 tests/ros2.py ;;
  *) exec "$@" ;;
esac
