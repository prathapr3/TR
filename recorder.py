#!/usr/bin/env python3
"""Records mouse/keyboard events with screenshots and LLM analysis."""

import json
import time
import base64
from datetime import datetime
from pathlib import Path
from pynput import mouse, keyboard
from pynput.mouse import Button, Controller as MouseController
from pynput.keyboard import Key, Controller as KeyboardController
from PIL import ImageGrab
import anthropic
import sys
import os


class VisionRecorder:
    def __init__(self, api_key=None):
        self.actions = []
        self.screenshots_dir = None
        self.start_time = None
        self.recording = False
        self.last_screenshot_time = 0
        self.screenshot_interval = 0.5  # Capture on significant events only
        self.api_key = api_key
        self.stop_recording = False
        self.pressed_keys = set()  # Track modifier keys
        
    def check_accessibility(self):
        """Check if accessibility permissions are granted."""
        try:
            # Try to get current mouse position - this will fail if no permissions
            controller = MouseController()
            pos = controller.position
            return True
        except Exception:
            return False
        
    def start(self):
        """Start recording with screenshots."""
        # Check accessibility first
        if not self.check_accessibility():
            print("\n⚠️  ACCESSIBILITY PERMISSIONS REQUIRED ⚠️")
            print("\nThis app needs permission to monitor keyboard and mouse events.")
            print("\nTo grant permission:")
            print("1. Open System Settings")
            print("2. Go to Privacy & Security > Accessibility")
            print("3. Click the lock icon and authenticate")
            print("4. Find your Terminal app in the list (or click '+' to add it)")
            print("5. Toggle it ON")
            print("6. Restart this program\n")
            sys.exit(1)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        self.screenshots_dir = Path(f"recording_{timestamp}")
        self.screenshots_dir.mkdir(exist_ok=True)
        
        self.actions = []
        self.start_time = time.time()
        self.recording = True
        self.stop_recording = False
        self.pressed_keys = set()  # Track currently pressed keys
        
        print(f"\n✓ Recording started. Saving to {self.screenshots_dir}/")
        print("\n" + "="*60)
        print("  Recording mouse clicks, scrolls, and key presses")
        print("  Press Ctrl+C in this terminal to STOP recording")
        print("="*60 + "\n")
        
        # Capture initial state
        self._capture_screenshot("initial")
        
        # Start listeners with error handling
        try:
            mouse_listener = mouse.Listener(
                on_click=self.on_click_handler,
                on_scroll=self.on_scroll_handler
            )
            
            keyboard_listener = keyboard.Listener(
                on_press=self.on_key_press_handler,
                on_release=self.on_key_release_handler
            )
            
            mouse_listener.start()
            keyboard_listener.start()
            
            print("✓ Mouse listener started")
            print("✓ Keyboard listener started")
            print("\nTry clicking or pressing keys to test...\n")
            
            # Wait for stop signal (Ctrl+C)
            try:
                while not self.stop_recording:
                    time.sleep(0.1)
            except KeyboardInterrupt:
                print("\n\nStopping recording...")
                self.stop_recording = True
            
            mouse_listener.stop()
            keyboard_listener.stop()
            
            # Give listeners time to stop
            time.sleep(0.2)
            
        except Exception as e:
            print(f"\n✗ Error starting listeners: {e}")
            import traceback
            traceback.print_exc()
        
    def _capture_screenshot(self, action_id):
        """Capture and save screenshot."""
        screenshot = ImageGrab.grab()
        filename = f"{action_id}.png"
        filepath = self.screenshots_dir / filename
        screenshot.save(filepath)
        return filename
    
    def on_click_handler(self, x, y, button, pressed):
        """Handle mouse click events."""
        try:
            if self.recording and pressed:
                action_id = f"action_{len(self.actions):03d}"
                print(f"[DEBUG] Capturing screenshot for click at ({x}, {y})...")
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
                print(f"✓ Recorded click #{len(self.actions)} at ({x}, {y})")
        except Exception as e:
            print(f"✗ Error in click handler: {e}")
            import traceback
            traceback.print_exc()
    
    def on_scroll_handler(self, x, y, dx, dy):
        """Handle scroll events."""
        try:
            if self.recording:
                action_id = f"action_{len(self.actions):03d}"
                print(f"[DEBUG] Capturing screenshot for scroll at ({x}, {y})...")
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
                print(f"✓ Recorded scroll #{len(self.actions)} at ({x}, {y})")
        except Exception as e:
            print(f"✗ Error in scroll handler: {e}")
            import traceback
            traceback.print_exc()
    
    def on_key_press_handler(self, key):
        """Handle key press events."""
        try:
            if not self.recording:
                return
            
            key_str = self._key_to_string(key)
            print(f"[DEBUG] Key pressed: {key_str}")
            
            # Avoid duplicate events for held keys
            if key_str in self.pressed_keys:
                return
            
            self.pressed_keys.add(key_str)
            
            # Capture screenshot for significant keys (not every character)
            significant_keys = [
                'Key.tab', 'Key.enter', 'Key.cmd', 'Key.cmd_r', 
                'Key.ctrl', 'Key.ctrl_r', 'Key.alt', 'Key.alt_r',
                'Key.shift', 'Key.shift_r', 'Key.space', 'Key.esc'
            ]
            
            # Also capture for Cmd+Tab (app switching)
            is_cmd_pressed = 'Key.cmd' in self.pressed_keys or 'Key.cmd_r' in self.pressed_keys
            is_tab = key_str == 'Key.tab'
            
            if key_str in significant_keys or (is_cmd_pressed and is_tab):
                action_id = f"action_{len(self.actions):03d}"
                
                # Small delay to let the UI update (especially for Cmd+Tab)
                if is_cmd_pressed and is_tab:
                    print(f"[DEBUG] Cmd+Tab detected, waiting for UI update...")
                    time.sleep(0.3)  # Wait for app switcher to appear
                
                print(f"[DEBUG] Capturing screenshot for key: {key_str}...")
                screenshot = self._capture_screenshot(action_id)
                
                self.actions.append({
                    'id': action_id,
                    'type': 'key_press',
                    'time': time.time() - self.start_time,
                    'key': key_str,
                    'modifiers': list(self.pressed_keys),
                    'screenshot': screenshot
                })
                print(f"✓ Recorded key press #{len(self.actions)}: {key_str}")
        
        except Exception as e:
            print(f"✗ Error in key press handler: {e}")
            import traceback
            traceback.print_exc()
    
    def on_key_release_handler(self, key):
        """Handle key release events."""
        try:
            if not self.recording:
                return
            
            key_str = self._key_to_string(key)
            self.pressed_keys.discard(key_str)
        
        except Exception as e:
            print(f"Error in key release handler: {e}")
    
    def _key_to_string(self, key):
        """Convert key object to string."""
        try:
            if hasattr(key, 'char') and key.char is not None:
                return f"'{key.char}'"
            else:
                return str(key)
        except:
            return str(key)
    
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
        if not self.actions:
            print("\n⚠️  No actions recorded!")
            return None
        
        print(f"\n✓ Recorded {len(self.actions)} actions")
        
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
        
        print(f"✓ Saved recording to {metadata_file}")
        return self.screenshots_dir


if __name__ == '__main__':
    import sys
    import os
    
    api_key = os.getenv('ANTHROPIC_API_KEY')
    if not api_key and len(sys.argv) > 1:
        api_key = sys.argv[1]
    
    if not api_key:
        print("\n⚠️  Warning: ANTHROPIC_API_KEY not set")
        print("Recording will work, but LLM analysis will be skipped.")
        print("Set it with: export ANTHROPIC_API_KEY='your-key'\n")
    
    recorder = VisionRecorder(api_key=api_key)
    recorder.start()
    recorder.save()
