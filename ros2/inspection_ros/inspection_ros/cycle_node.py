"""Finite autonomous synthetic inspection run; no hardware control."""

import time
from uuid import uuid4

import rclpy
from rcl_interfaces.msg import ParameterDescriptor
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from rclpy.executors import ExternalShutdownException
from rclpy.qos import (
    QoSProfile, ReliabilityPolicy, DurabilityPolicy, QoSCompatibility,
    qos_check_compatible,
)
from sensor_msgs.msg import Image

from inspection_interfaces.msg import CycleState, InspectionDecision
from inspection_ros.cycle_logic import CycleLogic
from inspection_ros.synthetic_camera import fixture_image, pack_image, validate_fixture_case


def header_key(header):
    stamp = header.stamp
    if not 0 <= stamp.nanosec < 1_000_000_000:
        return None
    return stamp.sec * 1_000_000_000 + stamp.nanosec, header.frame_id


class CycleNode(Node):
    """Replace the repeated camera and legacy state monitor for this demo."""

    def __init__(self):
        super().__init__("cycle_node")
        try:
            descriptor = ParameterDescriptor(read_only=True)
            self.logic = CycleLogic(self.declare_parameter(
                "timeout_seconds", 3.0, descriptor).value)
            cases = self.declare_parameter(
                "fixture_sequence", ["accept", "review", "reject"], descriptor).value
            if not cases:
                raise ValueError("fixture_sequence must not be empty")
            self.images = [pack_image(fixture_image(validate_fixture_case(case))) for case in cases]
            self.session = uuid4().hex
            self.index = 0
            self.header = None
            self.next_at = 0.0
            self.done_logged = False
            qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE,
                             durability=DurabilityPolicy.VOLATILE)
            self.camera = self.create_publisher(Image, "/inspection/image_raw", qos)
            self.output = self.create_publisher(CycleState, "/inspection/cycle_state", qos)
            self.decision = self.create_subscription(
                InspectionDecision, "/inspection/decision", self.on_decision, qos)
            self.steady = Clock(clock_type=ClockType.STEADY_TIME)
            self.timer = self.create_timer(0.05, self.tick, clock=self.steady)
        except Exception:
            self.destroy_node()
            raise

    def publish(self):
        result = CycleState()
        result.cycle_id = self.logic.cycle_id
        result.source_header = self.header
        result.state, result.reason = self.logic.state, self.logic.reason
        (result.released_count, result.review_count, result.rejected_count,
         result.safety_hold_count) = self.logic.counts
        self.output.publish(result)
        self.get_logger().info(
            f"{result.cycle_id} state="
            f"{('WAITING', 'RELEASED', 'REVIEW_BUFFER', 'REJECT_BUFFER', 'SAFETY_HOLD')[result.state]} "
            f"reason={result.reason} "
            f"destinations={self.logic.counts}")

    def finish(self, wall):
        self.publish()
        self.next_at = wall + 0.5

    def on_decision(self, msg):
        wall = time.monotonic()
        if self.logic.decide(header_key(msg.header), int(msg.decision),
                             msg.length_mm, msg.width_mm,
                             self.get_clock().now().nanoseconds, wall):
            self.finish(wall)

    def camera_ready(self):
        # The observer also subscribes to images, so a positive DDS match
        # count alone cannot identify the measurement consumer.
        # Compare actual graph QoS on both sides: Humble reports requested
        # default durations as zero but resolved middleware durations as infinite.
        writers = [
            endpoint for endpoint in self.get_publishers_info_by_topic(self.camera.topic_name)
            if endpoint.node_name == self.get_name()
            and endpoint.node_namespace == self.get_namespace()
            and endpoint.topic_type == "sensor_msgs/msg/Image"
        ]
        if len(writers) != 1:
            return False
        endpoints = self.get_subscriptions_info_by_topic(self.camera.topic_name)
        compatible = [
            endpoint for endpoint in endpoints
            if endpoint.topic_type == "sensor_msgs/msg/Image"
            and qos_check_compatible(writers[0].qos_profile, endpoint.qos_profile)[0]
            != QoSCompatibility.ERROR
        ]
        # In the documented isolated, stable graph, require the named
        # measurement endpoint and DDS matches for every compatible reader.
        # Humble exposes a match count, not the matched reader identities.
        return (any(endpoint.node_name == "measurement_node" for endpoint in compatible)
                and self.camera.get_subscription_count() == len(compatible))

    def tick(self):
        now, wall = self.get_clock().now(), time.monotonic()
        if self.logic.pending:
            if self.logic.expire(now.nanoseconds, wall):
                self.finish(wall)
            return
        if self.index == len(self.images):
            if not self.done_logged:
                self.get_logger().info(f"Run complete: destinations={self.logic.counts}")
                self.done_logged = True
            return
        if wall < self.next_at:
            return
        # Do not consume a fixture before upstream/downstream discovery.
        # Once a run starts, loss of a peer is handled by per-part timeout.
        # Humble Subscription lacks get_publisher_count(); use the node
        # graph query with the resolved (possibly remapped) subscription topic.
        if self.index == 0 and (not self.camera_ready()
                                or not self.count_publishers(self.decision.topic_name)):
            return
        if now.nanoseconds <= self.logic.last_stamp:
            return  # no ambiguous acquisition timestamp
        image = self.images[self.index]
        image.header.stamp = now.to_msg()
        self.header = image.header
        self.index += 1
        self.logic.begin(f"{self.session}:{self.index}", header_key(self.header), wall)
        self.publish()
        self.camera.publish(image)


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = CycleNode()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()
