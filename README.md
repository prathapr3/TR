# Vision-Based UI Automation

Record and replay UI interactions using LLM vision to adapt to UI changes.

## Features

- **Vision-based recording**: Captures screenshots at each action
- **LLM analysis**: Automatically summarizes the workflow
- **Adaptive replay**: Uses vision to find UI elements even if layout changes
- **User-in-the-loop**: Pause before each action for verification

## Setup

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY="your-api-key"
```

### macOS Accessibility Permissions

On macOS, you must grant accessibility permissions:

1. Open **System Settings**
2. Go to **Privacy & Security** > **Accessibility**
3. Click the lock icon and authenticate
4. Find your **Terminal** app (or iTerm, etc.) in the list
5. Toggle it **ON**
6. If your terminal isn't listed, click **+** to add it

The program will check for permissions and guide you if they're missing.

## Usage

### Record a session
```bash
python recorder.py
```
- Perform your UI interactions (clicks, scrolls)
- Press **Ctrl+C** in the terminal to stop recording
- LLM automatically analyzes and summarizes the workflow
- Saves to `recording_YYYYMMDD_HHMMSS/` directory

### Replay a session
```bash
# Normal replay - LLM finds elements automatically
python player.py recording_20250117_123456/

# User-in-the-loop mode - verify each action
python player.py recording_20250117_123456/ --user-in-loop
```

## How It Works

**Recording:**
1. Captures screenshot before each action
2. Records action type and coordinates
3. LLM analyzes all screenshots to understand the workflow

**Replay:**
1. For each action, LLM compares original screenshot with current screen
2. Identifies the target UI element in the current screen
3. Calculates new coordinates (adapts to layout changes)
4. Executes the action at the identified location

## User-in-the-Loop Mode

Pauses before each action:
- Shows what element will be clicked and why
- Press SPACE to execute
- Press ESC to abort

Perfect for handling loops, errors, or verifying critical actions.
