#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
import sys
import termios
import tty
import threading

class TeleopWASD(Node):
    def __init__(self):
        super().__init__('teleop_wasd')
        self.publisher_ = self.create_publisher(Twist, '/cmd_vel', 10)
        
        self.speed = 0.5
        self.turn = 1.0
        
        self.target_linear = 0.0
        self.target_angular = 0.0

        self.settings = termios.tcgetattr(sys.stdin)
        
        # Start keyboard thread
        self.running = True
        self.thread = threading.Thread(target=self.keyboard_loop)
        self.thread.daemon = True
        self.thread.start()

        # Publish at 10 Hz
        self.timer = self.create_timer(0.1, self.timer_callback)
        self.get_logger().info('WASD Teleop Started. Press W/A/S/D to move, X or Space to stop, CTRL-C to quit.')

    def keyboard_loop(self):
        tty.setraw(sys.stdin.fileno())
        try:
            while self.running:
                key = sys.stdin.read(1)
                if key == '\x03': # CTRL-C
                    self.running = False
                    break
                
                key = key.lower()
                if key == 'w':
                    self.target_linear = self.speed
                    self.target_angular = 0.0
                elif key == 's':
                    self.target_linear = -self.speed
                    self.target_angular = 0.0
                elif key == 'a':
                    self.target_linear = 0.0
                    self.target_angular = self.turn
                elif key == 'd':
                    self.target_linear = 0.0
                    self.target_angular = -self.turn
                elif key == 'x' or key == ' ':
                    self.target_linear = 0.0
                    self.target_angular = 0.0
        finally:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, self.settings)

    def timer_callback(self):
        if not self.running:
            # Send stop command before dying
            msg = Twist()
            self.publisher_.publish(msg)
            rclpy.shutdown()
            sys.exit(0)
            
        msg = Twist()
        msg.linear.x = self.target_linear
        msg.angular.z = self.target_angular
        self.publisher_.publish(msg)

def main(args=None):
    rclpy.init(args=args)
    teleop = TeleopWASD()
    try:
        rclpy.spin(teleop)
    except KeyboardInterrupt:
        pass
    finally:
        teleop.running = False
        if teleop.thread.is_alive():
            teleop.thread.join(timeout=0.1)
        teleop.destroy_node()
        # Ensure terminal is reset just in case
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, teleop.settings)

if __name__ == '__main__':
    main()
