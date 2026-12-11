import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import AppendEnvironmentVariable, DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command, LaunchConfiguration, PythonExpression
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.actions import Node

def generate_launch_description():
    pkg_limo_ppe = get_package_share_directory('limo_ppe')
    pkg_ros_gz_sim = get_package_share_directory('ros_gz_sim')

    urdf_path = os.path.join(pkg_limo_ppe, 'urdf', 'limo.urdf.xacro')
    world_path = os.path.join(pkg_limo_ppe, 'worlds', 'limo_world.sdf')

    # ---------- Launch Arguments ----------
    x_arg = DeclareLaunchArgument(
        'x',
        default_value='0.0',
        description='Initial X position of the robot in meters'
    )
    y_arg = DeclareLaunchArgument(
        'y',
        default_value='0.0',
        description='Initial Y position of the robot in meters'
    )
    z_arg = DeclareLaunchArgument(
        'z',
        default_value='0.0',
        description='Initial Z position of the robot in meters'
    )
    headless_arg = DeclareLaunchArgument(
        'headless',
        default_value='false',
        description='Run Gazebo headless without GUI'
    )
    gz_args_arg = DeclareLaunchArgument(
        'gz_args',
        default_value=PythonExpression([
            f"'-s -r {world_path}' if '",
            LaunchConfiguration('headless'),
            f"'.lower() in ['true', '1'] else '-r {world_path}'"
        ]),
        description='Gazebo arguments'
    )

    # Gazebo resource paths for meshes and package resolution
    gz_resource_path = AppendEnvironmentVariable(
        name='GZ_SIM_RESOURCE_PATH',
        value=':' + os.path.dirname(pkg_limo_ppe) + ':' + os.path.join(pkg_limo_ppe, 'meshes')
    )

    # ---------- Gazebo Sim ----------
    # Launch gz-sim with the empty world.
    # on_exit_shutdown ensures closing the Gazebo window kills this launch too.
    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py')
        ),
        launch_arguments={
            'gz_args': LaunchConfiguration('gz_args'),
            'on_exit_shutdown': 'True'
        }.items(),
    )

    # ---------- Robot State Publisher ----------
    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': ParameterValue(Command(['xacro ', urdf_path]), value_type=str),
            'use_sim_time': True
        }]
    )

    # ---------- Spawn Robot ----------
    spawn_entity = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=[
            '-topic', 'robot_description',
            '-name', 'limo',
            '-x', LaunchConfiguration('x'),
            '-y', LaunchConfiguration('y'),
            '-z', LaunchConfiguration('z'),
        ],
        output='screen'
    )

    # ROS <-> Gazebo Bridge
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            # Simulation clock
            '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
            # LIMO base control & odometry
            '/model/limo/cmd_vel@geometry_msgs/msg/Twist@gz.msgs.Twist',
            '/model/limo/odometry@nav_msgs/msg/Odometry[gz.msgs.Odometry',
            '/model/limo/tf@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V',
            '/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
            # Joint states (wheels + myCobot arm + gripper)
            '/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model',
            # myCobot 280 M5 Arm Joint Position Commands (ROS 2 -> Gazebo)
            '/arm/joint1/cmd_pos@std_msgs/msg/Float64]gz.msgs.Double',
            '/arm/joint2/cmd_pos@std_msgs/msg/Float64]gz.msgs.Double',
            '/arm/joint3/cmd_pos@std_msgs/msg/Float64]gz.msgs.Double',
            '/arm/joint4/cmd_pos@std_msgs/msg/Float64]gz.msgs.Double',
            '/arm/joint5/cmd_pos@std_msgs/msg/Float64]gz.msgs.Double',
            '/arm/joint6/cmd_pos@std_msgs/msg/Float64]gz.msgs.Double',
            # Adaptive Gripper Position Command (ROS 2 -> Gazebo)
            '/arm/gripper/cmd_pos@std_msgs/msg/Float64]gz.msgs.Double',
        ],
        remappings=[
            ('/model/limo/cmd_vel', '/cmd_vel'),
            ('/model/limo/odometry', '/odom'),
            ('/model/limo/tf', '/tf'),
        ],
        parameters=[{'use_sim_time': True}],
        output='screen'
    )
    # Autonomous circular motion is handled inside Gazebo by the
    # TriggeredPublisher system declared in urdf/limo.urdf.xacro.

    return LaunchDescription([
        gz_resource_path,
        x_arg,
        y_arg,
        z_arg,
        headless_arg,
        gz_args_arg,
        gz_sim,
        robot_state_publisher,
        spawn_entity,
        bridge,
    ])
