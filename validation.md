# Candidate validation

## Scope and historical evidence

Date: 2026-10-20. This is an independently implemented offline foundation.
The requested prototype archive was not located in the readable portion of
Downloads. One unrelated `scripts/__pycache__` directory could not be searched.
There was therefore no archive to extract or inspect in an isolated directory.

The task supplied the historical 99-image width bias **+0.848288 mm** and
RMSE **0.856206 mm**. Those values are unverified historical context, not results
of this candidate. Neither the old image set nor its generator, calibration,
measurement code or detailed results was available. No improvement over that
historical baseline is claimed, and no constant was fitted to those values.

## Reproduction

Run the install, example and tests from README.md. The sweep is deterministic and
prints aggregate errors with `python -m pytest -q -s`. It covers 120 images:
3 nominal pixel scales (3, 4, 5 px/mm), 2 projective settings, 4 angles
(0, 17, 43, 78 degrees), and 5 subpixel translations. Rectangles are 32 x 16 mm,
images 240 x 320 pixels, with 4 x 4 coverage samples per pixel. These are designed
controls, not the old 99-image campaign and not a statistically representative
validation set. Both measurement sides are sorted by size.

After the README installation, run only this sweep from the repository root:

```sh
python -m pytest -q -s tests/test_geometry.py::test_rotated_perspective_raster_sweep
```

To reproduce the recorded numerical environment, use CPython 3.14.6 on Linux
x86_64 and install the measured versions in a fresh virtual environment:

```sh
python -m pip install 'numpy==2.5.4' 'opencv-python-headless==4.14.0.94' 'pytest==9.1.1' '.[test]'
```

The runtime dependency ranges in `pyproject.toml` intentionally remain broader;
the command above records this measurement's versions rather than certifying
other combinations. Bitwise equality across platforms is not promised.

The sweep supplies the inverse of its exact synthetic projection, rather than
fitting a calibration from noisy observations. Calibration fitting is tested
separately. For nominal scale `s` and projective setting `p` the plane-to-pixel
matrix has rows `[s, 0.3, 160]`, `[0.1, s, 120]`, `[p, -p/2, 1]`. The center is
`(phase/s, -phase/s)` mm for phases 0, 0.2, 0.4, 0.6, 0.8.

The source of the reproduction is `tests/test_geometry.py` together with the
separate `synthetic.py` fixture and the installed estimator. The test computes
each signed error as measured side minus nominal side, then reports `mean(e)`,
`sqrt(mean(e**2))` and `max(abs(e))` independently for length and width. Its
assertion is a conservative maximum absolute error below 2/3 mm, not equality
with the printed table or a physical accuracy specification. No external image
set, network service, random seed or raw campaign file is required to run it.

The test layers distinguish:

| Layer | Control | What it can establish |
| --- | --- | --- |
| Calibration | Known affine/projective maps, separate check points | Numerical point-transform accuracy without rasterization |
| Boundary geometry | Exact projected vector vertices | Fit after transforming, rather than transform a pixel box |
| Contour convention | Binary blocks at 3 scales | Center span N-1 versus step-boundary span N |
| Rasterization | Independent center-sampled masks at 5 phases | Remaining sampling error bounded by 1 pixel per side in this axis-aligned control |
| Renderer | Independent exact axis-aligned mask | Fixture coordinate convention |
| Full pipeline | Rotated/projective 120-image sweep | Current synthetic residuals, including sampling and enclosing-box effects |
| Invalid inputs | Degenerate maps, horizons, images, segmentation | Explicit rejection of specified unsupported cases |

The step-boundary controls and vector-only control establish geometric
improvements relative to deliberately constructed incorrect controls. They
cannot attribute or resolve the unavailable prototype's historical bias.

## Executed results

Results are recorded here only after running the installed distribution and
executing both the README snippet and the example script.

Environment: Linux x86_64, CPython 3.14.6, NumPy 2.5.4,
opencv-python-headless 4.14.0.94 (OpenCV 4.14.0), pytest 9.1.1,
setuptools 84.2.0, build 1.6.1. All installation and test environments are in
`/tmp`, outside the candidate. Dependency lower bounds were not separately tested.

- Final test run: **60 passed**; no failures, skips or expected failures.
- README Python snippet and `examples/offline_rectangle.py`: both produced
  `Length: 40.042 mm` and `Width:  20.042 mm` for the 40 x 20 mm fixture.
- Affine held-out point maximum error: approximately 1.08e-14 mm.
  Projective held-out point maximum error: approximately 1.36e-6 mm.
  These are solver controls with exact synthetic correspondences.
- Exact vector control, transform boundary then fit: 40.000000 x 20.000000 mm.
  Deliberately wrong fit-first control: 43.570691 x 28.492299 mm.
- Binary block controls: 40 x 20 pixel footprints recovered at scales 0.1, 0.25,
  0.7 mm/px. A box around foreground pixel centers instead spans 39 x 19 pixels.

| Fresh 120-image sweep | Length error (mm) | Width error (mm) |
| --- | ---: | ---: |
| Mean signed error | +0.063926 | +0.068219 |
| RMSE | 0.066684 | 0.071456 |
| Maximum absolute error | 0.115336 | 0.119818 |

Positive residuals remain. The enclosing-box estimator and finite image sampling
do not yield an unbiased physical-edge estimator. No constant offset is applied.
Comparing these numbers directly with the historical campaign would be invalid
because the images, sampling and calibration conditions differ.

The initial run had 54 passes and one failure: the large-offset precision test
used a matrix beyond the calibration's numerical-rank guard. The final tests
separate accepted 1e6 mm coordinate offsets (dimensions remain accurate) from
the rejected extreme 1e7 mm configuration. The guard was not weakened. Additional
malformed-threshold tests were added and the installed package rerun.

Distribution validation builds an sdist and a wheel from that sdist with
`python -m build --no-isolation --outdir /tmp/vision-inspection-candidate-dist`.
The sdist includes the example, tests and both documentation files. The wheel is
installed normally (not editable), imports are checked under `site-packages`,
and tests and both examples run outside the source checkout. `pip check` finds
no broken requirements.

New candidate files are reviewed explicitly because ordinary `git diff --check`
does not examine untracked files. A no-index whitespace check against an empty
directory and an independent text scan cover every candidate file. The Git
index was absent initially and is required to remain absent; there are no
staged paths, commits or pushes in this work.

Status: a runnable, reviewable offline candidate with independent geometric
evidence. The historical bias correction remains unverified; this is not marked
as a completed correction of the unavailable prototype.

## Final review

The source and test files were compared byte-for-byte with the earlier reviewed
snapshot and built distributions before editing documentation. They were
unchanged, so the complete 60-test suite was not repeated for this review.
Documentation was expanded with the isolated sweep command, recorded-version
installation command, exact projection and metric definitions, and dependency
license inventory. The isolated sweep is checked using the updated sdist; the
previous full-suite and example results above remain the recorded evidence for
the unchanged executable code. The updated distributions are inspected for
source/document inclusion and exclusion of caches, environments and raw results.

The original project's license remains unspecified. No copied code or assets
requiring additional notices were found in the candidate. Dependency licensing
is documented without assigning project ownership. Historical-baseline recovery,
real-camera validation and a project-license choice remain open items, rather
than claims of completed measurement correction or a licensed release.

## ROS dimensional decision validation (2026-11-02)

The work started at `7b1baac829eea9fbf142b8d73be5c8d589cef0ef` with a
clean working tree. The repository Git identity was Sánta Roland
`<santaroland7@gmail.com>`. The host filesystem had 2.8 GB available at the
start. Docker's socket was inaccessible; the existing local Podman image
`localhost/inspection-ros-candidate:20261030-zdmhitgi` was used without
modifying any other project's containers. The image's installed offline Python
modules matched the checkout's `src/vision_inspection/*.py` by SHA-256.

The following commands were run from the repository root on the host. The
container mounts the checkout read-only; `--security-opt label=disable` avoids
relabeling its files. The workspace is an independent copy in the temporary
container:

```sh
podman run -d --rm --name inspection-decision-temp --security-opt label=disable -v "$PWD:/candidate:ro" localhost/inspection-ros-candidate:20261030-zdmhitgi sleep infinity
podman exec inspection-decision-temp bash -lc 'set -e; mkdir -p /tmp/decision_ws/src; cp -a /candidate/ros2/inspection_interfaces /candidate/ros2/inspection_ros /tmp/decision_ws/src/; source /opt/ros/humble/setup.bash; cd /tmp/decision_ws; python /usr/bin/colcon build --packages-up-to inspection_ros; python -m pip check'
podman exec inspection-decision-temp bash -lc 'cd /tmp; PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p no:cacheprovider /candidate/tests'
podman exec inspection-decision-temp bash -lc 'cp /candidate/ros2/inspection_ros/test/test_decision_process.py /tmp/decision_ws/src/inspection_ros/test/; source /opt/ros/humble/setup.bash; source /tmp/decision_ws/install/setup.bash; cd /tmp/decision_ws/src/inspection_ros; ROS_DOMAIN_ID=126 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -s test/test_decision_process.py'
podman exec inspection-decision-temp cp /candidate/ros2/inspection_ros/test/test_decision.py /tmp/decision_ws/src/inspection_ros/test/test_decision.py
podman exec inspection-decision-temp bash -lc 'set -e; source /opt/ros/humble/setup.bash; source /tmp/decision_ws/install/setup.bash; cd /tmp/decision_ws; ROS_DOMAIN_ID=125 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python /usr/bin/colcon test --event-handlers console_direct+; python /usr/bin/colcon test-result --verbose'
podman rm -f inspection-decision-temp
```

The two affected packages built successfully under ROS 2 Humble, and `pip check`
reported no broken requirements. The offline suite passed 297 tests. The
isolated decision process test passed 5 tests, including the installed
`ros2 run` entrypoint from `/tmp`, SIGINT and SIGTERM for the node, and a
nonzero exit with a diagnostic for an invalid startup configuration. The full
ROS regression passed 96 tests with no failures or skips. The process test used
separate installed camera, measurement and decision processes and a DDS observer. For one matched
image header it recorded **ACCEPT through the complete synthetic image chain**,
with measurement 40.041806 x 20.041624 mm. REVIEW (39.0 x 20.0 mm) and
REJECT (42.0 x 20.0 mm) were tested by **direct measurement message**, not
through the image chain. A direct NaN measurement emitted no decision, and a
subsequent 40.0 x 20.0 mm measurement produced ACCEPT. The test checked matching
headers and dimensions and the discovered decision publisher's reliable,
volatile QoS; adapter tests check both endpoints' explicit depth and policies.

The initial full ROS run had 92 passes and one failed test: its test harness sent
SIGINT only to the `ros2 run` launcher, leaving the child running until the
10-second timeout. The harness was corrected to use installed executables for
individual process signals and a separate process-group test for `ros2 run`.
The initial offline run also passed 297 tests with a harmless warning because
pytest could not create a cache on the read-only checkout; the command above
reran it without the cache plugin and without that warning.

These are synthetic functional checks, not real-camera accuracy, product
conformity, or individual-part tracking. Missing measurements, freshness, and
repeated images remain the consumer's responsibility. The defaults and guards
are example assumptions, not product tolerances or measured uncertainty.

## Simulated cell validation (2026-11-10)

The starting commit was `34032280a368842dd6e5febb4649c54f37b79c17`.
In the existing rootless Podman ROS 2 Humble image, both affected packages
built successfully. An initial ROS regression passed 113 tests; afterwards
the future-stamp rule was tightened to reject all future timestamps.
On the resulting source, the targeted cell logic and separate-process
integration tests passed 18 tests. A final fresh Humble build and the full
ROS package regression then passed 114 tests with zero failures or skips.
The unchanged offline suite was not repeated; previous offline results above
remain historical.

The separate-process test observed one correlated synthetic image →
measurement → ACCEPT decision → ACCEPT cell state using matching source
headers. After the image source and upstream nodes were stopped, the cell
became UNAVAILABLE with reason `stale`. REVIEW, REJECT, invalid dimensions
and subsequent ACCEPT recovery were exercised using directly injected ROS
decision messages, not full image chains. The test also exercised clean
SIGINT and SIGTERM stops of the separate nodes.

An initial targeted invocation failed before build because ROS Humble's
setup script referenced an unset variable under shell `nounset`; the corrected
run did not enable `nounset` while sourcing ROS. Build and targeted test
logs were recorded locally in `/tmp/inspection-cell-validation-20261110/`.
These checks demonstrate the stated synthetic configuration only.

## Three synthetic image-to-cell scenarios (2026-11-22)

Starting Git state: `main`, HEAD
`22603a42fb9bb6d5666bd54f0921fe820cbbfb5e`, clean index and working
tree. No accepted course topic specification was found in the inspected
repository or nearby SZE file-name search. This qualification covers the
existing synthetic inspection pipeline, not an independently verified course
specification.

Three named startup-only synthetic camera fixtures were added, with nominal
renderer sizes 40 x 20, 39 x 20 and 42 x 20 mm. The existing renderer, planar
calibration, measurement algorithm, decision tolerances (length 39..41 mm,
width 19..21 mm), guards (0.1 mm each), and simulated cell logic were reused
unchanged. The case label is **not** sent to the estimator, classifier or cell.

The test used a separate rootless Podman container
`san-vision-e2e-20261122`, image
`localhost/inspection-ros-candidate:20261030-zdmhitgi`, `--network none`,
read-only bind mount `/candidate:ro`, a copied workspace in
`/tmp/san_vision_ws`, and private ROS domains 173, 174 and 175. No other
project's container was stopped or modified. Both packages built in Humble;
`python -m pip check` found no broken requirements. Installed
`vision_inspection` Python files had matching SHA-256 hashes against all
five checkout sources.

The separate-process integration observer matched the exact ROS image pixels,
image header, measurement, decision and fresh cell-state source header for
each scenario. Each camera process was stopped before starting the next,
and each image had a distinct SHA-256 digest:

| Case | Input rectangle (mm) | Measured length x width (mm) | Decision / fresh cell state | Image SHA-256 prefix |
| --- | --- | --- | --- | --- |
| `accept` | 40 x 20 | 40.041806 x 20.041624 | ACCEPT / ACCEPT | `62c508537a064863` |
| `review` | 39 x 20 | 39.041507 x 20.041623 | REVIEW / REVIEW | `a8487d104eb37c80` |
| `reject` | 42 x 20 | 42.040892 x 20.041623 | REJECT / REJECT | `b08f2699b8064205` |

Executed verification:
- Targeted ROS camera and cell tests: **46 passed**, zero failures.
- Full `colcon test` on the two rebuilt ROS packages: **125 passed**,
  zero errors, failures or skips.
- Unchanged offline Python suite from the read-only checkout: **297 passed**.
- After a small test-only cleanup (stopping the cell via its named process
  reference), the updated separate-process E2E test was copied into the
  container and rerun: **1 passed**, with all three image chains re-observed.
- Source files parsed successfully; complete Git diff review and whitespace
  checks passed. The index was left empty; nothing was staged or committed.

Reproduction on a host already containing the referenced local image, from
the repository root (only the named disposable inspection container is used):

```sh
podman run -d --rm --name san-vision-e2e-20261122 --network none \
  --security-opt label=disable -v "$PWD:/candidate:ro" \
  localhost/inspection-ros-candidate:20261030-zdmhitgi sleep infinity
podman exec san-vision-e2e-20261122 bash -lc '
  mkdir -p /tmp/san_vision_ws/src
  cp -a /candidate/ros2/inspection_interfaces /candidate/ros2/inspection_ros /tmp/san_vision_ws/src/
  source /opt/ros/humble/setup.bash
  cd /tmp/san_vision_ws
  python /usr/bin/colcon build --packages-up-to inspection_ros
  source install/setup.bash
  ROS_DOMAIN_ID=174 ROS_LOCALHOST_ONLY=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
    python /usr/bin/colcon test --event-handlers console_direct+
  python /usr/bin/colcon test-result --verbose
  cd /tmp
  PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p no:cacheprovider /candidate/tests
'
podman stop san-vision-e2e-20261122
```

The source repeatedly publishes one cached image per scenario with fresh
timestamps. Frames do not identify individual physical workpieces; three
scenario runs are not a three-part production count. These tests use exact
synthetic projection, no camera optics, no traceable calibration, no physical
measurement uncertainty and no real actuator. Tolerances and guards are
illustrative configuration assumptions, not validated acceptance criteria.

## Autonomous synthetic cycle candidate (2026-11-24)

The starting local branch was main at
7ba150c432df2c5ae8603b17746e75b7afff9511. The index and working tree
were clean; git ls-remote independently confirmed the same origin/main
commit. Prior validation records were preserved. The planned workpiece
scenario was used as a design target, not a verified instructor requirement.

A new finite cycle mode reuses the unchanged renderer, measurement,
classifier and existing CellLogic decision validation. It assigns a
session-scoped synthetic part ID and correlates the decision to the exact
acquisition header. The simulated destination counters are changed once per
terminal transition, after which the next part may arrive. The legacy
repeated-frame camera and cell monitor remain unchanged.

### Observed checks

On the Fedora host, with Python 3.14 and the local source import path:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=ros2/inspection_ros python3 -m pytest -q -p no:cacheprovider ros2/inspection_ros/test/test_cycle_logic.py ros2/inspection_ros/test/test_cell_logic.py
```

Result: **30 passed** (13 new cycle tests and 17 existing cell logic tests).
The new tests exercise all three simulated destinations, exactly-once
counting, a still-fresh old ACCEPT with a different header, wrong frame,
missing results, expired matching ACCEPT before a timer callback,
clock reversal, invalid matching results, and duplicate/reused acquisitions.
All ROS adapter Python files were also parsed with ast.parse.

### Initial integration qualification pending (historical, 2026-11-24)

The installed ROS test has a direct three-part image-to-measurement-to-
decision-to-cycle run and a five-part run in which the real decision node
publishes to a test proxy. The proxy forwards the first three decisions,
replays a still-fresh previous ACCEPT during a different active cycle,
withholds the fourth result, withholds the fifth until its timeout, then
replays the expired fifth result. The assertions require five distinct IDs
and stamps, one terminal result each, and destination counts (1, 1, 1, 2).
These are **test assertions, not observed DDS outcomes**.

The host relay could not initialize rootless Podman: newuidmap failed to
write uid_map with Operation not permitted. The Podman remote socket was
also absent and the separate Desktop Commander device was offline.
Native Fedora Python did not have rclpy, NumPy or OpenCV available.
No ROS build, DDS integration or fresh full offline regression is claimed.
The earlier 125 ROS and 297 offline results remain historical. No unrelated
container, security setting or disk contents were changed.

Reproduce on the host with the previously used local Humble image, from the
repository root. The commands use a new disposable container, no network,
and a read-only checkout mount. The image must already exist; no pull is
required. Use a free ROS domain.

```sh
podman run --rm --network none --security-opt label=disable \
  -v "$PWD:/candidate:ro" -e ROS_DOMAIN_ID=176 -e ROS_LOCALHOST_ONLY=1 \
  localhost/inspection-ros-candidate:20261030-zdmhitgi bash -c '
    set -e
    source /opt/ros/humble/setup.bash
    mkdir -p /tmp/cycle_ws/src
    cp -a /candidate/ros2/inspection_interfaces /candidate/ros2/inspection_ros /tmp/cycle_ws/src/
    cd /tmp/cycle_ws
    python /usr/bin/colcon build --packages-up-to inspection_ros
    source install/setup.bash
    python -m pip check
    cd /tmp
    PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -s -p no:cacheprovider /tmp/cycle_ws/src/inspection_ros/test
    PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p no:cacheprovider /candidate/tests
  '
```

No physical routing, real-camera accuracy, independent safety watchdog,
or acceptance by the instructor has been established.

### Follow-up: Humble failure diagnosis and candidate correction (2026-12-02, before R2)

Original host qualification evidence is preserved at
`~/.local/state/san-vision-qualification/humble-yxNgdCNA/`.
The 2026-11-24 build completed both packages (10.9 s); pip check reported
no broken requirements. JUnit records 140 ROS tests (138 passed, 2 failed)
and 297 offline tests (297 passed). Both failing cycle tests stopped at
the WAITING observation assertion, with no cycle outcome printed. These
are historical results, not results for the corrected source.

The local image metadata resolves the previously used
`localhost/inspection-ros-candidate:20261030-zdmhitgi` to image ID
`b06d1d351fb306b57fb2a58b50d7e4cdfba1447199f0149753d3adedd2ff0606`.
Inspection of its effective rclpy Python files establishes that
Subscription has no get_publisher_count method. The cycle timer would
raise AttributeError when the initial image subscriber condition is true.
The existing startup expression has therefore been changed to
Node.count_publishers(self.decision.topic_name), which is present in the
image and queries the resolved topic. This is a graph count, not a
guarantee of DDS delivery. The earlier test did not retain child stdout
on failure; the exact historical exception and any additional discovery
race are not directly evidenced. The tests now surface early subprocess
exit, output, phase, observed message counts and state records, and retain
output from cleanup of still-running children. No timeout was increased
and no destination or decision logic was changed.

Fresh Fedora host check: 30 pure cycle/cell logic tests passed; the
modified Python sources parsed successfully. No corrected Humble build,
direct/fault-injection DDS result or full offline/ROS regression is
claimed. The host relay still fails Podman namespace initialization
(newuidmap: Operation not permitted, exit 125); the separate remote
desktop device is offline. No container permissions were changed.

A host-only reproduction helper is saved outside the repository at
`~/.local/state/san-vision-qualification/qualify-cycle-r2.sh`. It checks
disk/RAM, pins the existing image ID, mounts the candidate read-only,
uses an isolated disposable container and writes new logs, JUnit files
and source hashes to a unique evidence directory. It attempts targeted
cycle DDS tests before the full ROS regression and records the offline
regression separately. Its shell syntax was checked, but execution on
the corrected source is pending. The 1 GiB disk / 4 GiB available memory
preflight limits are conservative operational guardrails, not a measured
minimum. No old evidence or unrelated containers were removed.

Run from the Fedora user's own terminal:

```sh
cd ~/Documents/SZE/san_de9_vision_inspection
bash ~/.local/state/san-vision-qualification/qualify-cycle-r2.sh
```

All destinations remain simulated logical outputs, not physical actuator
control. Real-camera and hardware safety qualification remain outside
the demonstrated scope.


### R3: first-workpiece DDS startup race (2026-12-02)

R2 evidence at `~/.local/state/san-vision-qualification/humble-r2-CG5cOaDb/`
was read without modification; all nine recorded source hashes matched before
editing. Both packages built, offline 297/297 and full ROS 140/140 passed,
but targeted direct failed (targeted suite 1/2). Its first part reached
WAITING and then SAFETY_HOLD; the observer saw three images and only two
measurements and decisions. The following two parts routed correctly.
The R2 log did not record the publisher-side match identities or callbacks
for that first image, so its exact historical DDS match cannot be reconstructed.

A separate unchanged-R2 Humble build and trace are retained at
`discovery-baseline-LE1L005P/` under the same evidence root. Two normal
starts passed. In domain 183 the measurement process was deliberately
started only after the observer received the first image. The camera had
one matched reader, the observer. Header stamp 1796214744.103952509 reached
the observer but neither measurement nor decision callback; the first
part entered SAFETY_HOLD, while the next two completed correctly.
This is a controlled reproduction of the deficient startup gate, not a
claim that the R2 historical scheduling sequence is known.

The first candidate gate used named graph endpoints plus the matched-reader
count but incorrectly compared requested publisher QoS with resolved reader
QoS. In actual Humble this returned deadline/lease incompatibility for
already-matched endpoints. The failed trace and diagnostic are retained at
`discovery-fixed-oSP1AJcC/`; that candidate's remaining regressions were
aborted after the defect was established. Comparing both endpoints' resolved
graph QoS returned OK. The corrected gate uses the unique local writer's
resolved graph QoS, requires a compatible named measurement_node image reader,
and requires equality of compatible graph reader count and DDS matched
reader count before consuming the first fixture. No timeout or cycle
decision logic changed. The graph assumption is a stable isolated domain
with the documented node names; Humble does not expose per-reader matched
identities through this API, and topology changes are not atomic.

The new installed-process regression starts two image observers and the
decision/cycle nodes before the measurement process; it asserts no premature
image or cycle state, then checks the exact first-part image/measurement/
decision chain and single release. Existing direct and fault-injection tests
remain intact.

R3 evidence is retained at `discovery-r3-bIsm7aHs/` under the evidence root.
The corrected Humble build completed both packages (17.8 s), pip check
passed. Five fresh traced launches used distinct isolated ROS domains
194–198 (three normal, two delayed measurement starts). Before each first
image publication, the trace showed both named image endpoints and two
matched readers; the exact image stamp was then observed in both callbacks
and output publications. All five first parts RELEASED, with one observed
image, measurement and decision per part; all 15 parts completed the correct
routes. In delayed runs no image/state appeared before measurement startup.
Trace instrumentation wraps actual callbacks and publication and can affect
timing, so the subsequent uninstrumented installed-process suite is separate.

Uninstrumented targeted JUnit: 3/3 tests passed, 0 failures/errors/skips (30.63 s):
direct, fault_injection, first_part_waits_for_measurement. Direct terminal
counts (1,1,1,0); fault injection (1,1,1,2). The build uses the existing
local Humble image, read-only checkout, isolated network and fresh container;
no other container or host permissions were modified. The trace scripts,
raw logs, JUnit and candidate source hashes remain in the evidence directory.
The prior failed R2 run remains unchanged. Outputs are simulated destinations,
not physical actuator control.

Final R3 uninstrumented full ROS regression: **141/141 passed** (92.07 s); full offline
regression: **297/297 passed** (4.20 s). All three JUnit suites record zero
failures, errors and skips. The five trace launches, targeted suite, full ROS
and offline checks all returned zero. Code hashes were verified after execution.
