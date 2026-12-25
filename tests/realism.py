"""How real do the simulated pings look? Run it on a recording of yours: python tests/realism.py BAG. See fondale/realism.py."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try: import cv2, sklearn
except ImportError: sys.exit("This test needs two more packages:  pip install opencv-contrib-python-headless scikit-learn")
from fondale.realism import main
if __name__ == "__main__": main()
