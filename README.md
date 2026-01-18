# Mouse & Keyboard Automation Recorder

Record and replay mouse/keyboard interactions with user-in-the-loop support.

## Setup

```bash
pip install -r requirements.txt
```

## Usage

### Record a session
```bash
python recorder.py
```
- Perform your mouse clicks and keyboard actions
- Press ESC to stop recording
- Recording saved as `recording_YYYYMMDD_HHMMSS.json`

### Replay a session
```bash
# Normal replay
python player.py recording_20250117_123456.json

# User-in-the-loop mode (pause before each click)
python player.py recording_20250117_123456.json --user-in-loop

# Faster playback
python player.py recording_20250117_123456.json --speed 2.0
```

## User-in-the-Loop Mode

When enabled, playback pauses before each mouse click:
- Press SPACE to execute the next click
- Press ESC to stop playback

This allows you to verify the state before critical actions or handle unexpected conditions.
