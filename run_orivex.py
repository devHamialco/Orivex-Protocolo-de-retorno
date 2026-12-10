import sys
import os

# Asegurar path para imports
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def main():
    import pygame
    from orivex.app import GameApp
    
    pygame.init()
    app = GameApp()
    app.run()
    pygame.quit()
    sys.exit(0)

if __name__ == "__main__":
    main()