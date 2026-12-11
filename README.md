# limo_ppe

Simulation package for an **AgileX LIMO** mobile base equipped with a **myCobot 280 M5** 6-DOF robotic arm and adaptive gripper, built for **ROS 2 Jazzy** and **Gazebo Harmonic**.

## Package Structure

```text
limo_ppe/
├── CMakeLists.txt              # Installs launch, urdf, meshes, and worlds
├── package.xml                 # ROS 2 Jazzy & ros_gz dependencies
├── launch/
│   └── sim.launch.py           # Starts Gazebo, robot_state_publisher, spawner, and bridge
├── urdf/
│   ├── limo.urdf.xacro         # LIMO base, wheels, LiDAR, DiffDrive & JointStatePublisher plugins
│   └── mycobot_arm.urdf.xacro  # myCobot 280 M5 arm, gripper, and JointPositionController plugins
├── worlds/
│   └── limo_world.sdf          # Gazebo Harmonic world (physics, sensors, sun, ground plane)
├── meshes/                     # Visual meshes (.dae / .stl) for LIMO and myCobot
└── teleop_wasd.py              # Keyboard teleoperation node publishing to /cmd_vel
```

---

## How Gazebo Harmonic and ROS 2 Jazzy Work Together

The simulation separates **physics/rendering** (handled natively by Gazebo Harmonic) from **control/perception/state** (handled in ROS 2 Jazzy), connecting the two through `ros_gz_sim` and `ros_gz_bridge`.

```text
urdf/limo.urdf.xacro (+ mycobot_arm.urdf.xacro)
        │
        ├──▶ robot_state_publisher ──▶ /robot_description & TF tree (use_sim_time:=true)
        │
        └──▶ ros_gz_sim (create) ────▶ Spawns "limo" entity in Gazebo Harmonic
                                              │
                                              ▼
                                    Gazebo Harmonic (limo_world.sdf)
                                    • Bullet Featherstone physics (1 ms step)
                                    • DiffDrive (front & rear wheels)
                                    • gpu_lidar (ogre2)
                                    • JointStatePublisher
                                    • JointPositionController (arm + gripper)
                                              │
                                              ▼
                                   ros_gz_bridge (parameter_bridge)
                                   Translates gz.msgs <-> ROS 2 msgs
```

### 1. Robot Description & Spawning (`launch/sim.launch.py`)
- **`robot_state_publisher`** processes `urdf/limo.urdf.xacro` (which includes `urdf/mycobot_arm.urdf.xacro`) with `xacro` and publishes the `/robot_description` topic using simulation time (`use_sim_time: True`).
- **`ros_gz_sim` (`create`)** reads `/robot_description` and spawns the model named `limo` at `(x, y, z)` inside the running Gazebo world.
- **`GZ_SIM_RESOURCE_PATH`** is appended with the package share parent directory and `meshes/` so Gazebo resolves `file://$(find limo_ppe)/meshes/...` URIs.

### 2. Gazebo World & Physics (`worlds/limo_world.sdf`)
The `limo_world` SDF configures:
- **Physics**: `max_step_size` of `0.001` s (`1ms`), `real_time_factor` of `1.0`, using the `gz-physics-bullet-featherstone-plugin` engine.
- **World Systems**:
  - `gz::sim::systems::Physics`
  - `gz::sim::systems::UserCommands`
  - `gz::sim::systems::SceneBroadcaster`
  - `gz::sim::systems::Sensors` (with `ogre2` render engine for the GPU LiDAR)
  - `gz::sim::systems::Contact`
- **Environment**: A directional `sun` light and a static `ground_plane`.

### 3. Gazebo Plugins in the URDF
Instead of using `ros2_control`, actuators and sensors are driven directly by Gazebo Harmonic system plugins declared inside the `.urdf.xacro` files:

- **Differential Drive (`gz-sim-diff-drive-system`)** in `urdf/limo.urdf.xacro`:
  - Two `DiffDrive` plugins drive the four continuous wheel joints (`front_left_wheel` / `front_right_wheel` and `rear_left_wheel` / `rear_right_wheel`).
  - The front pair publishes odometry at `50` Hz (`odom` -> `base_footprint`); the rear pair has `odom_publish_frequency` set to `0` to avoid duplicate odometry.
- **2D GPU LiDAR (`gpu_lidar`)** in `urdf/limo.urdf.xacro`:
  - Attached to `laser_link`, scanning 360° (`-3.14159` to `3.14159` rad) with `120` samples at `10` Hz (`0.3` m to `15.0` m range) on Gazebo topic `scan`.
- **Joint State Publisher (`gz-sim-joint-state-publisher-system`)** in `urdf/limo.urdf.xacro`:
  - Publishes joint positions/velocities for all 4 wheels, the 6 arm joints, and the gripper joints to Gazebo topic `joint_states`.
- **Arm & Gripper Position Controllers (`gz-sim-joint-position-controller-system`)** in `urdf/mycobot_arm.urdf.xacro`:
  - Seven independent position controllers (`p_gain: 5.0`, `use_velocity_commands: true`, `cmd_min: -2.0`, `cmd_max: 2.0`) control `joint2_to_joint1` through `joint6output_to_joint6` and `gripper_controller`.

### 4. ROS 2 ↔ Gazebo Bridge (`ros_gz_bridge`)
`launch/sim.launch.py` launches `ros_gz_bridge/parameter_bridge` (`use_sim_time: True`) to translate messages between Gazebo Transport (`gz.msgs`) and ROS 2 topics:

| ROS 2 Topic | Direction | Gazebo Topic | Message Type (ROS 2 ↔ Gazebo) |
| :--- | :---: | :--- | :--- |
| `/clock` | GZ → ROS 2 | `/clock` | `rosgraph_msgs/msg/Clock` ← `gz.msgs.Clock` |
| `/cmd_vel` *(remapped)* | ROS 2 ↔ GZ | `/model/limo/cmd_vel` | `geometry_msgs/msg/Twist` ↔ `gz.msgs.Twist` |
| `/odom` *(remapped)* | GZ → ROS 2 | `/model/limo/odometry` | `nav_msgs/msg/Odometry` ← `gz.msgs.Odometry` |
| `/tf` *(remapped)* | GZ → ROS 2 | `/model/limo/tf` | `tf2_msgs/msg/TFMessage` ← `gz.msgs.Pose_V` |
| `/scan` | GZ → ROS 2 | `/scan` | `sensor_msgs/msg/LaserScan` ← `gz.msgs.LaserScan` |
| `/joint_states` | GZ → ROS 2 | `/joint_states` | `sensor_msgs/msg/JointState` ← `gz.msgs.Model` |
| `/arm/joint1..6/cmd_pos` | ROS 2 → GZ | `/arm/joint1..6/cmd_pos` | `std_msgs/msg/Float64` → `gz.msgs.Double` |
| `/arm/gripper/cmd_pos` | ROS 2 → GZ | `/arm/gripper/cmd_pos` | `std_msgs/msg/Float64` → `gz.msgs.Double` |

---

## Building and Running

### 1. Build the Package
From the root of your colcon workspace:

```bash
source /opt/ros/jazzy/setup.bash
colcon build --packages-select limo_ppe
source install/setup.bash
```

### 2. Launch the Simulation

**With Gazebo GUI (default):**
```bash
ros2 launch limo_ppe sim.launch.py
```

**Headless mode (no GUI, server only):**
```bash
ros2 launch limo_ppe sim.launch.py headless:=true
```

**With a custom initial spawn pose:**
```bash
ros2 launch limo_ppe sim.launch.py x:=1.0 y:=2.0 z:=0.1
```

---

## Controlling the Robot

### Mobile Base Teleoperation
In a new terminal (with ROS 2 Jazzy sourced), run the included keyboard teleop script:

```bash
source /opt/ros/jazzy/setup.bash
python3 teleop_wasd.py
```

- `W` / `S`: Move forward / backward (`0.5` m/s)
- `A` / `D`: Rotate left / right (`1.0` rad/s)
- `X` or `Space`: Stop
- `Ctrl-C`: Quit

`teleop_wasd.py` publishes `geometry_msgs/msg/Twist` messages to `/cmd_vel` at `10` Hz.

### Arm & Gripper Control
Send target joint angles (in radians) directly to the bridged topics:

```bash
# Move arm joint 1 to 0.5 rad
ros2 topic pub --once /arm/joint1/cmd_pos std_msgs/msg/Float64 "{data: 0.5}"

# Move arm joint 2 to -0.4 rad
ros2 topic pub --once /arm/joint2/cmd_pos std_msgs/msg/Float64 "{data: -0.4}"

# Actuate the adaptive gripper
ros2 topic pub --once /arm/gripper/cmd_pos std_msgs/msg/Float64 "{data: 0.3}"
```
