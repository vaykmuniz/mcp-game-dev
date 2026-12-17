"""
Download scripts para sprites com URLs alternativas.
Fallback mechanisms quando URLs primárias falham.
"""

import urllib.request
import ssl
import json

# SSL context para aceitar certificados autografados
ctx = ssl._create_unverified_context()

def download_with_fallback(filename, primary_url, secondary_urls):
    """Tenta baixar com URLs em cascata de fallback."""
    urls_to_try = [primary_url] + secondary_urls
    
    for url in urls_to_try:
        try:
            print(f"Attempting: {url}")
            urllib.request.urlretrieve(url, filename, context=ctx)
            return True
        except Exception as e:
            print(f"Failed: {e}, trying next URL...")
            continue
    
    return False

if __name__ == "__main__":
    import os
    
    # Define sprites para download com fallback URLs
    SPRITES = [
        {
            "name": "50-monsters",
            "primary": "https://opengameart.org/data/zip/1892",
            "fallbacks": ["https://github.com/opengameart/archive/master/zip/1892.zip"]
        },
        {
            "name": "little-weirdos", 
            "primary": "https://opengameart.org/data/zip/332",
            "fallbacks": ["https://raw.githubusercontent.com/opengameart/archive/master/zip/332.zip"]
        },
        {
            "name": "assorted-creatures",
            "primary": "https://opengameart.org/data/zip/654",
            "fallbacks": ["https://raw.githubusercontent.com/opengameart/archive/master/zip/654.zip"]
        },
        {
            "name": "pixel-monsters-enemies",
            "primary": "https://elesrech.itch.io/pixel-monsters-enemies-asset-pack/download",
            "fallbacks": ["https://www.mediafire.com/file/example/download"]  # Exemplo placeholder
        }
    ]
    
    for sprite in SPRITES:
        filename = f"exemples/game-assets/raw/{sprite['name']}.zip"
        download_with_fallback(filename, sprite['primary'], sprite['fallbacks'])

