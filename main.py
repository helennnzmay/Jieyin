from cmu_graphics import *
import math
import random
import time
import os # check if the hand model is downloaded
import urllib.request # download the hand model the first time
import cv2 # OpenCV: open the webcam, mirror, resize, BGR -> RGB
import mediapipe as mp # Google MediaPipe: finds 21 landmarks per hand
from mediapipe.tasks import python as mpPython
from mediapipe.tasks.python import vision
from PIL import Image #pip install pillow

# ================================================================
#  Setup
# ================================================================

def onAppStart(app):
    app.stepsPerSecond = 30
    app.stepCount = 0          
    app.mouseX = 0             
    app.mouseY = 0
    
    app.titleFont = 'monospace'
    app.bodyFont = 'arial'

    # faction styles
    app.faction = None
    app.styles = {
        'righteous': {'name': 'Righteous Path', 'motto': 'Order and Light',
                      'bg': 'wheat', 'text': 'black', 'accent': 'fireBrick',
                      'trim': 'gold', 'sparks': ['orange', 'gold', 'red'],
                      'image': 'righteous.png', 'music': 'righteous.wav'},
        'demonic':   {'name': 'Demonic Path', 'motto': 'Blood and Shadow',
                      'bg': 'black', 'text': 'crimson', 'accent': 'indigo',
                      'trim': 'crimson', 'sparks': ['crimson', 'purple', 'darkRed'],
                      'image': 'demonic.png', 'music': 'demonic.wav'},
        'chaos':     {'name': 'Chaos Path', 'motto': 'Mist and Balance',
                      'bg': 'slateGray', 'text': 'white', 'accent': 'darkSlateGray',
                      'trim': 'gold', 'sparks': ['gold', 'white', 'lightSlateGray'],
                      'image': 'chaos.png', 'music': 'chaos.wav'},
    }

    # ink-spread transition
    app.transitioning = False
    app.inkX = 0
    app.inkY = 0
    app.inkR = 0

    # music
    app.music = dict()
    for key in app.styles:
        app.music[key] = Sound(app.styles[key]['music'])
    app.muted = False
    app.currentMusic = None

    # seals
    app.seals = ['Water', 'Fire', 'Metal', 'Earth', 'Wood']
    app.sealImages = ['water.png', 'fire.png', 'metal.png', 'earth.png', 'wood.png']
    app.sealScales = [0.75, 1, 1, 1, 1]
    app.recentSeals = []   # indexes (0-4) of the last 3 seals formed

    # spells: each is 3 seal indexes (0 Water, 1 Fire, 2 Metal, 3 Earth, 4 Wood)
    app.spellNames = ['Fire', 'Water', 'Wood', 'Earth', 'Metal']
    app.baseSpells = [[1, 0, 2],
                      [0, 4, 3],
                      [4, 1, 3],
                      [3, 2, 0],
                      [2, 3, 4]]
    app.message = ''
    app.messageTimer = 0

    # camera and hand tracking
    app.camWidth, app.camHeight = 480, 360   # size used for detection and display
    app.camera = None          # cv2.VideoCapture, opened on the casting screen
    app.landmarker = None      # MediaPipe hand detector, created once
    app.cameraImage = None     # latest camera picture, ready for drawImage
    app.cameraError = False    # True if the camera could not be opened
    app.handPoints = []        # landmarks of each detected hand, in camera pixels
    app.lastTimestamp = 0      # MediaPipe needs increasing timestamps
    app.seenSeal = None        # seal recognized in the latest frame
    app.candidateSeal = None   # seal currently being held
    app.candidateCount = 0     # how many frames in a row it has been held
    app.lockedSeal = None      # seal just formed; must let go before repeating it
    app.holdFrames = 6         # frames a seal must be held to count
    app.gapHistory = []        # recent wrist gaps (in hand sizes), for the release
    app.releaseFrames = 15     # pull apart within this many frames (0.5 s) to release

    # spell effects
    app.effectImages = loadEffectImages(app)
    app.particles = []         # every moving piece of an effect (see addParticle)
    app.spell = None           # the spell playing now: {'kind', 'step', 'x', 'y', 'start'}
    app.spellLength = 60       # effect steps a spell lasts (2 seconds at 30 per second)
    app.effectRate = 30        # effect steps per real second, even if the app runs slower
    app.lastEffectTime = time.time()
    app.shakeTimer = 0         # screen shake steps left (Earth)
    app.shakeX = 0
    app.shakeY = 0

# ================================================================
#  Helpers: button positions
# ================================================================

def getFactionButtons(app):
    # Returns (key, label, left, top, width, height) for the 3 faction buttons,
    # centered under the title and recalculated from the current window size.
    buttonWidth = 150
    buttonHeight = 50
    gap = 30
    top = app.height/2 + 20
    totalWidth = 3 * buttonWidth + 2 * gap
    firstLeft = app.width/2 - totalWidth/2
    keys = ['righteous', 'demonic', 'chaos']
    labels = ['Righteous', 'Demonic', 'Chaos']
    buttons = []
    for i in range(3):
        left = firstLeft + i * (buttonWidth + gap)
        buttons.append((keys[i], labels[i], left, top, buttonWidth, buttonHeight))
    return buttons

def getBackButton(app):
    # Returns the position of the "Return to Chaos" button (top-right corner).
    width = 175
    height = 34
    left = app.width - width - 15
    top = 12
    return (left, top, width, height)

def getStartButton(app):
    # Returns the position of the "Begin Jieyin" button (bottom center).
    width = 200
    height = 50
    left = app.width/2 - width/2
    top = app.height - height - 35
    return (left, top, width, height)

def pointInRect(x, y, left, top, width, height):
    # True if the point (x, y) is inside the rectangle.
    return (left <= x <= left + width) and (top <= y <= top + height)

def isHovered(app, left, top, width, height):
    # True if the mouse is currently over this rectangle.
    return pointInRect(app.mouseX, app.mouseY, left, top, width, height)

# ================================================================
#  Helpers: drawing UI pieces
# ================================================================

def drawTitle(app, text, x, y, size, color, trim):
    # Draws a title with a soft shadow and a thin decorative line underneath.
    drawLabel(text, x + 1, y + 1, size=size, fill='black', opacity=25,
              font=app.titleFont, bold=True)
    drawLabel(text, x, y, size=size, fill=color, font=app.titleFont, bold=True)
    lineY = y + size * 0.75
    halfWidth = size * 4
    drawLine(x - halfWidth, lineY, x - 8, lineY, fill=trim, lineWidth=1)
    drawLine(x + 8, lineY, x + halfWidth, lineY, fill=trim, lineWidth=1)
    drawCircle(x, lineY, 3, fill=trim)

def drawButton(app, label, left, top, width, height, fill, textColor, trim):
    # Draws a plaque-style button: solid fill, a thin inner trim line,
    # and a lighter look when the mouse hovers over it.
    hovered = isHovered(app, left, top, width, height)
    drawRect(left + 3, top + 3, width, height, fill='black', opacity=30)
    drawRect(left, top, width, height, fill=fill, border='black', borderWidth=2,
             opacity=100 if hovered else 85)
    drawRect(left + 4, top + 4, width - 8, height - 8,
             fill=None, border=trim, borderWidth=1)
    drawLabel(label, left + width/2, top + height/2, fill=textColor,
              size=16, font=app.titleFont, bold=True)

def drawPanel(left, top, width, height, fill, trim):
    # Draws a translucent panel with a double border, used behind text.
    drawRect(left, top, width, height, fill=fill, opacity=65)
    drawRect(left, top, width, height, fill=None, border=trim, borderWidth=2)
    drawRect(left + 5, top + 5, width - 10, height - 10,
             fill=None, border=trim, borderWidth=1, opacity=60)

def drawCredit(app, color):
    # Draws the "produced by nnz" signature in the bottom-right corner.
    drawLabel('produced by nnz', app.width - 10, app.height - 8, fill=color,
              size=12, font=app.bodyFont, align='right-bottom', opacity=70, bold=True)

# ================================================================
#  Helpers: music and seals
# ================================================================

def stopAllMusic(app):
    # Pauses the music that is playing, if any.
    if app.currentMusic != None:
        app.currentMusic.pause()
        app.currentMusic = None

def playFactionMusic(app):
    # Plays the current faction's music from the start (unless muted).
    stopAllMusic(app)
    if not app.muted and app.faction != None:
        app.currentMusic = app.music[app.faction]
        app.currentMusic.play(restart=True, loop=True)

def formSeal(app, index):
    # Records a seal (index 0-4, same order as app.seals); keeps only the last 3.
    app.recentSeals.append(index)
    if len(app.recentSeals) > 3:
        app.recentSeals.pop(0)

def returnToChaos(app):
    # Resets the faction, seals and message, stops the music and camera,
    # and goes back to the title.
    stopAllMusic(app)
    stopCamera(app)
    app.faction = None
    app.recentSeals = []
    app.message = ''
    app.messageTimer = 0
    app.particles = []
    app.spell = None
    app.shakeTimer = 0
    setActiveScreen('chaos')

def getSpells(app):
    # Returns the 5 seal sequences for the current faction:
    # righteous = base order, demonic = reversed, chaos = first seal moved to the end.
    spells = []
    for seq in app.baseSpells:
        if app.faction == 'demonic':
            spells.append(seq[::-1])
        elif app.faction == 'chaos':
            spells.append(seq[1:] + seq[:1])
        else:
            spells.append(seq)
    return spells

def startsWith(seq, prefix):
    # True if the list seq begins with the list prefix (used to highlight spells).
    return len(prefix) > 0 and seq[:len(prefix)] == prefix

def castSpell(app):
    # Checks the last 3 seals against the spell list and shows the result.
    spells = getSpells(app)
    if app.recentSeals in spells:
        index = spells.index(app.recentSeals)
        app.message = f'{app.spellNames[index]} spell cast!'
        startSpell(app, index)
    else:
        app.message = 'The seal fails...'
    app.recentSeals = []
    app.messageTimer = app.spellLength

# ================================================================
#  Seal recognition (pure math on MediaPipe hand landmarks)
# ================================================================

# landmark numbers (see the MediaPipe hand diagram)
WRIST = 0
THUMB_TIP = 4
INDEX_TIP = 8
INDEX_BASE = 5
MIDDLE_BASE = 9
MIDDLE_TIP = 12
PINKY_BASE = 17
FINGERS = [(8, 6), (12, 10), (16, 14), (20, 18)]   # (tip, middle joint) for 4 fingers

def toPoints(handLandmarks, width, height):
    # Converts one MediaPipe hand (values 0-1) into a list of 21 (x, y) pixel points.
    return [(lm.x * width, lm.y * height) for lm in handLandmarks]

def distance(p1, p2):
    # Straight-line distance between two (x, y) points.
    return math.dist(p1, p2)

def handSize(hand):
    # Wrist to middle-finger base: used as a ruler so rules work near or far from camera.
    return distance(hand[WRIST], hand[MIDDLE_BASE])

def isExtended(hand, tip, joint):
    # A finger is straight if its tip is clearly farther from the wrist than its middle joint.
    return distance(hand[WRIST], hand[tip]) > distance(hand[WRIST], hand[joint]) * 1.1

def extendedFingers(hand):
    # [index, middle, ring, pinky] -> True if that finger is straight.
    return [isExtended(hand, tip, joint) for tip, joint in FINGERS]

def isFist(hand):
    # All 4 fingers curled.
    return extendedFingers(hand).count(True) == 0

def isOpenPalm(hand):
    # All 4 fingers straight.
    return extendedFingers(hand).count(True) == 4

def isSwordFingers(hand):
    # Index and middle straight, ring and pinky curled.
    index, middle, ring, pinky = extendedFingers(hand)
    return index and middle and not ring and not pinky

def getMeasurements(hands):
    # Distances between the two hands, measured in "hand sizes".
    a, b = hands
    size = (handSize(a) + handSize(b)) / 2
    return {
        'wristGap': distance(a[WRIST], b[WRIST]) / size,
        'indexGap': distance(a[INDEX_TIP], b[INDEX_TIP]) / size,
        'thumbGap': distance(a[THUMB_TIP], b[THUMB_TIP]) / size,
    }

def countExtended(hand):
    # How many of the 4 fingers (not the thumb) are straight.
    return extendedFingers(hand).count(True)

def isPrayerHand(hand):
    # One hand seen from the side, as in prayer: fingers mostly straight and
    # pointing up, and the palm narrow because it faces sideways.
    size = handSize(hand)
    tip, wrist = hand[MIDDLE_TIP], hand[WRIST]
    pointingUp = tip[1] < wrist[1] and abs(tip[0] - wrist[0]) < size * 0.5
    palmWidth = distance(hand[INDEX_BASE], hand[PINKY_BASE])
    return countExtended(hand) >= 3 and pointingUp and palmWidth < size * 0.6

def detectSeal(hands):
    # Returns the seal index (0-4, same order as app.seals) or None.
    if len(hands) == 1:
        # pressed palms often hide each other, so MediaPipe may see one hand
        return 0 if isPrayerHand(hands[0]) else None
    if len(hands) != 2:
        return None
    a, b = hands
    m = getMeasurements(hands)
    if isSwordFingers(a) and isSwordFingers(b) and m['wristGap'] < 2.5:
        return 2                                    # Metal: sword fingers
    if m['indexGap'] < 0.4 and m['thumbGap'] < 0.4 and m['wristGap'] > 1.5:
        return 1                                    # Fire: triangle, wrists apart
    if (countExtended(a) >= 3 and countExtended(b) >= 3 and
        m['indexGap'] < 0.7 and m['wristGap'] < 1.3):
        return 0                                    # Water: palms together
    if isOpenPalm(a) and isOpenPalm(b) and m['wristGap'] < 1.2 and m['indexGap'] > 1.5:
        return 4                                    # Wood: palms crossed
    if isFist(a) and isFist(b) and m['wristGap'] < 1.2:
        return 3                                    # Earth: fists crossed
    return None

# ================================================================
#  Camera and hand tracking
# ================================================================

MODEL_FILE = 'hand_landmarker.task'
MODEL_URL = ('https://storage.googleapis.com/mediapipe-models/hand_landmarker/'
             'hand_landmarker/float16/1/hand_landmarker.task')

def ensureModelFile():
    # Downloads Google's MediaPipe hand model the first time, if it isn't
    # already in the project folder (Python MediaPipe needs a local file).
    if not os.path.exists(MODEL_FILE):
        print('Downloading hand model...')
        urllib.request.urlretrieve(MODEL_URL, MODEL_FILE)

def startCamera(app):
    # Opens the webcam and creates the hand detector (only the first time).
    if app.camera != None:
        return
    app.camera = cv2.VideoCapture(0)
    if not app.camera.isOpened():
        app.camera = None
        app.cameraError = True
        return
    app.cameraError = False
    if app.landmarker == None:
        ensureModelFile()
        options = vision.HandLandmarkerOptions(
            base_options=mpPython.BaseOptions(model_asset_path=MODEL_FILE),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=2)
        app.landmarker = vision.HandLandmarker.create_from_options(options)

def stopCamera(app):
    # Closes the webcam and clears everything that came from it.
    if app.camera != None:
        app.camera.release()
    app.camera = None
    app.cameraImage = None
    app.handPoints = []
    app.seenSeal = None
    app.candidateSeal = None
    app.candidateCount = 0
    app.lockedSeal = None
    app.gapHistory = []

def updateCamera(app):
    # Reads one frame, finds the hands, recognizes the seal and saves the picture.
    if app.camera == None:
        return
    ok, frame = app.camera.read()
    if not ok:
        return
    frame = cv2.flip(frame, 1)
    frame = cv2.resize(frame, (app.camWidth, app.camHeight))
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    app.cameraImage = CMUImage(Image.fromarray(rgb))
    if app.spell != None:
        return                          # no seals needed while a spell plays
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    timestamp = max(int(time.time() * 1000), app.lastTimestamp + 1)
    app.lastTimestamp = timestamp
    result = app.landmarker.detect_for_video(image, timestamp)
    app.handPoints = [toPoints(hand, app.camWidth, app.camHeight)
                      for hand in result.hand_landmarks]
    updateSealFromHands(app, detectSeal(app.handPoints))
    checkRelease(app)

def updateSealFromHands(app, seal):
    # Forms a seal only after it is held for app.holdFrames frames in a row,
    # and the same seal can't repeat until the hands let go of it.
    app.seenSeal = seal
    if seal == app.candidateSeal:
        app.candidateCount += 1
    else:
        app.candidateSeal = seal
        app.candidateCount = 1
    if seal == None:
        app.lockedSeal = None
    elif (app.candidateCount >= app.holdFrames and app.lockedSeal != seal and
          len(app.recentSeals) < 3):
        formSeal(app, seal)
        app.lockedSeal = seal

def checkRelease(app):
    # Releases the spell when 3 seals are ready and the hands are pulled apart
    # quickly: the wrist gap grows by 2+ hand sizes within app.releaseFrames
    # frames and ends wide open, while no seal is being held.
    if len(app.handPoints) != 2:
        app.gapHistory = []
        return
    gap = getMeasurements(app.handPoints)['wristGap']
    app.gapHistory.append(gap)
    if len(app.gapHistory) > app.releaseFrames:
        app.gapHistory.pop(0)
    if (len(app.recentSeals) == 3 and app.seenSeal == None and
        gap - min(app.gapHistory) >= 1.5 and gap > 2.6):
        castSpell(app)
        app.gapHistory = []

def getCameraRect(app):
    # Returns (left, top, width, height) of the camera picture inside the camera
    # area, keeping the camera's 4:3 shape.
    areaLeft, areaTop = 20, 60
    areaWidth = app.width * 0.65 - 40
    areaHeight = app.height - 80
    width = areaWidth
    height = width * app.camHeight / app.camWidth # height / width = camHeight / camWidth
    if height > areaHeight:
        height = areaHeight
        width = height * app.camWidth / app.camHeight
    left = areaLeft + (areaWidth - width) / 2
    top = areaTop + (areaHeight - height) / 2
    return (left, top, width, height)

# ================================================================
#  Spell effects
# ================================================================

EFFECT_NAMES = ['flame', 'sword', 'stamp', 'drop', 'petal']
EFFECT_RATIOS = {'flame': 1.5, 'sword': 4, 'stamp': 1, 'drop': 4/3, 'petal': 1}

def loadEffectImages(app):
    # Loads every faction's effect pictures once, e.g. 'demonic_sword'.
    images = dict()
    for faction in app.styles:
        for name in EFFECT_NAMES:
            key = f'{faction}_{name}'
            images[key] = CMUImage(Image.open(f'{key}.png'))
    return images

def getEffectArea(app):
    # The camera area on the left, where effects play.
    return (20, 60, app.width * 0.65 - 40, app.height - 80)

def getSpellOrigin(app):
    # Where the spell starts: the middle of the palms if hands are visible,
    # otherwise near the bottom middle of the camera area.
    if len(app.handPoints) > 0 and app.cameraImage != None:
        left, top, width, height = getCameraRect(app)
        scale = width / app.camWidth
        xs, ys = [], []
        for hand in app.handPoints:
            for i in [0, 5, 9, 13, 17]:              # wrist + 4 finger bases = palm
                xs.append(hand[i][0])
                ys.append(hand[i][1])
        return (left + sum(xs) / len(xs) * scale, top + sum(ys) / len(ys) * scale)
    left, top, width, height = getEffectArea(app)
    return (left + width / 2, top + height * 0.7)

def startSpell(app, index):
    # Starts the effect for spell number index (same order as app.spellNames).
    x, y = getSpellOrigin(app)
    app.spell = {'kind': app.spellNames[index], 'step': 0, 'x': x, 'y': y}
    app.lastEffectTime = time.time()

def addParticle(app, x, y, dx, dy, life, size, image=None, color=None,
                angle=0, spin=0, gravity=0, sway=0, shrink=1, ring=False):
    # Adds one moving piece. image: an effect name like 'flame' (or None for a
    # dot); ring=True draws a growing circle outline instead.
    app.particles.append({'x': x, 'y': y, 'dx': dx, 'dy': dy, 'life': life,
                          'maxLife': life, 'size': size, 'image': image,
                          'color': color, 'angle': angle, 'spin': spin,
                          'gravity': gravity, 'sway': sway, 'shrink': shrink,
                          'ring': ring})
    if len(app.particles) > 160:                     # keep it fast
        app.particles.pop(0)

def randomSpark(app):
    # One of the current faction's spark colors.
    return random.choice(app.styles[app.faction]['sparks'])

def updateSpell(app):
    # Advances the spell playing now by one step.
    if app.spell == None:
        return
    kind, step = app.spell['kind'], app.spell['step']
    if kind == 'Fire':
        updateFire(app, step)
    elif kind == 'Water':
        updateWater(app, step)
    elif kind == 'Wood':
        updateWood(app, step)
    elif kind == 'Earth':
        updateEarth(app, step)
    elif kind == 'Metal':
        updateMetal(app, step)
    app.spell['step'] += 1
    if app.spell['step'] >= app.spellLength:
        app.spell = None

def updateFire(app, step):
    # Fire dragon: a long trail of flames spiraling up from the palms with a
    # bigger flame as its head, then fire pillars rising from the ground.
    left, top, width, height = getEffectArea(app)
    t = step / app.spellLength
    angle = step * 0.22
    radius = 40 + 140 * t
    headX = app.spell['x'] + math.cos(angle) * radius
    headY = app.spell['y'] - t * height * 0.6
    for i in range(3): #body
        addParticle(app, headX + random.uniform(-10, 10), headY + random.uniform(-10, 10),
                    random.uniform(-1, 1), random.uniform(-1.5, 0), 32,
                    95 - 30 * t, image='flame', angle=random.uniform(-20, 20),
                    shrink=0.96)
    if step % 2 == 0:
        addParticle(app, headX, headY, 0, -1, 8, 130, image='flame')     # head
    addParticle(app, headX, headY, random.uniform(-3, 3), random.uniform(-4, -1),
                30, random.uniform(2, 4), color=randomSpark(app)) #particles
    if step > 35 and step % 5 == 0: #fireconesfromground
        x = random.uniform(left + 30, left + width - 30)
        addParticle(app, x, top + height - 10, 0, random.uniform(-7, -5), 30,
                    90, image='flame', shrink=0.97)

def updateWater(app, step):
    # Water dragon: drops circle the area, then rain falls with ripples.
    left, top, width, height = getEffectArea(app)
    cx, cy = left + width / 2, top + height / 2
    angle = step * 0.17
    headX = cx + math.cos(angle) * width * 0.38
    headY = cy + math.sin(angle) * height * 0.3
    addParticle(app, headX, headY, 0, 0, 26, 42, image='drop',
                angle=math.degrees(angle) + 180, shrink=0.96)
    if step > 25:
        for i in range(2):
            addParticle(app, random.uniform(left, left + width), top + 5, 0,
                        random.uniform(9, 12), 50, 16, image='drop')
    if step > 30 and step % 4 == 0:
        x = random.uniform(left + 30, left + width - 30)
        y = random.uniform(top + height * 0.75, top + height - 15)
        addParticle(app, x, y, 0, 0, 30, 40, color=randomSpark(app), ring=True)

def updateWood(app, step):
    # Petals burst out of the palms, then keep drifting down from the sky.
    left, top, width, height = getEffectArea(app)
    if step < 18:
        for i in range(4):
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(3, 7)
            addParticle(app, app.spell['x'], app.spell['y'], math.cos(angle) * speed,
                        math.sin(angle) * speed - 2, 70, random.uniform(22, 34),
                        image='petal', angle=random.uniform(0, 360),
                        spin=random.uniform(-6, 6), gravity=0.08, sway=1.2)
    elif step % 2 == 0:
        addParticle(app, random.uniform(left, left + width), top + 5,
                    random.uniform(-0.5, 0.5), random.uniform(1.5, 3), 90,
                    random.uniform(18, 28), image='petal',
                    angle=random.uniform(0, 360), spin=random.uniform(-4, 4),
                    sway=1.5)

def updateEarth(app, step):
    # A giant seal stamp falls from the sky; when it lands the screen shakes
    # and dust bursts out. (The stamp itself is drawn in drawSpell.)
    if step == 18:
        app.shakeTimer = 15
        left, top, width, height = getEffectArea(app)
        groundY = top + height * 0.6
        for i in range(45):
            angle = random.uniform(math.pi, 2 * math.pi)       # upward half
            speed = random.uniform(2, 8)
            addParticle(app, app.spell['x'] + random.uniform(-60, 60), groundY + 80,
                        math.cos(angle) * speed, math.sin(angle) * speed, 40,
                        random.uniform(3, 7), color=randomSpark(app), gravity=0.25)

def updateMetal(app, step):
    # Flying swords circle the palms, then shoot out (drawn in drawSpell);
    # sparks fly when they launch.
    if step == 35:
        for i in range(30):
            angle = random.uniform(0, 2 * math.pi)
            addParticle(app, app.spell['x'], app.spell['y'], math.cos(angle) * 6,
                        math.sin(angle) * 6, 25, 3, color=randomSpark(app))

def updateEffects(app):
    # Runs as many effect steps as real time requires (at most 4 per frame), so
    # effects play at the same speed even when the camera slows the app down.
    now = time.time()
    steps = int((now - app.lastEffectTime) * app.effectRate)
    if steps > 0:
        app.lastEffectTime += steps / app.effectRate
        for i in range(min(steps, 4)):
            updateSpell(app)
            updateParticles(app)
        if steps > 4:                     # far behind: drop the extra time
            app.lastEffectTime = now
    updateShake(app)

def updateParticles(app):
    # Moves, spins, shrinks and ages every particle; removes the finished ones.
    alive = []
    for p in app.particles:
        age = p['maxLife'] - p['life']
        p['x'] += p['dx'] + math.sin(age * 0.15) * p['sway']
        p['y'] += p['dy']
        p['dy'] += p['gravity']
        p['angle'] += p['spin']
        p['size'] *= p['shrink']
        p['life'] -= 1
        if p['life'] > 0 and p['size'] > 1:
            alive.append(p)
    app.particles = alive

def updateShake(app):
    # Picks a small random offset while the screen is shaking.
    if app.shakeTimer > 0:
        app.shakeTimer -= 1
        app.shakeX = random.uniform(-8, 8)
        app.shakeY = random.uniform(-8, 8)
    else:
        app.shakeX = app.shakeY = 0

def drawParticles(app):
    # Draws every particle, fading out as its life runs down.
    for p in app.particles:
        opacity = max(0, min(100, 100 * p['life'] / p['maxLife'] * 1.5))
        x, y = p['x'] + app.shakeX, p['y'] + app.shakeY
        if p['image'] != None:
            image = app.effectImages[f"{app.faction}_{p['image']}"]
            ratio = EFFECT_RATIOS[p['image']]
            drawImage(image, x, y, width=p['size'], height=p['size'] * ratio,
                      rotateAngle=p['angle'], opacity=opacity, align='center')
        elif p['ring']:
            grown = p['size'] * (1 - p['life'] / p['maxLife']) + 2
            drawCircle(x, y, grown, fill=None, border=p['color'],
                       borderWidth=2, opacity=opacity)
        else:
            drawCircle(x, y, p['size'], fill=p['color'], opacity=opacity)

def drawSpell(app):
    # Draws the parts of a spell that follow a fixed path instead of particles:
    # the falling stamp (Earth) and the circling swords (Metal).
    if app.spell == None:
        return
    kind, step = app.spell['kind'], app.spell['step']
    if kind == 'Earth':
        drawFallingStamp(app, step)
    elif kind == 'Metal':
        drawFlyingSwords(app, step)

def drawFallingStamp(app, step):
    # The stamp drops (speeding up) until step 18, then stays and fades.
    left, top, width, height = getEffectArea(app)
    size = min(width, height) * 0.5
    landY = top + height * 0.6
    if step < 18:
        t = (step / 18) ** 2
        y = top - size + (landY - top + size) * t
        opacity = 100
    else:
        y = landY
        opacity = max(0, 100 - (step - 18) * 2)
    image = app.effectImages[f'{app.faction}_stamp']
    drawImage(image, app.spell['x'] + app.shakeX, y + app.shakeY, width=size,
              height=size, opacity=opacity, align='center')

def drawFlyingSwords(app, step):
    # 12 swords circle the palms (growing ring) for 35 steps, then all shoot
    # outward; a final slash line crosses the area at the end.
    image = app.effectImages[f'{app.faction}_sword']
    count = 12
    for i in range(count):
        angle = 2 * math.pi * i / count + step * 0.12
        if step < 35:
            radius = 20 + step * 3
        else:
            radius = 125 + (step - 35) ** 2 * 1.2
        x = app.spell['x'] + math.cos(angle) * radius
        y = app.spell['y'] + math.sin(angle) * radius
        opacity = 100 if step < 55 else max(0, 100 - (step - 55) * 6)
        drawImage(image, x, y, width=18, height=72, align='center',
                  rotateAngle=math.degrees(angle) + 90, opacity=opacity)
    if step > 55:
        left, top, width, height = getEffectArea(app)
        opacity = max(0, 100 - (step - 55) * 5)
        drawLine(left + 20, top + height - 20, left + width - 20, top + 20,
                 fill='white', lineWidth=6, opacity=opacity)
        drawLine(left + 20, top + height - 20, left + width - 20, top + 20,
                 fill=app.styles[app.faction]['trim'], lineWidth=2, opacity=opacity)

# ================================================================
#  Screen 1: chaos (title)
# ================================================================

def chaos_redrawAll(app):
    # Title screen: black void with faint rings, a gold title and pulsing hint.
    cx, cy = app.width/2, app.height/2
    drawRect(0, 0, app.width, app.height, fill='black')
    for i in range(6):
        drawCircle(cx, cy, 60 + i * 55, fill=None, border='gold',
                   borderWidth=1, opacity=25 - i * 4)
    drawTitle(app, 'Before Heaven and Earth', cx, cy - 20, 36, 'gold', 'gold')
    drawLabel('Yin and Yang are not yet divided', cx, cy + 30,
              fill='lightGray', size=15, font=app.titleFont, italic=True, bold=True)
    pulse = 50 + 40 * math.sin(app.stepCount / 8)
    drawLabel('Click to begin', cx, cy + 110, fill='white', size=14,
              font=app.bodyFont, opacity=pulse, bold=True)
    drawCredit(app, 'gray')

def chaos_onStep(app):
    # Advances the step counter so the hint text pulses.
    app.stepCount += 1

def chaos_onMousePress(app, mouseX, mouseY):
    # Any click goes to the faction choice screen.
    setActiveScreen('choose')

# ================================================================
#  Screen 2: choose (pick a faction, then ink spreads)
# ================================================================

def choose_redrawAll(app):
    # Faction choice: three plaque buttons with a motto under each,
    # then the ink circle on top while the transition plays.
    cx = app.width/2
    drawRect(0, 0, app.width, app.height, fill='black')
    drawTitle(app, 'Choose Your Path', cx, app.height/2 - 80, 32, 'gold', 'gold')
    for key, label, left, top, width, height in getFactionButtons(app):
        style = app.styles[key]
        drawButton(app, label, left, top, width, height,
                   style['bg'], style['text'], style['trim'])
        drawLabel(style['motto'], left + width/2, top + height + 22,
                  fill='lightGray', size=15, font=app.titleFont, italic=True, bold=True)
    drawCredit(app, 'gray')
    if app.transitioning and app.inkR > 0:
        inkColor = app.styles[app.faction]['bg']
        drawCircle(app.inkX, app.inkY, app.inkR, fill=inkColor)

def choose_onMouseMove(app, mouseX, mouseY):
    # Remembers the mouse position for button hover.
    app.mouseX, app.mouseY = mouseX, mouseY

def choose_onMousePress(app, mouseX, mouseY):
    # Clicking a faction button picks it and starts the ink spread and music.
    if app.transitioning:
        return
    for key, label, left, top, width, height in getFactionButtons(app):
        if pointInRect(mouseX, mouseY, left, top, width, height):
            app.faction = key
            app.inkX = mouseX
            app.inkY = mouseY
            app.inkR = 0
            app.transitioning = True
            playFactionMusic(app)
            return

def choose_onStep(app):
    # Grows the ink circle; once it covers the screen, go to the guide.
    if app.transitioning:
        app.inkR += 20
        diagonal = (app.width**2 + app.height**2) ** 0.5
        if app.inkR > diagonal:
            app.transitioning = False
            setActiveScreen('guide')

# ================================================================
#  Screen 3: guide (learn the 5 seals)
# ================================================================

def guide_redrawAll(app):
    # Seal guide: the 5 hand-seal pictures on soft discs, names, and a start button.
    if app.faction == None:
        return
    style = app.styles[app.faction]
    drawImage(style['image'], 0, 0, width=app.width, height=app.height)
    drawRect(0, 0, app.width, app.height, fill='white', opacity=45)
    drawTitle(app, 'Seal Guide', app.width/2, 60, 32, 'black', style['trim'])
    drawLabel(style['name'], app.width/2, 112, fill=style['accent'], size=16,
              font=app.titleFont, italic=True, bold=True)

    spacing = app.width / 6
    baseSize = min(spacing * 0.9, app.height * 0.3)
    iconY = app.height/2 - 20
    for i in range(len(app.seals)):
        iconX = spacing * (i + 1)
        size = baseSize * app.sealScales[i]
        drawCircle(iconX, iconY, baseSize * 0.55, fill='white', opacity=55,
                   border=style['trim'], borderWidth=1)
        drawImage(app.sealImages[i], iconX, iconY,
                  width=size, height=size, align='center')
        drawLabel(app.seals[i], iconX, iconY + baseSize/2 + 28,
                  fill='black', size=20, font=app.titleFont, bold=True)
        drawLabel(f'Press {i+1}', iconX, iconY + baseSize/2 + 52,
                  fill='dimGray', size=15, font=app.bodyFont, bold=True)

    left, top, width, height = getStartButton(app)
    drawButton(app, 'Begin Jieyin', left, top, width, height,
               style['accent'], 'white', style['trim'])
    drawCredit(app, 'black')

def guide_onMouseMove(app, mouseX, mouseY):
    # Remembers the mouse position for button hover.
    app.mouseX, app.mouseY = mouseX, mouseY

def guide_onMousePress(app, mouseX, mouseY):
    # Clicking "Begin Jieyin" opens the camera and goes to the casting screen.
    left, top, width, height = getStartButton(app)
    if pointInRect(mouseX, mouseY, left, top, width, height):
        startCamera(app)
        setActiveScreen('cultivate')

# ================================================================
#  Screen 4: cultivate (casting: camera on the left, hints on the right)
# ================================================================

def cultivate_redrawAll(app):
    # Casting screen: camera area on the left, spell list and seals on the right.
    if app.faction == None:
        return
    style = app.styles[app.faction]
    drawImage(style['image'], app.shakeX - 8, app.shakeY - 8,
              width=app.width + 16, height=app.height + 16)
    drawCameraArea(app, style)
    drawSpell(app)
    drawParticles(app)
    drawReleaseHint(app, style)
    drawMessage(app, style)
    drawHintPanel(app, style)

    left, top, width, height = getBackButton(app)
    drawButton(app, 'Return to Chaos', left, top, width, height,
               style['accent'], 'white', style['trim'])
    drawCredit(app, style['text'])

def drawCameraArea(app, style):
    # Left side: the live camera picture with fingertip dots and the seal being
    # seen, or a placeholder if there is no camera. Also shows the cast message.
    camRight = app.width * 0.65
    areaLeft, areaTop = 20, 60
    areaWidth, areaHeight = camRight - 40, app.height - 80
    drawRect(areaLeft, areaTop, areaWidth, areaHeight, fill='black', opacity=35)

    if app.cameraImage != None:
        left, top, width, height = getCameraRect(app)
        drawImage(app.cameraImage, left, top, width=width, height=height)
        drawFingertips(app, style, left, top, width / app.camWidth)
        if app.seenSeal != None:
            drawLabel(f'Seeing: {app.seals[app.seenSeal]}', left + width/2,
                      top + 25, fill='white', size=18, font=app.bodyFont, bold=True)

    else:
        text = 'Camera not available - use keys 1-5' if app.cameraError else 'Camera'
        drawLabel(text, areaLeft + areaWidth/2, areaTop + areaHeight/2 - 20,
                  fill='white', size=18, font=app.bodyFont, opacity=60, bold=True)

    drawRect(areaLeft, areaTop, areaWidth, areaHeight, fill=None,
             border=style['trim'], borderWidth=2)

def drawReleaseHint(app, style):
    # Once 3 seals are formed, a big pulsing hint in the middle of the camera
    # area tells the player how to release the spell.
    if len(app.recentSeals) < 3 or app.spell != None:
        return
    left, top, width, height = getEffectArea(app)
    cx, cy = left + width/2, top + height/2
    pulse = 70 + 30 * math.sin(time.time() * 6)
    drawRect(cx, cy, width * 0.85, 90, fill='black', opacity=45, align='center')
    drawLabel('Seals complete!', cx, cy - 20, fill=style['trim'], size=24,
              font=app.titleFont, bold=True, opacity=pulse)
    drawLabel('Pull your hands apart to release  (or press Space)', cx, cy + 18,
              fill='white', size=15, font=app.bodyFont, bold=True)

def drawMessage(app, style):
    # The cast result, drawn on top of the effects in the camera area.
    if app.message != '':
        left, top, width, height = getEffectArea(app)
        x, y = left + width/2, top + 45
        drawLabel(app.message, x + 1, y + 1, fill='black', size=28,
                  font=app.titleFont, bold=True, opacity=25)
        drawLabel(app.message, x, y, fill=style['trim'], size=28,
                  font=app.titleFont, bold=True)

def drawFingertips(app, style, left, top, scale):
    # Draws a dot on each fingertip so the player can see the hands are tracked.
    for hand in app.handPoints:
        for i in [4, 8, 12, 16, 20]:
            x, y = hand[i]
            drawCircle(left + x * scale, top + y * scale, 5, fill=style['trim'],
                       border='black', borderWidth=1)

def drawHintPanel(app, style):
    # Right side: faction name, the spell list (rows that match the seals
    # formed so far are highlighted), the seals formed, and key hints.
    panelLeft = app.width * 0.65
    panelWidth = app.width - panelLeft - 20
    panelX = panelLeft + panelWidth/2
    drawPanel(panelLeft, 60, panelWidth, app.height - 80, 'white', style['trim'])
    drawTitle(app, style['name'], panelX, 92, 20, 'black', style['trim'])

    # spell list
    spells = getSpells(app)
    rowGap = app.height * 0.07
    smallSize = min(panelWidth / 7, rowGap * 0.9)
    for row in range(len(spells)):
        y = app.height * 0.24 + row * rowGap
        if startsWith(spells[row], app.recentSeals):
            drawRect(panelLeft + 8, y - rowGap * 0.48, panelWidth - 16, rowGap * 0.96,
                     fill=style['trim'], opacity=35)
        drawLabel(app.spellNames[row], panelLeft + 18, y, fill='black',
                  size=15, font=app.titleFont, bold=True, align='left')
        for j in range(3):
            x = panelLeft + panelWidth * 0.5 + j * (smallSize + 6)
            drawImage(app.sealImages[spells[row][j]], x, y,
                      width=smallSize, height=smallSize, align='center')

    # seals formed so far
    sealsTop = app.height - 210
    drawLine(panelLeft + 15, sealsTop - 20, panelLeft + panelWidth - 15,
             sealsTop - 20, fill=style['trim'], lineWidth=1)
    drawLabel('Your Seals', panelX, sealsTop, fill='black', size=16,
              font=app.titleFont, bold=True)
    iconSize = min(panelWidth / 4, 64)
    for i in range(3):
        x = panelLeft + panelWidth * (i + 1) / 4
        y = sealsTop + 55
        drawCircle(x, y, iconSize * 0.55, fill=None, border=style['trim'],
                   borderWidth=1, opacity=70)
        if i < len(app.recentSeals):
            index = app.recentSeals[i]
            drawImage(app.sealImages[index], x, y,
                      width=iconSize, height=iconSize, align='center')
            drawLabel(app.seals[index], x, y + iconSize * 0.55 + 12,
                      fill='black', size=14, font=app.bodyFont, bold=True)
    drawLabel('Q-T cast spell directly', panelX, app.height - 78,
              fill='dimGray', size=13, font=app.bodyFont, bold=True)
    drawLabel('1-5 seal  |  Space release', panelX, app.height - 60,
              fill='dimGray', size=13, font=app.bodyFont, bold=True)
    drawLabel('G guide  |  M mute', panelX, app.height - 42,
              fill='dimGray', size=13, font=app.bodyFont, bold=True)

def cultivate_onKeyPress(app, key):
    # Keys: 1-5 form a seal, Space releases, G opens the guide, M mutes music,
    # Q-T cast each spell directly (grading shortcut).
    key = key.lower()
    if key == 'g':
        setActiveScreen('guide')
    elif key == 'm':
        app.muted = not app.muted
        if app.muted:
            stopAllMusic(app)
        else:
            playFactionMusic(app)
    elif key == 'space':
        castSpell(app)
    elif key in ['1', '2', '3', '4', '5']:
        formSeal(app, int(key) - 1)
    elif key in ['q', 'w', 'e', 'r', 't']:
        spellKeys = ['q', 'w', 'e', 'r', 't']
        index = spellKeys.index(key)
        startSpell(app, index)
        app.message = f'{app.spellNames[index]} spell cast!'
        app.messageTimer = app.spellLength
        app.recentSeals = []

def cultivate_onMouseMove(app, mouseX, mouseY):
    # Remembers the mouse position for button hover.
    app.mouseX, app.mouseY = mouseX, mouseY

def cultivate_onMousePress(app, mouseX, mouseY):
    # Clicking "Return to Chaos" resets everything and goes back to the title.
    left, top, width, height = getBackButton(app)
    if pointInRect(mouseX, mouseY, left, top, width, height):
        returnToChaos(app)

def cultivate_onStep(app):
    # Reads the camera, plays the spell effect, then counts down the message.
    updateCamera(app)
    updateEffects(app)
    if app.messageTimer > 0:
        app.messageTimer -= 1
        if app.messageTimer == 0:
            app.message = ''

# ================================================================
#  Start
# ================================================================

runAppWithScreens(initialScreen='chaos', width=800, height=600)