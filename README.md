
# Jieyin · 结印

*Ancient magic meets computer vision. Master the five elemental hand seals, choose your cultivation path, and bring spells to life with your own hands.*

**CMU 15-112 Term Project | Fall 2026**

[🎬 Watch Gameplay Demo](https://drive.google.com/file/d/12sUHC0wtvjjGmwNbQinw2QTiD5xR-4Z_/view?usp=sharing)

## Overview

Jieyin is a Python-based, webcam-controlled spellcasting game inspired by Chinese ink-wash painting, Xianxia mythology, and the Five Elements (五行).

Players choose a cultivation path, learn five elemental hand seals, and perform gesture sequences in front of a webcam to cast spells.

Developed during my first semester at Carnegie Mellon University, this project represents my first substantial experience integrating programming fundamentals, mathematical reasoning, computer vision, and interactive graphics into a complete application.

## Key Features

- Real-time webcam-based hand tracking
- Five elemental hand seals: Water, Fire, Metal, Earth, and Wood
- Geometry-based gesture classification
- Multi-frame gesture validation
- Dynamic two-handed spell release
- Three cultivation paths with distinct spell sequences
- Interactive seal guide and contextual gameplay hints
- Procedural particle effects and elemental animations
- Faction-specific visual themes and background music
- Keyboard-based alternative controls

## Technical Architecture

The application follows a real-time processing pipeline:

```text
Webcam Input
     |
OpenCV Frame Processing
     |
MediaPipe Hand Landmark Detection
     |
Geometric Feature Extraction
     |
Rule-Based Gesture Classification
     |
Temporal Validation
     |
Spell Sequence Matching
     |
Release Gesture Detection
     |
Real-Time Visual Effects
```

## Technical Implementation

### 1. Computer Vision

OpenCV captures, mirrors, resizes, and processes webcam frames.

MediaPipe Hand Landmarker detects up to two hands, providing 21 landmarks per hand. These landmarks serve as the input to my own gesture recognition logic.

### 2. Geometric Gesture Recognition

Rather than relying on a pretrained gesture classifier, I implemented rule-based hand-seal recognition using:

- Finger extension and relative joint positions
- Euclidean distances between hand landmarks
- Palm-size normalization
- Relative distances between both hands
- Special handling for partially occluded hands

Normalizing distances by hand size reduces sensitivity to changes in the player's distance from the camera.

### 3. Temporal Validation

To reduce accidental recognition and unstable gesture transitions, the system incorporates:

- Consecutive-frame validation
- Candidate gesture tracking
- Duplicate gesture prevention
- Gesture release detection
- Recent wrist-distance history

A hand seal must remain stable across multiple frames before it is registered.

After completing three seals, players release the spell by rapidly pulling their hands apart.

### 4. Spell Sequence Algorithms

Each spell consists of an ordered sequence of three elemental seals.

The three cultivation paths apply different transformations to the same base sequences:

| Path | Sequence Transformation |
| --- | --- |
| Righteous | Original sequence |
| Demonic | Reversed sequence |
| Chaos | Cyclic left rotation |

For example, the Fire spell uses:

- Righteous: Fire → Water → Metal
- Demonic: Metal → Water → Fire
- Chaos: Water → Metal → Fire

The application also highlights spells whose sequences match the player's current input.

### 5. Procedural Graphics & Animation

Each elemental spell features a distinct visual effect:

| Element | Visual Effect |
| --- | --- |
| Fire | Spiraling fire dragon and fire pillars |
| Water | Circling water dragon, rain, and ripples |
| Wood | Bursting and drifting petals |
| Earth | Falling stamp, screen shake, and dust |
| Metal | Twelve flying swords and a final slash |

Animations are driven by elapsed time rather than frame count, helping maintain consistent animation timing when camera processing affects the frame rate.

### 6. Application Design

The application uses an event-driven, multi-screen architecture:

- Chaos — title screen
- Choose Your Path — faction selection
- Seal Guide — interactive tutorial
- Cultivate — real-time spellcasting

Each cultivation path features its own visual identity, background music, and spell effects.

## Tech Stack

| Technology | Purpose |
| --- | --- |
| Python | Core application logic |
| OpenCV | Webcam capture and image processing |
| MediaPipe | Hand landmark detection |
| CMU Graphics | Interface, rendering, and event handling |
| Pillow | Image processing |
| Python Math Library | Geometric calculations |

## Installation & Usage

### Requirements

- Python
- CMU Graphics
- Webcam (optional for keyboard-based gameplay)

Install the required libraries:

```bash
python3 -m pip install cmu-graphics opencv-python mediapipe pillow
```

Clone the repository:

```bash
git clone https://github.com/helennnzmay/Jieyin.git
cd Jieyin
```

Run the application:

```bash
python3 main.py
```

Allow camera access when prompted.

The application uses `hand_landmarker.task`, a pretrained MediaPipe hand landmark model. If the model is missing, the program attempts to download it on first launch. Internet access is required for this download.

## Keyboard Controls

The game can also be played without a webcam.

| Key | Action |
| --- | --- |
| 1 | Water seal |
| 2 | Fire seal |
| 3 | Metal seal |
| 4 | Earth seal |
| 5 | Wood seal |
| Space | Release spell |
| Q | Cast Fire directly |
| W | Cast Water directly |
| E | Cast Wood directly |
| R | Cast Earth directly |
| T | Cast Metal directly |
| G | Return to seal guide |
| M | Toggle music |

## Development Process

This project was developed as my final programming project for CMU's 15-112: Fundamentals of Programming and Computer Science.

Having started learning Python during my first semester, I implemented the application incrementally, integrating individual components through repeated testing and debugging.

Key challenges included:

- Translating physical hand movements into mathematical representations
- Designing geometric rules for gesture classification
- Handling hand occlusion and unstable landmark detection
- Preventing unintended gesture repetition
- Coordinating camera processing with interactive graphics
- Maintaining consistent animation timing
- Integrating multiple application states into a cohesive experience

The project helped me develop a deeper understanding of computational problem-solving, algorithm design, debugging, and the relationship between mathematical concepts and practical software implementation.

## AI Assistance & Individual Contribution

The application logic, geometric gesture recognition rules, temporal validation, spell sequence matching, and gameplay mechanics were implemented by me through an incremental programming process.

AI tools were used to support learning, clarify technical concepts, troubleshoot issues, and generate visual assets.

MediaPipe provides pretrained hand landmark detection. The gesture classification and spellcasting logic are rule-based; I did not train a custom machine learning model.

This project is distinct from my independent AI-assisted rapid-prototyping projects.

## Limitations & Future Work

- Recognition accuracy depends on lighting, camera positioning, and hand visibility.
- Rule-based thresholds may not generalize equally well to every user.
- Future improvements could include adaptive gesture thresholds, systematic recognition accuracy evaluation, and more robust occlusion handling.

## Credits

- Google MediaPipe — hand landmark detection
- OpenCV — webcam capture and image processing
- CMU Graphics / CS Academy — graphics and interaction framework
- Freesound — background music
- ChatGPT — learning assistance and generated background artwork

See the accompanying credits documentation for additional attribution.

## Author

**Helen (Hengxuan) Zhou**

Statistics & Machine Learning  
Carnegie Mellon University

15-112 Term Project · Fall 2026
