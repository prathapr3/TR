#!/usr/bin/env python3
"""Vision-based replay using LLM to identify UI elements and actions."""

import json
import time
import base64
from pathlib import Path
from pynput import mouse, keyboard
from PIL import ImageGrab
import anthropic


class VisionPlayer:
    def __init__(self, recording_dir, api_key):
        self.recording_dir = Path(recording_dir)
        self.api_key = api_key
        self.client = anthropic.Anthropic(api_key=api_key)
        
        # Load metadata
        with open(self.recording_dir / 'metadata.json', 'r') as f:
            self.metadata = json.load(f)
        
        self.actions = self.metadata['actions']
        self.mouse_controller = mouse.Controller()
        self.keyboard_controller = keyboard.Controller()
        
    def play(self, user_in_loop=False):
        """Replay using vision-based matching."""
        print(f"Playing {len(self.actions)} actions with vision-based matching...")
        print(f"Original workflow: {self.metadata.get('analysis', 'No analysis available')}\n")
        
        if user_in_loop:
            print("User-in-the-loop mode: Press SPACE to continue, ESC to stop\n")
        
        for i, action in enumerate(self.actions):
            print(f"\n--- Action {i+1}/{len(self.actions)} ({action['type']}) ---")
            
            # Get current screen state
            current_screen = ImageGrab.grab()
            
            # Ask LLM to find the target element
            target_info = self._find_target_with_llm(action, current_screen)
            
            if not target_info:
                print("⚠️  Could not identify target element")
                if user_in_loop:
                    print("Press SPACE to skip, ESC to abort")
                    self._wait_for_user()
                continue
            
            # Show what we're about to do
            print(f"Target: {target_info['description']}")
            print(f"Location: ({target_info['x']}, {target_info['y']})")
            
            if user_in_loop:
                print("Press SPACE to execute, ESC to abort")
                self._wait_for_user()
            
            # Execute the action
            self._execute_action(action, target_info)
            time.sleep(0.5)  # Brief pause between actions
        
        print("\n✓ Playback complete!")
    
    def _find_target_with_llm(self, action, current_screen):
        """Use LLM to identify where to click in the current screen."""
        # Load original screenshot
        original_path = self.recording_dir / action['screenshot']
        with open(original_path, 'rb') as f:
            original_data = base64.standard_b64encode(f.read()).decode('utf-8')
        
        # Encode current screen
        import io
        buffer = io.BytesIO()
        current_screen.save(buffer, format='PNG')
        current_data = base64.standard_b64encode(buffer.getvalue()).decode('utf-8')
        
        # Build prompt
        prompt = f"""You are analyzing a UI automation task. 

Original action: The user performed a {action['type']} at coordinates ({action.get('x', 'N/A')}, {action.get('y', 'N/A')}).

Image 1 shows the ORIGINAL screen when the action was recorded.
Image 2 shows the CURRENT screen where we need to replay the action.

Your task:
1. Identify what UI element the user interacted with in the original screen
2. Find the same or equivalent element in the current screen
3. Provide the pixel coordinates where we should perform the action

Respond in JSON format:
{{
  "description": "Brief description of the target element",
  "x": pixel_x_coordinate,
  "y": pixel_y_coordinate,
  "confidence": "high/medium/low",
  "reasoning": "Why you chose this location"
}}

If you cannot find the element, set confidence to "none" and explain why."""

        try:
            response = self.client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=1000,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": original_data}},
                        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": current_data}}
                    ]
                }]
            )
            
            # Parse response
            response_text = response.content[0].text
            print(f"LLM Response: {response_text}")
            
            # Extract JSON
            import re
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                if result.get('confidence') != 'none':
                    return result
            
        except Exception as e:
            print(f"Error in LLM analysis: {e}")
        
        return None
    
    def _execute_action(self, action, target_info):
        """Execute the action at the identified location."""
        x, y = target_info['x'], target_info['y']
        
        try:
            if action['type'] == 'click':
                self.mouse_controller.position = (x, y)
                time.sleep(0.1)
                button = mouse.Button.left if 'left' in action['button'] else mouse.Button.right
                self.mouse_controller.click(button)
                print(f"✓ Clicked at ({x}, {y})")
            
            elif action['type'] == 'scroll':
                self.mouse_controller.position = (x, y)
                time.sleep(0.1)
                self.mouse_controller.scroll(action['dx'], action['dy'])
                print(f"✓ Scrolled at ({x}, {y})")
            
            elif action['type'] == 'key_press':
                key = self._parse_key(action['key'])
                self.keyboard_controller.press(key)
                self.keyboard_controller.release(key)
                print(f"✓ Pressed key: {action['key']}")
        
        except Exception as e:
            print(f"✗ Error executing action: {e}")
    
    def _parse_key(self, key_str):
        """Parse key string to key object."""
        if key_str.startswith("'") and key_str.endswith("'"):
            return key_str[1:-1]
        
        key_map = {
            'Key.space': keyboard.Key.space,
            'Key.enter': keyboard.Key.enter,
            'Key.tab': keyboard.Key.tab,
            'Key.backspace': keyboard.Key.backspace,
        }
        return key_map.get(key_str, key_str)
    
    def _wait_for_user(self):
        """Wait for user input."""
        def on_press(key):
            if key == keyboard.Key.space:
                return False
            elif key == keyboard.Key.esc:
                raise KeyboardInterrupt("User stopped playback")
        
        with keyboard.Listener(on_press=on_press) as listener:
            listener.join()


if __name__ == '__main__':
    import sys
    import os
    
    if len(sys.argv) < 2:
        print("Usage: python player.py <recording_dir> [--user-in-loop]")
        print("Set ANTHROPIC_API_KEY environment variable")
        sys.exit(1)
    
    api_key = os.getenv('ANTHROPIC_API_KEY')
    if not api_key:
        print("Error: ANTHROPIC_API_KEY environment variable not set")
        sys.exit(1)
    
    recording_dir = sys.argv[1]
    user_in_loop = '--user-in-loop' in sys.argv
    
    player = VisionPlayer(recording_dir, api_key)
    player.play(user_in_loop=user_in_loop)
