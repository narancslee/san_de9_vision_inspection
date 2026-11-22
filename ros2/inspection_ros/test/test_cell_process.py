"""Separate-process DDS image-to-cell cases and freshness checks."""

import hashlib
import os
from pathlib import Path
import signal
import subprocess
import time

import rclpy
from ament_index_python.packages import get_package_prefix
from rclpy.context import Context
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.signals import SignalHandlerOptions
from sensor_msgs.msg import Image

from inspection_interfaces.msg import CellState, InspectionDecision, RectangleMeasurement
from inspection_ros.synthetic_camera import fixture_image


def test_image_decision_cell_and_timeout():
    context = Context()
    rclpy.init(context=context, signal_handler_options=SignalHandlerOptions.NO)
    node = Node("cell_integration_observer", context=context)
    executor = SingleThreadedExecutor(context=context)
    executor.add_node(node)
    qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE,
                     durability=DurabilityPolicy.VOLATILE)
    images, measurements, decisions, states = [], [], [], []
    node.create_subscription(Image, "/inspection/image_raw", images.append, qos)
    node.create_subscription(RectangleMeasurement, "/inspection/rectangle_measurement",
                             measurements.append, qos)
    node.create_subscription(InspectionDecision, "/inspection/decision", decisions.append, qos)
    node.create_subscription(CellState, "/inspection/cell_state", states.append, qos)
    publisher = node.create_publisher(InspectionDecision, "/inspection/decision", qos)
    processes = []

    def until(predicate, seconds=25):
        deadline = time.monotonic() + seconds
        while not predicate() and time.monotonic() < deadline:
            executor.spin_once(timeout_sec=0.1)
        assert predicate(), "DDS observation timeout"

    def stop(process, sig):
        process.send_signal(sig)
        output, _ = process.communicate(timeout=10)
        assert process.returncode == 0, output
        assert "Traceback" not in output, output

    try:
        def start(name, *args):
            exe = str(Path(get_package_prefix("inspection_ros")) / "lib/inspection_ros" / name)
            process = subprocess.Popen([exe, *args], cwd="/tmp",
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                      text=True, start_new_session=True)
            processes.append(process)
            return process

        cell = start("cell_node")
        decision = start("decision_node")
        measurement = start("measurement_node")
        image_digests = set()
        # Each camera invocation is a separate *test scenario*, not a new
        # physical part. Within a scenario it repeats one cached image.
        for case, expected, nominal_length in (
            ("accept", CellState.ACCEPT, 40.0),
            ("review", CellState.REVIEW, 39.0),
            ("reject", CellState.REJECT, 42.0),
        ):
            first_image = len(images)
            camera = start("synthetic_camera", "--ros-args", "-p",
                           f"fixture_case:={case}")
            expected_pixels = fixture_image(case).tobytes()

            def matching_chain():
                for image in images[first_image:]:
                    if bytes(image.data) != expected_pixels:
                        continue
                    for measured in measurements:
                        if measured.header != image.header:
                            continue
                        for decided in decisions:
                            if (decided.header != measured.header
                                    or decided.length_mm != measured.length_mm
                                    or decided.width_mm != measured.width_mm):
                                continue
                            for state in states:
                                if (state.source_header == decided.header
                                        and state.reason == "fresh"
                                        and state.state in (
                                            CellState.ACCEPT, CellState.REVIEW, CellState.REJECT)):
                                    return image, measured, decided, state
                return None

            until(lambda: matching_chain() is not None)
            image, measured, decided, state = matching_chain()
            assert decided.decision == expected
            assert state.state == expected
            assert image.header.frame_id == "inspection_camera_optical_frame"
            assert abs(measured.length_mm - nominal_length) < 0.2
            assert abs(measured.width_mm - 20.0) < 0.2
            digest = hashlib.sha256(bytes(image.data)).hexdigest()
            assert digest not in image_digests
            image_digests.add(digest)
            print(f"Image-to-cell {case.upper()}: {measured.length_mm:.6f} x "
                  f"{measured.width_mm:.6f} mm, sha256={digest[:16]}, "
                  f"stamp={image.header.stamp.sec}.{image.header.stamp.nanosec:09d}")
            stop(camera, signal.SIGINT)

        assert len(image_digests) == 3
        stop(measurement, signal.SIGTERM)
        stop(decision, signal.SIGINT)
        until(lambda: states and states[-1].state == CellState.UNAVAILABLE
              and states[-1].reason == "stale", seconds=8)
        until(lambda: publisher.get_subscription_count() >= 1)
        def send(code, width=20.0):
            msg = InspectionDecision()
            msg.header.frame_id = "direct_cell_test"
            msg.header.stamp = node.get_clock().now().to_msg()
            msg.length_mm, msg.width_mm, msg.decision = 40.0, width, code
            publisher.publish(msg)
            return msg.header
        for code, state in ((InspectionDecision.REVIEW, CellState.REVIEW),
                            (InspectionDecision.REJECT, CellState.REJECT)):
            header = send(code)
            until(lambda: any(s.state == state and s.source_header == header for s in states))
        header = send(InspectionDecision.ACCEPT, float("nan"))
        until(lambda: states[-1].state == CellState.UNAVAILABLE and states[-1].reason == "invalid")
        assert not any(s.state == CellState.ACCEPT and s.source_header == header for s in states)
        header = send(InspectionDecision.ACCEPT)
        until(lambda: any(s.state == CellState.ACCEPT and s.source_header == header for s in states))
        stop(cell, signal.SIGTERM)
    finally:
        for process in processes:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.communicate(timeout=5)
        executor.shutdown(timeout_sec=2)
        node.destroy_node()
        context.try_shutdown()
