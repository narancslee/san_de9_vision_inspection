"""Installed ROS processes: real image chains and controlled decision delivery."""
import os
from pathlib import Path
import signal
import subprocess
import time

import pytest
import rclpy
from ament_index_python.packages import get_package_prefix
from rclpy.context import Context
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy
from rclpy.signals import SignalHandlerOptions
from sensor_msgs.msg import Image

from inspection_interfaces.msg import CycleState, InspectionDecision, RectangleMeasurement
from inspection_ros.synthetic_camera import fixture_image


@pytest.mark.parametrize("faults", [False, True], ids=["direct", "fault_injection"])
def test_part_run(faults):
    ctx = Context()
    rclpy.init(context=ctx, signal_handler_options=SignalHandlerOptions.NO)
    node = Node("cycle_observer", context=ctx)
    executor = SingleThreadedExecutor(context=ctx)
    executor.add_node(node)
    qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE,
                     durability=DurabilityPolicy.VOLATILE)
    images, measures, decisions, states = [], [], [], []
    publisher = (node.create_publisher(InspectionDecision, "/inspection/decision", qos)
                 if faults else None)
    decision_topic = "/inspection/test_decision" if faults else "/inspection/decision"
    node.create_subscription(Image, "/inspection/image_raw", images.append, qos)
    node.create_subscription(RectangleMeasurement, "/inspection/rectangle_measurement",
                             measures.append, qos)
    node.create_subscription(InspectionDecision, decision_topic, decisions.append, qos)
    node.create_subscription(CycleState, "/inspection/cycle_state", states.append, qos)
    processes = []

    def until(predicate, seconds=15, *, phase):
        def check_processes():
            for name, proc in processes:
                if proc.poll() is not None:
                    output, _ = proc.communicate(timeout=5)
                    pytest.fail(f"{phase}: {name} exited {proc.returncode}\n{output}")

        end = time.monotonic() + seconds
        while not predicate() and time.monotonic() < end:
            check_processes()
            executor.spin_once(timeout_sec=0.05)
        check_processes()
        assert predicate(), (f"DDS observation timeout: {phase}; "
                             f"images={len(images)}, measures={len(measures)}, "
                             f"decisions={len(decisions)}, "
                             f"states={[(s.cycle_id, s.state, s.reason) for s in states]}")

    def start(name, *args):
        exe = Path(get_package_prefix("inspection_ros")) / "lib/inspection_ros" / name
        proc = subprocess.Popen([str(exe), *args], cwd="/tmp", stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, start_new_session=True)
        processes.append((name, proc))
        return proc

    def waits():
        return [s for s in states if s.state == CycleState.WAITING]

    def terminal(part):
        return [s for s in states if s.cycle_id == part.cycle_id and s.state != CycleState.WAITING]

    def chain(part):
        return [(i, m, d) for i in images for m in measures for d in decisions
                if i.header == m.header == d.header == part.source_header]

    try:
        start("measurement_node")
        start("decision_node", *(["--ros-args", "-r",
              "/inspection/decision:=/inspection/test_decision"] if faults else []))
        until(lambda: node.count_subscribers("/inspection/image_raw") >= 2
              and node.count_subscribers("/inspection/rectangle_measurement") >= 2
              and node.count_publishers(decision_topic) >= 1, phase="upstream discovery")
        cases = ["accept", "review", "reject"] + (["accept", "accept"] if faults else [])
        start("cycle_node", "--ros-args", "-p", "timeout_seconds:=5.0",
              "-p", "fixture_sequence:=[" + ",".join(cases) + "]")
        if faults:
            until(lambda: publisher.get_subscription_count() == 1, phase="proxy discovery")
        old = None
        expected = [CycleState.RELEASED, CycleState.REVIEW_BUFFER, CycleState.REJECT_BUFFER,
                    CycleState.SAFETY_HOLD, CycleState.SAFETY_HOLD]
        for idx, (case, outcome) in enumerate(zip(cases, expected)):
            until(lambda: len(waits()) > idx, phase=f"part {idx + 1} WAITING")
            part = waits()[idx]
            until(lambda: bool(chain(part)), phase=f"part {idx + 1} image/measurement/decision")
            image, measured, decided = chain(part)[0]
            assert bytes(image.data) == fixture_image(case).tobytes()
            assert measured.length_mm == decided.length_mm
            assert measured.width_mm == decided.width_mm
            if idx < 3:
                assert decided.decision == outcome
                if faults:
                    publisher.publish(decided)
                if idx == 0:
                    old = decided
            elif idx == 3:
                # Replay an earlier ACCEPT during a different active part.
                age = node.get_clock().now().nanoseconds - (
                    old.header.stamp.sec * 1_000_000_000 + old.header.stamp.nanosec)
                assert 0 <= age < 5_000_000_000, "replay must still be fresh"
                publisher.publish(old)
                # Drop this part's own result entirely.
            # Fifth result also withheld until its own timeout.
            until(lambda: bool(terminal(part)), seconds=6, phase=f"part {idx + 1} terminal")
            final = terminal(part)[0]
            assert final.state == outcome
            assert final.source_header == part.source_header
            assert final.released_count == 1
            if idx >= 3:
                assert final.reason == "timeout_or_clock"
            print(f"{part.cycle_id}: {case} {measured.length_mm:.6f} x "
                  f"{measured.width_mm:.6f} mm -> {final.state}; "
                  f"counts={final.released_count},{final.review_count},"
                  f"{final.rejected_count},{final.safety_hold_count}")
        if faults:
            publisher.publish(decided)  # expired matching ACCEPT after final timeout
        end = time.monotonic() + 0.8
        while time.monotonic() < end:
            executor.spin_once(timeout_sec=0.05)
        assert len(waits()) == len(cases)
        assert len({s.cycle_id for s in waits()}) == len(cases)
        assert len({(s.source_header.stamp.sec, s.source_header.stamp.nanosec)
                    for s in waits()}) == len(cases)
        assert all(len(terminal(p)) == 1 for p in waits())
        assert (final.released_count, final.review_count, final.rejected_count,
                final.safety_hold_count) == (1, 1, 1, 2 if faults else 0)
        for _, proc in reversed(processes):
            proc.send_signal(signal.SIGINT)
            output, _ = proc.communicate(timeout=10)
            assert proc.returncode == 0, output
    finally:
        for name, proc in processes:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                output, _ = proc.communicate(timeout=5)
                print(f"{name} cleanup (exit={proc.returncode}):\n{output}")
        executor.shutdown(timeout_sec=2)
        node.destroy_node()
        ctx.try_shutdown()

def test_first_part_waits_for_measurement():
    """Image observers must not satisfy the first-part readiness gate."""
    ctx = Context()
    rclpy.init(context=ctx, signal_handler_options=SignalHandlerOptions.NO)
    node = Node("cycle_startup_observer", context=ctx)
    executor = SingleThreadedExecutor(context=ctx)
    executor.add_node(node)
    qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE,
                     durability=DurabilityPolicy.VOLATILE)
    images, other_images, measures, decisions, states = [], [], [], [], []
    for msg, topic, dest in (
        (Image, "image_raw", images), (Image, "image_raw", other_images),
        (RectangleMeasurement, "rectangle_measurement", measures),
        (InspectionDecision, "decision", decisions),
        (CycleState, "cycle_state", states),
    ):
        node.create_subscription(msg, "/inspection/" + topic, dest.append, qos)
    processes = []

    def start(name, *args):
        exe = Path(get_package_prefix("inspection_ros")) / "lib/inspection_ros" / name
        proc = subprocess.Popen([str(exe), *args], cwd="/tmp", stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, start_new_session=True)
        processes.append((name, proc))

    def spin_until(predicate, phase, seconds=15):
        deadline = time.monotonic() + seconds
        while not predicate() and time.monotonic() < deadline:
            for name, proc in processes:
                if proc.poll() is not None:
                    output, _ = proc.communicate(timeout=5)
                    pytest.fail(f"{phase}: {name} exited {proc.returncode}\n{output}")
            executor.spin_once(timeout_sec=0.05)
        assert predicate(), phase

    try:
        start("decision_node")
        spin_until(lambda: node.count_publishers("/inspection/decision") >= 1,
                   "decision discovery")
        start("cycle_node", "--ros-args", "-p", "fixture_sequence:=[accept]",
              "-p", "timeout_seconds:=5.0")
        spin_until(lambda: node.count_publishers("/inspection/image_raw") >= 1,
                   "camera discovery")
        # Give the old observer-only gate an opportunity to trigger while
        # the measurement process is provably not even running.
        end = time.monotonic() + 1.0
        while time.monotonic() < end:
            executor.spin_once(timeout_sec=0.05)
        assert not images and not other_images and not states, "premature first part"
        start("measurement_node")
        spin_until(lambda: any(s.state != CycleState.WAITING for s in states),
                   "first part terminal")
        final = next(s for s in states if s.state != CycleState.WAITING)
        assert final.state == CycleState.RELEASED
        spin_until(lambda: any(i.header == m.header == d.header == final.source_header
                               for i in images for m in measures for d in decisions),
                   "first part exact image/measurement/decision chain")
        assert final.released_count == 1
        assert len([s for s in states if s.state == CycleState.WAITING]) == 1
        print(f"first-part late measurement: {final.cycle_id} RELEASED")
        for _, proc in reversed(processes):
            proc.send_signal(signal.SIGINT)
            output, _ = proc.communicate(timeout=10)
            assert proc.returncode == 0, output
    finally:
        for name, proc in processes:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                output, _ = proc.communicate(timeout=5)
                print(f"{name} cleanup (exit={proc.returncode}):\n{output}")
        executor.shutdown(timeout_sec=2)
        node.destroy_node()
        ctx.try_shutdown()
