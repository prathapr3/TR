#!/usr/bin/env python3
"""Records mouse/keyboard events with screenshots using native macOS APIs."""

import json
import time
import base64
from datetime import datetime
from pathlib import Path
from PIL import ImageGrab
import anthropic
import sys
import os
import threading
from Quartz import (
    CGEventMaskBit, kCGEventLeftMouseDown, kCGEventRightMouseDown,
    kCGEventKeyDown, kCGEventScrollWheel, kCGEventFlagsChanged,
    CGEventTapCreate, kCGSessionEventTap, kCGHeadInsertEventTap,
    CFRunLoopGetCurrent, CFRunLoopAddSource, kCFRunLoopCommonModes,
    CFRunLoopRun, CFRunLoopStop, CFMachPortCreateRunLoopSource,
    CGEventGetIntegerValueField, kCGKeyboardEventKeycode,
    CGEventGetLocation, kCGScrollWheelEventDeltaAxis1, kCGScrollWheelEventDeltaAxis2,
    CGEventGetFlags, kCGEventFlagMaskCommand
)


class VisionRecorder:
    def __init__(self, api_key=None):
        self.actions = []
        self.screenshots_dir = None
        self.start_time = None
        self.recording = False
        self.api_key = api_key
        self.stop_recording = False
        self.pressed_keys = set()
        self.run_loop = None
        
    def start(self):
        """Start recording with screenshots."""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        self.screenshots_dir = Path(f"recording_{timestamp}")
        self.screenshots_dir.mkdir(exist_ok=True)
        
        self.actions = []
        self.start_time = time.time()
        self.recording = True
        self.stop_recording = False
        
        print(f"\n✓ Recording started. Saving to {self.screenshots_dir}/")
        print("\n" + "="*60)
        print("  Recording mouse clicks, scrolls, and key presses")
        print("  Press Ctrl+C in this terminal to STOP recording")
        print("="*60 + "\n")
        
        # Capture initial state
        self._capture_screenshot("initial")
        
        # Start event tap in separate thread
        tap_thread = threading.Thread(target=self._start_event_tap, daemon=True)
        tap_thread.start()
        
        # Wait for stop signal
        try:
            while not self.stop_recording:
                time.sleep(0.1)
        except KeyboardInterrupt:
            print("\n\nStopping recording...")
            self.stop_recording = True
        
        # Stop the run loop
        if self.run_loop:
            CFRunLoopStop(self.run_loop)
        
        time.sleep(0.3)
    
    def _start_event_tap(self):
        """Start the event tap to monitor events."""
        mask = (
            CGEventMaskBit(kCGEventLeftMouseDown) |
            CGEventMaskBit(kCGEventRightMouseDown) |
            CGEventMaskBit(kCGEventKeyDown) |
            CGEventMaskBit(kCGEventScrollWheel) |
            CGEventMaskBit(kCGEventFlagsChanged)
        )
        
        tap = CGEventTapCreate(
            kCGSessionEventTap,
            kCGHeadInsertEventTap,
            0,  # passive listener
            mask,
            self._event_callback,
            None
        )
        
        if not tap:
            print("✗ Failed to create event tap. Check accessibility permissions.")
            return
        
        print("✓ Event tap created successfully")
        
        run_loop_source = CFMachPortCreateRunLoopSource(None, tap, 0)
        self.run_loop = CFRunLoopGetCurrent()
        CFRunLoopAddSource(self.run_loop, run_loop_source, kCFRunLoopCommonModes)
        
        CFRunLoopRun()
    
    def _event_callback(self, proxy, event_type, event, refcon):
        """Handle events from the event tap."""
        try:
            if not self.recording:
                return event
            
            if event_type == kCGEventLeftMouseDown or event_type == kCGEventRightMouseDown:
                location = CGEventGetLocation(event)
                self._record_click(int(location.x), int(location.y), 
                                 'right' if event_type == kCGEventRightMouseDown else 'left')
            
            elif event_type == kCGEventKeyDown:
                keycode = CGEventGetIntegerValueField(event, kCGKeyboardEventKeycode)
                flags = CGEventGetFlags(event)
                self._record_key(keycode, flags)
            
            elif event_type == kCGEventScrollWheel:
                location = CGEventGetLocation(event)
                delta_y = CGEventGetIntegerValueField(event, kCGScrollWheelEventDeltaAxis1)
                delta_x = CGEventGetIntegerValueField(event, kCGScrollWheelEventDeltaAxis2)
                self._record_scroll(int(location.x), int(location.y), delta_x, delta_y)
        
        except Exception as e:
            print(f"✗ Error in event callback: {e}")
        
        return event
    
    def _record_click(self, x, y, button):
        """Record a mouse click."""
        try:
            action_id = f"action_{len(self.actions):03d}"
            screenshot = self._capture_screenshot(action_id)
            
            self.actions.append({
                'id': action_id,
                'type': 'click',
                'time': time.time() - self.start_time,
                'x': x,
                'y': y,
                'button': button,
                'screenshot': screenshot
            })
            print(f"✓ Recorded click #{len(self.actions)} at ({x}, {y})")
        except Exception as e:
            print(f"✗ Error recording click: {e}")
    
    def _record_key(self, keycode, flags):
        """Record a key press."""
        try:
            # Map common keycodes
            key_map = {
                48: 'tab', 36: 'enter', 49: 'space', 51: 'delete',
                53: 'escape', 123: 'left', 124: 'right', 125: 'down', 126: 'up'
            }
            
            key_name = key_map.get(keycode, f'key_{keycode}')
            is_cmd = bool(flags & kCGEventFlagMaskCommand)
            
            # Only record significant keys
            if keycode in key_map or is_cmd:
                action_id = f"action_{len(self.actions):03d}"
                
                # Wait for UI update on Cmd+Tab
                if is_cmd and keycode == 48:  # Cmd+Tab
                    time.sleep(0.3)
                
                screenshot = self._capture_screenshot(action_id)
                
                self.actions.append({
                    'id': action_id,
                    'type': 'key_press',
                    'time': time.time() - self.start_time,
                    'key': key_name,
                    'keycode': keycode,
                    'cmd_pressed': is_cmd,
                    'screenshot': screenshot
                })
                print(f"✓ Recorded key #{len(self.actions)}: {key_name}" + 
                      (" (Cmd)" if is_cmd else ""))
        except Exception as e:
            print(f"✗ Error recording key: {e}")
    
    def _record_scroll(self, x, y, dx, dy):
        """Record a scroll event."""
        try:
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
            print(f"✓ Recorded scroll #{len(self.actions)} at ({x}, {y})")
        except Exception as e:
            print(f"✗ Error recording scroll: {e}")
    
    def _capture_screenshot(self, action_id):
        """Capture and save screenshot."""
        try:
            screenshot = ImageGrab.grab()
            filename = f"{action_id}.png"
            filepath = self.screenshots_dir / filename
            screenshot.save(filepath)
            return filename
        except Exception as e:
            print(f"✗ Error capturing screenshot: {e}")
            return None
    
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
        
        for i, action in enumerate(self.actions[:10]):  # Limit to first 10 for token limits
            screenshot_path = self.screenshots_dir / action['screenshot']
            if not screenshot_path.exists():
                continue
                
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
        
        try:
            response = client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=2000,
                messages=[{"role": "user", "content": messages_content}]
            )
            
            analysis = response.content[0].text
            print(f"\nLLM Analysis:\n{analysis}\n")
            return analysis
        except Exception as e:
            print(f"✗ Error in LLM analysis: {e}")
            return None
    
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
