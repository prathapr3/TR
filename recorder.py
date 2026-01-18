#!/usr/bin/env python3
"""Records mouse/keyboard events with screenshots and LLM analysis."""

import json
import time
import base64
from datetime import datetime
from pathlib import Path
from pynput import mouse, keyboard
from PIL import ImageGrab
import anthropic


class VisionRecorder:
    def __init__(self, api_key=None):
        self.actions = []
        self.screenshots_dir = None
        self.start_time = None
        self.recording = False
        self.last_screenshot_time = 0
        self.screenshot_interval = 0.5  # Capture on significant events only
        self.api_key = api_key
        
    def start(self):
        """Start recording with screenshots."""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        self.screenshots_dir = Path(f"recording_{timestamp}")
        self.screenshots_dir.mkdir(exist_ok=True)
        
        self.actions = []
        self.start_time = time.time()
        self.recording = True
        print(f"Recording started. Saving to {self.screenshots_dir}/")
        print("Press ESC to stop.")
        
        # Capture initial state
        self._capture_screenshot("initial")
        
        mouse_listener = mouse.Listener(on_click=self._on_click, on_scroll=self._on_scroll)
        keyboard_listener = keyboard.Listener(on_press=self._on_key_press)
        
        mouse_listener.start()
        keyboard_listener.start()
        keyboard_listener.join()
        mouse_listener.stop()
        
    def _capture_screenshot(self, action_id):
        """Capture and save screenshot."""
        screenshot = ImageGrab.grab()
        filename = f"{action_id}.png"
        filepath = self.screenshots_dir / filename
        screenshot.save(filepath)
        return filename
    
    def _on_click(self, x, y, button, pressed):
        if self.recording and pressed:
            action_id = f"action_{len(self.actions):03d}"
            screenshot = self._capture_screenshot(action_id)
            
            self.actions.append({
                'id': action_id,
                'type': 'click',
                'time': time.time() - self.start_time,
                'x': x,
                'y': y,
                'button': str(button),
                'screenshot': screenshot
            })
            print(f"Recorded click at ({x}, {y})")
    
    def _on_scroll(self, x, y, dx, dy):
        if self.recording:
            action_id = f"action_{len(self.actions):03d}"
            screenshot = self._capture_screenshot(action_id)
            
            self.actions.append({
                'id': action_id,
                'type': 'scroll',
                'time': time.time() - self.start_time,
                'x': x,
                'y': y,
                'dx': dx,
                'dy': dy,
                'screenshot': screenshot
            })
    
    def _on_key_press(self, key):
        if key == keyboard.Key.esc:
            self.recording = False
            return False
        
        if self.recording:
            action_id = f"action_{len(self.actions):03d}"
            screenshot = self._capture_screenshot(action_id)
            
            self.actions.append({
                'id': action_id,
                'type': 'key_press',
                'time': time.time() - self.start_time,
                'key': str(key),
                'screenshot': screenshot
            })
    
    def analyze_with_llm(self):
        """Use LLM to analyze and summarize the recorded flow."""
        if not self.api_key:
            print("No API key provided, skipping LLM analysis")
            return None
        
        print("\nAnalyzing recording with LLM...")
        client = anthropic.Anthropic(api_key=self.api_key)
        
        # Build analysis prompt with screenshots
        messages_content = [{
            "type": "text",
            "text": "Analyze this UI automation recording. For each action, describe what the user is doing and what UI element they're interacting with. Provide a high-level summary of the entire workflow.\n\n"
        }]
        
        for i, action in enumerate(self.actions):
            screenshot_path = self.screenshots_dir / action['screenshot']
            with open(screenshot_path, 'rb') as f:
                image_data = base64.standard_b64encode(f.read()).decode('utf-8')
            
            messages_content.append({
                "type": "text",
                "text": f"\nAction {i+1} ({action['type']}): "
            })
            messages_content.append({
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/png",
                    "data": image_data
                }
            })
        
        response = client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=2000,
            messages=[{"role": "user", "content": messages_content}]
        )
        
        analysis = response.content[0].text
        print(f"\nLLM Analysis:\n{analysis}\n")
        return analysis
    
    def save(self):
        """Save recording metadata and analysis."""
        # Run LLM analysis
        analysis = self.analyze_with_llm()
        
        metadata = {
            'recorded_at': datetime.now().isoformat(),
            'duration': self.actions[-1]['time'] if self.actions else 0,
            'screenshots_dir': str(self.screenshots_dir),
            'analysis': analysis,
            'actions': self.actions
        }
        
        metadata_file = self.screenshots_dir / 'metadata.json'
        with open(metadata_file, 'w') as f:
            json.dump(metadata, f, indent=2)
        
        print(f"Saved {len(self.actions)} actions to {metadata_file}")
        return self.screenshots_dir


if __name__ == '__main__':
    import sys
    import os
    
    api_key = os.getenv('ANTHROPIC_API_KEY')
    if not api_key and len(sys.argv) > 1:
        api_key = sys.argv[1]
    
    recorder = VisionRecorder(api_key=api_key)
    recorder.start()
    recorder.save()
