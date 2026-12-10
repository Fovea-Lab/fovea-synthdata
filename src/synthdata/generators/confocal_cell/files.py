"""Paths and channel names for the public confocal cell dataset."""

STACK_PATH = "images/cell.ome.tif"
LABELS_PATH = "truth/labels.ome.tif"
BUNDLES_PATH = "truth/actin_centerlines.csv"
FOCI_PATH = "truth/myosin_foci.csv"
IMAGE_CHANNELS = ("F-actin", "Myosin II")
LABEL_CHANNELS = ("Cell", "Actin cortex", "Actin bundle ID", "Myosin focus ID")
