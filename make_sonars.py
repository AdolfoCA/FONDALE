"""Writes sonars.json, the list of sonars that the apps and the Python tools share. The numbers come from the makers' data
sheets (url); the last field holds what the engine is given. Run it again after adding a line."""
import json, math
BV, UG = "https://www.teledynemarine.com/en-us/products/SiteAssets/BlueView/", "https://www.uniquegroup.com/wp-content/uploads/"
M900, P900, P450 = "https://rts.as/wp-content/uploads/2018/09/Teledyne-Blueview-M900-Series.pdf", UG + "2022/10/BlueView-P900-2D_Forward-looking_Imaging_Sonar.pdf", UG + "2022/10/Teledyne-BlueView-P450-2D-Imaging-Sonar.pdf"
OCU, BLU, GEM = "https://videoray.com/images/specsheets/2017_BLUEPRINT_OCULUS_-_V2.pdf", "https://www.blueyerobotics.com/products/", "https://www.m-elenext.co.jp/catalog/pdf/Tritech_Gemini-1200ik.pdf"
SM, DID = "http://www.soundmetrics.com/", "https://dev.cascadepbs.org/content/files/Products/Product-Specs/DIDSON-300-m/didson-300m-product-specs-english.pdf"
RES, NOA, SX = "https://www.teledynemarine.com/en-us/products/SiteAssets/RESON/SeaBat%20F50%20Product%20Leaflet.pdf", "https://data.ngdc.noaa.gov/instruments/remote-sensing/active/profilers-sounders/acoustic-sounders/reson_seabat_7128_Product_leaflet.pdf", "https://bluerobotics.com/store/sonars/imaging-sonars/sonoptix-echo/"
# id, maker, model, kHz, across deg, up and down deg, beams, beam width deg, nearest m, farthest m, range resolution cm, data sheet
T = [
    ("blueview900", "Teledyne BlueView", "M900-130, 900 kHz", 900, 130, 20, 768, 1, 1.2, 100, 1.3, M900),
    ("blueview2250", "Teledyne BlueView", "M900-2250-130, 2.25 MHz", 2250, 130, 20, 768, 1, 1.2, 10, .6, UG + "2022/10/Teledyne_BlueView_M900_2250_130.pdf"),
    ("oculus750", "Blueprint Subsea", "Oculus M750d, 750 kHz", 750, 130, 20, 512, 1, .5, 120, .4, OCU),
    ("m900-90", "Teledyne BlueView", "M900-90, 900 kHz", 900, 90, 20, 512, 1, 1.2, 100, 1.3, M900),
    ("m900-45", "Teledyne BlueView", "M900-45, 900 kHz", 900, 45, 20, 256, 1, 1.2, 100, 1.3, M900),
    ("m900-mk2", "Teledyne BlueView", "M900-130 Mk2, 900 kHz", 900, 130, 12, 768, 1, 1.2, 100, 1.3, BV + "BlueView%20M900-2250-S%20130-45-Mk2%20product%20leaflet.pdf"),
    ("m2250-45", "Teledyne BlueView", "M900/2250-S 45 Mk2, 2.25 MHz", 2250, 45, 20, 256, 1, .5, 10, .6, BV + "BlueView%20M900-2250-S%20130-45-Mk2%20product%20leaflet.pdf"),
    ("m450-mk2", "Teledyne BlueView", "M450-130 Mk2, 450 kHz", 450, 130, 10, 768, 1, 1.2, 300, 5.1, BV + "BlueView%20M450-MK2%20series%20Product%20Leaflet.pdf"),
    ("p900-130", "Teledyne BlueView", "P900-130, 900 kHz", 900, 130, 20, 768, 1, 1.2, 100, 2.5, P900),
    ("p900-90", "Teledyne BlueView", "P900-90, 900 kHz", 900, 90, 20, 512, 1, 1.2, 100, 2.5, P900),
    ("p900-45", "Teledyne BlueView", "P900-45, 900 kHz", 900, 45, 20, 256, 1, 1.2, 100, 2.5, P900),
    ("p450-130", "Teledyne BlueView", "P450-130, 450 kHz", 450, 130, 10, 768, 1, 1.2, 300, 5.1, P450),
    ("p450-90", "Teledyne BlueView", "P450-90, 450 kHz", 450, 90, 10, 512, 1, 1.2, 300, 5.1, P450),
    ("p450-45", "Teledyne BlueView", "P450-45, 450 kHz", 450, 45, 10, 256, 1, 1.2, 300, 5.1, P450),
    ("m370s", "Blueprint Subsea", "Oculus M370s, 375 kHz", 375, 130, 20, 256, 2, .2, 200, .8, OCU),
    ("m750d-hf", "Blueprint Subsea", "Oculus M750d, 1.2 MHz", 1200, 70, 12, 512, .6, .1, 40, .25, OCU),
    ("m1200d", "Blueprint Subsea", "Oculus M1200d, 1.2 MHz", 1200, 130, 20, 512, .6, .1, 40, .25, OCU),
    ("m1200d-hf", "Blueprint Subsea", "Oculus M1200d, 2.1 MHz", 2100, 60, 12, 512, .4, .1, 10, .25, OCU),
    ("m3000d", "Blueprint Subsea", "Oculus M3000d, 1.2 MHz", 1200, 130, 20, 512, .6, .1, 30, .25, BLU + "oculus-m300d-dual-frequency-multibeam-sonar"),
    ("m3000d-hf", "Blueprint Subsea", "Oculus M3000d, 3 MHz", 3000, 40, 20, 512, .25, .1, 5, .2, BLU + "oculus-m300d-dual-frequency-multibeam-sonar"),
    ("c550d", "Blueprint Subsea", "Oculus C550d, 550 kHz", 550, 120, 20, 256, 1, .2, 100, .8, BLU + "oculus-c550d-dual-frequency-multibeam-sonar"),
    ("c550d-hf", "Blueprint Subsea", "Oculus C550d, 820 kHz", 820, 90, 20, 256, .6, .2, 30, .5, BLU + "oculus-c550d-dual-frequency-multibeam-sonar"),
    ("g720is", "Tritech", "Gemini 720is, 720 kHz", 720, 120, 20, 512, 1, .1, 120, .4, "https://indosurveyequipment.com/resources/Gemini-720is-Datasheet.pdf"),
    ("g720im", "Tritech", "Gemini 720im, 720 kHz", 720, 90, 20, 128, 2.34, .2, 50, .8, "https://videoray.com/images/specsheets/2019/Gemini_720im_datasheet20.pdf"),
    ("g1200ik", "Tritech", "Gemini 1200ik, 720 kHz", 720, 120, 20, 512, 1, .1, 120, .4, GEM),
    ("g1200ik-hf", "Tritech", "Gemini 1200ik, 1.2 MHz", 1200, 120, 12, 1024, .6, .1, 50, .24, GEM),
    ("aris1200", "Sound Metrics", "ARIS Explorer 1200, 700 kHz", 700, 28, 14, 48, .8, .7, 80, .3, SM),
    ("aris1200-hf", "Sound Metrics", "ARIS Explorer 1200, 1.2 MHz", 1200, 28, 14, 48, .6, .7, 35, .3, SM),
    ("aris1800", "Sound Metrics", "ARIS Explorer 1800, 1.1 MHz", 1100, 28, 14, 96, .5, .7, 35, .3, SM),
    ("aris1800-hf", "Sound Metrics", "ARIS Explorer 1800, 1.8 MHz", 1800, 28, 14, 96, .3, .7, 15, .3, SM),
    ("aris3000", "Sound Metrics", "ARIS Explorer 3000, 1.8 MHz", 1800, 30, 15, 128, .3, .7, 15, .3, SM),
    ("aris3000-hf", "Sound Metrics", "ARIS Explorer 3000, 3 MHz", 3000, 30, 15, 128, .2, .7, 5, .3, SM),
    ("didson", "Sound Metrics", "DIDSON 300 m, 1.1 MHz", 1100, 29, 14, 48, .4, .83, 40, 1, DID),
    ("didson-hf", "Sound Metrics", "DIDSON 300 m, 1.8 MHz", 1800, 29, 14, 96, .3, .42, 10, .25, DID),
    ("m3", "Kongsberg", "M3, 500 kHz, widest beam", 500, 120, 30, 256, 1.6, .2, 150, 1, "https://www.str-subsea.com/wp-content/uploads/2025/03/Kongsberg-M3-Multibeam-Sonar_2023-01-25-133109_ejlh.pdf"),
    ("m3-7", "Kongsberg", "M3, 500 kHz, 7\u00b0 beam", 500, 120, 7, 256, 1.6, .2, 150, 1, "https://www.str-subsea.com/wp-content/uploads/2025/03/Kongsberg-M3-Multibeam-Sonar_2023-01-25-133109_ejlh.pdf"),
    ("norbit", "NORBIT", "WBMS FLS, 400 kHz", 400, 150, 25, 512, .9, .2, 250, 1, "https://norbit.com/media/PS-150004-8_WBMS-FLS-wide_Pn_12002-AAGDA4_A4-1-1.pdf"),
    ("echo", "Sonoptix", "ECHO, 400 kHz", 400, 90, 20, 256, 2.5, .2, 200, .8, SX),
    ("echo-hf", "Sonoptix", "ECHO, 700 kHz", 700, 120, 20, 256, 1.5, .2, 30, .8, SX),
    ("sb7128", "Teledyne RESON", "SeaBat 7128, 200 kHz", 200, 128, 27, 256, 1.1, 1, 500, 2.5, NOA),
    ("sb7128-hf", "Teledyne RESON", "SeaBat 7128, 400 kHz", 400, 128, 24, 256, .54, 1, 200, 2.5, NOA),
    ("f50", "Teledyne RESON", "SeaBat F50, 200 kHz", 200, 140, 24, 256, 1, 1, 600, 2.5, RES),
    ("f50-hf", "Teledyne RESON", "SeaBat F50, 400 kHz", 400, 140, 24, 256, .5, 1, 300, 2.5, RES),
    ("i965a", "Imagenex", "965A, 675 kHz", 675, 120, 20, 480, 1.5, .5, 100, 2, "https://imagenex.com/products/965a-multibeam-imaging"),
]
TESTED = {"blueview900": [900, 130, 18, 30, 261, 440, 1.2, 10, .75, .0566, .30, 44, -40], "blueview2250": [2250, 130, 18, 30, 261, 440, 1.2, 8, .65, .0175, 1.5, 11.5, -40], "oculus750": [750, 130, 20, 20, 256, 440, .5, 12, 1.0, .004, .22, 12, -24]}   # the BlueViews as fitted on real pings and raw cells of two harbours; the Oculus with the pulse of its data sheet (it was 25 mm until 24 December, too long: the grain came out too smooth) and the noise that fits 589 real pictures from the sea


def absorb(f, T=10., S=20.):
    """dB per metre at f kHz, a few metres deep (Ainslie and McColm 1998, doi 10.1121/1.421258)."""
    f1, f2 = .78 * math.sqrt(S / 35) * math.exp(T / 26), 42 * math.exp(T / 17)
    return (.106 * f1 * f * f / (f1 * f1 + f * f) + .52 * (1 + T / 43) * S / 35 * f2 * f * f / (f2 * f2 + f * f) + .00049 * f * f * math.exp(-T / 27)) / 1000


def engine(khz, fov, vb, beams, bw, r0, far, res, tilt=30, snr=None, less=0):
    r0 = max(.3, r0); r1 = min(10 if khz >= 700 else 12, far); a = absorb(khz); near = min(8, .8 * far)   # 12 m is as far as the SLAM looks
    snr = snr or (24 if far >= 15 else 20) - less - 30 * math.log10(8 / near) - 2 * a * (8 - near)   # the sheets do not say how noisy the receiver is: the seabed stands 24 dB above it at 8 m, 20 dB at 0.8 of a short sonar's range. An Oculus is noisier: 12 dB less fit real pictures best (less)
    return [khz, fov, vb, tilt, min(beams, math.ceil(fov / (.5 * bw)) + 1), max(300, min(500, round((r1 - r0) / max(.8 * res / 100, .01)))), r0, r1, bw, round(res / 100, 4), round(a, 3), round(snr, 1), -26]


def array(maker, khz, fov, who=""):
    """How the receiver is built. BlueView: arrays side by side, each with every direction on its own frequency. So its speckle and noise are finer than its beam, the noise is loud at the inner edge
    of each array, and far away the outer edges are brighter, where the frequency is lower (all measured on real pings at 0.9 and 2.25 MHz). The others: one row of elements, whose noise has the
    grain of the beam, with a stripe straight ahead (measured on an Oculus M750d).
    degrees of one array, dB at its inner edge, degrees over which that fades, grain of the noise in degrees | dB of the stripe; for arrays the share of the noise that has the grain of the beam | part by which the frequency falls across an array | dB of each array from the left"""
    if "BlueView" not in maker: return [0, 0, 0, 0, 7, 0] + [0] * 8
    n = 2 * max(1, round(fov / 2 / 21.7)); high = khz > 1500; loud = {"blueview900": [0, 1, 1, 0, 12, 9], "blueview2250": [-24, 0, 0, 0, 0, -24]}.get(who, [0] * n)   # these two as they were on the day
    return [21.2 if n > 4 else round(fov / n, 2), 18.2 if high else 2.5, 3.4 if high else 1.5, .14, 1 if high else 0, .66 if high else .8] + loud + [0] * (8 - len(loud))


def driver(maker, khz):
    """What a BlueView does to an echo: scale to counts, gain in dB per metre, what the converter adds in counts | what the beam still hears 15 degrees off its axis, in dB, two ways (0.85 dB less with every further degree) | length of a range cell in metres |
    counts at which the receiver is full, 0 never | how evenly the height of the array works (.5 to 1), how far the height of its beam follows the wave (0 to 1), and dB more where two arrays meet | the shoulders of the beam: which share of its height belongs to a second one, and how many times wider that one is, measured on single bright dots. Fitted to real pings at 0.9 and 2.25 MHz; for the others nobody measured it."""
    return [22000, 2.1, .15, -18, .008, 0, .58, .65, 0, .2, 2] if "BlueView" in maker and khz > 1500 else [100000, .4, .2, -18, .02, 250, .51, .2, 4.2, .2, 2] if "BlueView" in maker and khz > 600 else [0, 0, 0, -99, 0, 0, .5, 0, 0, 0, 2]


WATER = 1500.   # speed of sound in Fondale's water, m/s


def knobs(maker, d):
    """What you can turn on each sonar, with the names of the maker's own program (ProViewer 4 of BlueView, ViewPoint of the Oculus, the Gemini software). k: which of the engine's settings; the engine gets (value - at) * per.
    What a per cent of gain is in dB no maker says; here 0 to 100 % spans 40 dB."""
    q = lambda k, name, unit, lo, hi, step, v, say, at=0, per=1: dict(k=k, name=name, unit=unit, min=lo, max=hi, step=step, v=v, say=say, at=at, per=per)
    loud, slope, lift, weak = "Turns up all that the sonar hears, its own noise too.", "How much louder with every metre. Too little: the far part is dark. Too much: it is full of noise.", "The smaller, the brighter the dark parts and the softer the grain.", "Keeps a strong echo from filling the picture, and leaves dark lines beside it."
    speed = q("sound", "Speed of sound", "m/s", 1400, 1600, 5, WATER, f"What the sonar believes. The water here has {WATER:.0f}: with another value all ranges are wrong.", per=1 / WATER); percent = q("gain", "Gain", "%", 0, 100, 1, 50, loud, at=50, per=.4); assist = q("assist", "Gain Assist", "", 0, 1, 1, 1, weak)
    if "BlueView" in maker:
        own = d["driver"][0] > 0; at = d["driver"][1] if own else 0
        return [q("gain", "Gain", "dB", -20, 20, 1, 0, loud), q("tvg", "TVG slope", "dB/m", 0 if own else -3, 5 if own else 3, .1, at, slope, at=at), q("low", "Sensitivity", "%", 0, 90, 1, 0, "What is weaker than this is drawn black.", per=.01), q("bright", "Intensity", "%", 30, 300, 5, 100, "How bright the rest is drawn.", per=.01), q("gamma", "Gamma", "", .3, 2, .05, 1, lift), q("smooth", "Smoothing", "", 0, 1, 1, 1, "Softens the grain a little."), speed]
    if "Blueprint" in maker: return [percent, assist, q("gamma", "Gamma", "", .1, 1, .05, .6, lift), speed]
    if "Tritech" in maker: return [percent, assist, q("gamma", "Gamma", "", .1, 1, .05, .6, lift), speed]
    return [q("gain", "Gain", "dB", -20, 20, 1, 0, loud), q("tvg", "TVG slope", "dB/m", -3, 3, .1, 0, "How much louder with every metre, on top of what is right for this sonar."), q("gamma", "Gamma", "", .3, 2, .05, .6, lift), speed]


if __name__ == "__main__":
    keys = "id maker model khz fov vbeam beams bw rmin rmax res url".split(); out = []
    for t in T: d = dict(zip(keys, t)); d["set"] = TESTED.get(t[0]) or engine(*t[3:11], snr=(None if t[3] < 700 else 44 if t[3] < 1500 else 11.5) if "BlueView" in t[1] else None, less=12 * ("Oculus" in t[2])); d["set"][8] = {900: .75, 2250: .65}.get(d["khz"], d["set"][8]) if "BlueView" in t[1] else d["set"][8]; d["array"] = array(d["maker"], d["khz"], d["fov"], d["id"]); d["driver"] = driver(d["maker"], d["khz"]); d["knobs"] = knobs(d["maker"], d); out.append(d)
    json.dump({"list": out}, open("unity/Assets/StreamingAssets/sonars.json", "w"), ensure_ascii=False)
    print(len(out), "sonars,", len({d["maker"] for d in out}), "makers"); [print(d["id"].ljust(13), d["set"]) for d in out]
