#!/usr/bin/env python3
"""Replays recorded mouse and keyboard events with user-in-the-loop support."""

import json
import time
from pynput import mouse, keyboard


class EventPlayer:
    def __init__(self, filename):
        with open(filename, 'r') as f:
            data = json.load(f)
        
        self.events = data['events']
        self.mouse_controller = mouse.Controller()
        self.keyboard_controller = keyboard.Controller()
        self.paused = False
        self.user_in_loop = False
        
    def play(self, user_in_loop=False, speed=1.0):
        """Replay events. If user_in_loop=True, pause before each click."""
        self.user_in_loop = user_in_loop
        print(f"Playing {len(self.events)} events...")
        
        if user_in_loop:
            print("User-in-the-loop mode: Press SPACE to continue, ESC to stop")
        
        last_time = 0
        
        for event in self.events:
            # Wait for timing
            delay = (event['time'] - last_time) / speed
            time.sleep(max(0, delay))
            last_time = event['time']
            
            # Pause before clicks if user-in-loop
            if user_in_loop and event['type'] == 'click' and event['pressed']:
                print(f"Next: Click at ({event['x']}, {event['y']}) - Press SPACE to continue")
                self._wait_for_user()
            
            self._execute_event(event)
    
    def _wait_for_user(self):
        """Wait for user to press SPACE to continue."""
        self.paused = True
        
        def on_press(key):
            if key == keyboard.Key.space:
                self.paused = False
                return False
            elif key == keyboard.Key.esc:
                self.paused = False
                raise KeyboardInterrupt("User stopped playback")
        
        with keyboard.Listener(on_press=on_press) as listener:
            listener.join()
    
    def _execute_event(self, event):
        """Execute a single event."""
        try:
            if event['type'] == 'move':
                self.mouse_controller.position = (event['x'], event['y'])
            
            elif event['type'] == 'click':
                self.mouse_controller.position = (event['x'], event['y'])
                button = mouse.Button.left if 'left' in event['button'] else mouse.Button.right
                
                if event['pressed']:
                    self.mouse_controller.press(button)
                else:
                    self.mouse_controller.release(button)
            
            elif event['type'] == 'scroll':
                self.mouse_controller.position = (event['x'], event['y'])
                self.mouse_controller.scroll(event['dx'], event['dy'])
            
            elif event['type'] == 'key_press':
                key = self._parse_key(event['key'])
                self.keyboard_controller.press(key)
            
            elif event['type'] == 'key_release':
                key = self._parse_key(event['key'])
                self.keyboard_controller.release(key)
        
        except Exception as e:
            print(f"Error executing event: {e}")
    
    def _parse_key(self, key_str):
        """Parse key string back to key object."""
        if key_str.startswith("'") and key_str.endswith("'"):
            return key_str[1:-1]
        
        # Handle special keys
        key_map = {
            'Key.space': keyboard.Key.space,
            'Key.enter': keyboard.Key.enter,
            'Key.tab': keyboard.Key.tab,
            'Key.backspace': keyboard.Key.backspace,
            'Key.shift': keyboard.Key.shift,
            'Key.ctrl': keyboard.Key.ctrl,
            'Key.alt': keyboard.Key.alt,
        }
        
        return key_map.get(key_str, key_str)


if __name__ == '__main__':
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python player.py <recording_file> [--user-in-loop] [--speed 1.0]")
        sys.exit(1)
    
    filename = sys.argv[1]
    user_in_loop = '--user-in-loop' in sys.argv
    
    speed = 1.0
    if '--speed' in sys.argv:
        idx = sys.argv.index('--speed')
        speed = float(sys.argv[idx + 1])
    
    player = EventPlayer(filename)
    player.play(user_in_loop=user_in_loop, speed=speed)
    print("Playback complete!")
