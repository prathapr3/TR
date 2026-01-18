#!/usr/bin/env python3
"""Records mouse and keyboard events for later replay."""

import json
import time
from datetime import datetime
from pynput import mouse, keyboard


class EventRecorder:
    def __init__(self):
        self.events = []
        self.start_time = None
        self.recording = False
        
    def start(self):
        """Start recording events."""
        self.events = []
        self.start_time = time.time()
        self.recording = True
        print("Recording started. Press ESC to stop.")
        
        mouse_listener = mouse.Listener(
            on_move=self._on_move,
            on_click=self._on_click,
            on_scroll=self._on_scroll
        )
        
        keyboard_listener = keyboard.Listener(
            on_press=self._on_key_press,
            on_release=self._on_key_release
        )
        
        mouse_listener.start()
        keyboard_listener.start()
        
        # Wait for ESC key
        keyboard_listener.join()
        mouse_listener.stop()
        
    def _get_timestamp(self):
        return time.time() - self.start_time
    
    def _on_move(self, x, y):
        if self.recording:
            self.events.append({
                'type': 'move',
                'time': self._get_timestamp(),
                'x': x,
                'y': y
            })
    
    def _on_click(self, x, y, button, pressed):
        if self.recording:
            self.events.append({
                'type': 'click',
                'time': self._get_timestamp(),
                'x': x,
                'y': y,
                'button': str(button),
                'pressed': pressed
            })
    
    def _on_scroll(self, x, y, dx, dy):
        if self.recording:
            self.events.append({
                'type': 'scroll',
                'time': self._get_timestamp(),
                'x': x,
                'y': y,
                'dx': dx,
                'dy': dy
            })
    
    def _on_key_press(self, key):
        if key == keyboard.Key.esc:
            self.recording = False
            return False
        
        if self.recording:
            self.events.append({
                'type': 'key_press',
                'time': self._get_timestamp(),
                'key': str(key)
            })
    
    def _on_key_release(self, key):
        if self.recording:
            self.events.append({
                'type': 'key_release',
                'time': self._get_timestamp(),
                'key': str(key)
            })
    
    def save(self, filename):
        """Save recorded events to file."""
        data = {
            'recorded_at': datetime.now().isoformat(),
            'duration': self.events[-1]['time'] if self.events else 0,
            'events': self.events
        }
        
        with open(filename, 'w') as f:
            json.dump(data, f, indent=2)
        
        print(f"Saved {len(self.events)} events to {filename}")


if __name__ == '__main__':
    recorder = EventRecorder()
    recorder.start()
    
    filename = f"recording_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    recorder.save(filename)
