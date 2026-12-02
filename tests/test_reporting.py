import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FLAKE = ROOT / "flake.nix"
NIXOS_MODULE = ROOT / "nix" / "module.nix"
FIXTURE_RUNS = ROOT / "tests" / "fixtures" / "runs"
DASHBOARD = ROOT / "scripts" / "make-dashboard.py"
AUDIT = ROOT / "scripts" / "audit-results.py"
SCHEMA = ROOT / "scripts" / "result-schema.json"
VALIDATOR = ROOT / "scripts" / "validate-result.py"
BLOCK_QUEUE_PROVENANCE = ROOT / "scripts" / "block-queue-provenance.py"
BLOCK_IO_COUNTERS = ROOT / "scripts" / "block-io-counters.py"
TIER_PLACEMENT_VALIDATOR = ROOT / "scripts" / "verify-bcachefs-tier-placement.py"
RUN_BENCH = ROOT / "scripts" / "run-bench.sh"
SUMMARIZE = ROOT / "scripts" / "summarize.sh"
MANAGED_HARDWARE_RUNNER = ROOT / "scripts" / "managed-hardware-runner.sh"
XFS_BACKEND = ROOT / "scripts" / "fs" / "xfs.sh"
EXT4_BACKEND = ROOT / "scripts" / "fs" / "ext4.sh"
ZFS_BACKEND = ROOT / "scripts" / "fs" / "zfs.sh"
BCACHEFS_BACKEND = ROOT / "scripts" / "fs" / "bcachefs.sh"
BCACHEFS_DEBUG = ROOT / "scripts" / "lib" / "bcachefs-debug.sh"
BCACHEFS_REPRO = ROOT / "scripts" / "repro-bcachefs-ec-evacuate.sh"
BTRFS_RAID6_REPRO = ROOT / "scripts" / "repro-btrfs-raid6-degraded-write.sh"
BENCH_WORKFLOW = ROOT / ".github" / "workflows" / "bench.yml"
HARDWARE_BENCH_WORKFLOW = (
    ROOT / ".github" / "workflows" / "bench-real-hw.yml"
)
SAS_HDD_BENCH_WORKFLOW = (
    ROOT / ".github" / "workflows" / "bench-real-hw-sas-hdd.yml"
)
HYBRID_TIER_WORKFLOW = (
    ROOT / ".github" / "workflows" / "bench-real-hw-sas-hdd-hybrid-tier.yml"
)
HYBRID_TIER_V2_WORKFLOW = (
    ROOT / ".github" / "workflows" / "bench-real-hw-sas-hdd-hybrid-tier-v2.yml"
)
THREE_COPY_WORKFLOW = (
    ROOT / ".github" / "workflows" / "bench-real-hw-sas-hdd-three-copy.yml"
)
RERUN_SLOW_WORKFLOW = ROOT / ".github" / "workflows" / "rerun-slow.yml"
PAGES_WORKFLOW = ROOT / ".github" / "workflows" / "publish-pages.yml"
BCACHEFS_REPRO_WORKFLOW = (
    ROOT / ".github" / "workflows" / "repro-bcachefs-ec.yml"
)
BTRFS_RAID6_REPRO_WORKFLOW = (
    ROOT / ".github" / "workflows" / "repro-btrfs-raid6.yml"
)

METRIC_CONTRACT = [
    ("seqwrite_mbps", "Sequential write", "MiB/s", "higher"),
    ("randwrite_iops", "Random write, 4k + fsync", "IOPS", "higher"),
    ("randwrite4_iops", "Random write, 4 threads", "IOPS", "higher"),
    ("fsync_p99_ms", "fsync p99 latency", "ms", "lower"),
    ("fsync_p999_ms", "fsync p99.9 latency", "ms", "lower"),
    ("randread_iops", "Random read, 4k cold cache", "IOPS", "higher"),
    ("randread4_iops", "Random read, 4 threads", "IOPS", "higher"),
    ("seqread_mbps", "Sequential read", "MiB/s", "higher"),
    ("lat_idle_p99_ms", "Trivial-op p99, idle", "ms", "lower"),
    ("lat_load_p99_ms", "Trivial-op p99 under streaming write", "ms", "lower"),
    ("lat_load_max_ms", "Trivial-op worst case under load", "ms", "lower"),
    ("lat_load_ops", "Trivial ops completed under load", "ops", "higher"),
    ("smalltree_create_ms", "Create 20k-file tree", "ms", "lower"),
    ("smalltree_create4_ms", "Create 20k-file tree, 4 workers", "ms", "lower"),
    ("smalltree_cp_ms", "cp -r 20k-file tree, cold", "ms", "lower"),
    ("smalltree_rm_ms", "rm -rf 20k-file tree", "ms", "lower"),
    ("sparse_create_ms", "ftruncate empty file to 1G", "ms", "lower"),
    ("sparse_create_bytes", "Bytes allocated for sparse 1G", "B", "lower"),
    ("sparse_grow_ms", "ftruncate 256M file to 512M", "ms", "lower"),
    ("largedir_create_ms", "Create 100k files in one directory", "ms", "lower"),
    ("largedir_readdir_cold_ms", "Enumerate 100k names, cold", "ms", "lower"),
    ("largedir_stat_cold_ms", "Stat 100k files, cold", "ms", "lower"),
    ("largedir_stat_warm_ms", "Stat 100k files, warm", "ms", "lower"),
    ("largedir_delete_ms", "Delete 100k-file directory", "ms", "lower"),
    ("snapshot_create_ms", "Snapshot create", "ms", "lower"),
    ("snapshot_delete_ms", "Snapshot delete (all)", "ms", "lower"),
    ("reclaim_s", "Space reclaim after delete", "s", "lower"),
    ("reclaim_write_mbps", "Write during reclaim", "MiB/s", "higher"),
    ("compress_ratio", "zstd compression ratio", "x", "higher"),
    ("compress_write_mbps", "Compressible-data write", "MiB/s", "higher"),
    ("reflink_ms", "Reflink copy of 2G", "ms", "lower"),
    ("divergence_plain_mbps", "Overwrite plain file", "MiB/s", "higher"),
    ("divergence_clone_mbps", "Overwrite fresh reflink clone", "MiB/s", "higher"),
    ("divergence_snap_mbps", "Overwrite freshly-snapshotted file", "MiB/s", "higher"),
    ("degraded_randwrite_iops", "Degraded random write", "IOPS", "higher"),
    ("degraded_randread_iops", "Degraded random read", "IOPS", "higher"),
    ("rebuild_s", "Rebuild after device loss", "s", "lower"),
    ("scrub_s", "Scrub after corruption", "s", "lower"),
    ("nearfull95_write_mbps", "Write near full (95% target)", "MiB/s", "higher"),
    ("nearfull99_write_mbps", "Write near full (99% target)", "MiB/s", "higher"),
    ("snapscale_create_ms", "Snapshot create at 500 snaps", "ms", "lower"),
    ("snapscale_remount_ms", "Remount with 500 snaps", "ms", "lower"),
    ("snapscale_delete_ms", "Delete 500 snapshots", "ms", "lower"),
]

BLOCK_IO_METRIC_CONTRACT = [
    ("seqwrite_write_amp", "Sequential write amplification", "x", "lower"),
    ("randwrite_write_amp", "Random write amplification, 4k + fsync", "x", "lower"),
    ("randwrite4_write_amp", "Random write amplification, 4 threads", "x", "lower"),
    ("randread_read_amp", "Random read amplification, 4k cold cache", "x", "lower"),
    ("randread4_read_amp", "Random read amplification, 4 threads", "x", "lower"),
    ("seqread_read_amp", "Sequential read amplification", "x", "lower"),
    (
        "smalltree_create_write_amp",
        "Write amplification, create 20k-file tree",
        "x",
        "lower",
    ),
    (
        "smalltree_cp_write_amp",
        "Write amplification, cp -r 20k-file tree",
        "x",
        "lower",
    ),
    ("aging_write_amp", "Write amplification under snapshot aging", "x", "lower"),
    ("compress_write_amp", "Write amplification, compressible data", "x", "lower"),
    (
        "divergence_plain_write_amp",
        "Write amplification, overwrite plain file",
        "x",
        "lower",
    ),
    (
        "divergence_clone_write_amp",
        "Write amplification, overwrite fresh reflink clone",
        "x",
        "lower",
    ),
    (
        "divergence_snap_write_amp",
        "Write amplification, overwrite freshly-snapshotted file",
        "x",
        "lower",
    ),
    (
        "largedir_create_bytes_per_file",
        "Bytes written per file, create in 100k directory",
        "B/file",
        "lower",
    ),
    (
        "largedir_delete_bytes_per_file",
        "Bytes written per file, delete 100k directory",
        "B/file",
        "lower",
    ),
    (
        "smalltree_rm_bytes_per_file",
        "Bytes written per file, rm -rf 20k-file tree",
        "B/file",
        "lower",
    ),
    (
        "snapscale_create_bytes_per_snapshot",
        "Bytes written per snapshot create",
        "B/snapshot",
        "lower",
    ),
]

HARDWARE_METRIC_CONTRACT = [
    ("randwrite8_iops", "Random write, 8 workers", "IOPS", "higher"),
    ("randwrite16_iops", "Random write, 16 workers", "IOPS", "higher"),
    (
        "randwrite4_sharded_iops",
        "Random write, 4 shard-aware workers",
        "IOPS",
        "higher",
    ),
    (
        "randwrite8_sharded_iops",
        "Random write, 8 shard-aware workers",
        "IOPS",
        "higher",
    ),
    (
        "randwrite16_sharded_iops",
        "Random write, 16 shard-aware workers",
        "IOPS",
        "higher",
    ),
    ("randread8_iops", "Random read, 8 workers", "IOPS", "higher"),
    ("randread16_iops", "Random read, 16 workers", "IOPS", "higher"),
]

FAILURE_DOMAIN_CARD_METRIC_CONTRACT = [
    ("double_loss_randwrite_iops", "Two-loss random write", "IOPS", "higher"),
    ("double_loss_randread_iops", "Two-loss random read", "IOPS", "higher"),
    ("double_rebuild_s", "Rebuild after two member losses", "s", "lower"),
    ("post_double_scrub_s", "Scrub after two-member rebuild", "s", "lower"),
]
FAILURE_DOMAIN_METRICS = {
    "single_loss_data_intact",
    "post_single_rebuild_data_intact",
    "double_loss_mounted",
    "double_loss_data_intact",
}
FAILURE_RECOVERY_METRICS = {
    "double_loss_randwrite_iops",
    "double_loss_randread_iops",
    "double_rebuild_s",
    "post_double_rebuild_data_intact",
    "post_double_scrub_s",
    "post_double_scrub_ok",
}


def run_script(script, *args):
    return subprocess.run(
        [sys.executable, str(script), *(str(arg) for arg in args)],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )


def run_audit(runs):
    return run_script(AUDIT, "--allow-partial", runs)


def run_benchmark_shell(source, *args):
    return subprocess.run(
        ["bash", "-c", f'source "$1"\n{source}', "bash", str(RUN_BENCH), *args],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )


def dashboard_data(html):
    prefix = "const DATA = "
    suffix = ";\nconst SLOTS = "
    start = html.index(prefix) + len(prefix)
    end = html.index(suffix, start)
    return json.loads(html[start:end])


class DashboardRegressionTests(unittest.TestCase):
    def test_workload_metrics_are_separate_from_chart_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"
            shutil.copytree(FIXTURE_RUNS, runs)
            path = runs / "101" / "result-btrfs-raid1.json"
            doc = json.loads(path.read_text())
            doc["results"]["db_oltp_read_iops"] = 1234
            path.write_text(json.dumps(doc))
            output = Path(tmp) / "index.html"
            result = run_script(DASHBOARD, "--runs", runs, "--out", output)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = dashboard_data(output.read_text())

        self.assertEqual(
            [metric["key"] for metric in data["workloadMetrics"]],
            ["db_oltp_read_iops"],
        )
        self.assertNotIn("db_oltp_read_iops", {metric["key"] for metric in data["metrics"]})

    def test_bcachefs_ec_label_is_explicit_without_changing_result_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"
            shutil.copytree(FIXTURE_RUNS, runs)
            ec_file = None
            for path in runs.rglob("result-*.json"):
                doc = json.loads(path.read_text())
                if doc["fs"] == "bcachefs":
                    doc["layout"] = "ec"
                    path.write_text(json.dumps(doc))
                    ec_file = path
            self.assertIsNotNone(ec_file)
            output = Path(tmp) / "index.html"
            result = run_script(DASHBOARD, "--runs", runs, "--out", output)
            self.assertEqual(result.returncode, 0, result.stderr)
            html = output.read_text()
            data = dashboard_data(html)
            entities = {entity["id"]: entity for entity in data["entities"]}
            self.assertEqual(entities["bcachefs/ec"]["label"], "bcachefs/ec (replicas=3)")
            self.assertEqual(entities["ext4/single"]["label"], "ext4/single")
            self.assertIn("bcachefs/ec", data["latest"]["results"])
            self.assertNotIn("bcachefs/ec (replicas=3)", data["latest"]["results"])
            self.assertIn('id: e.id, name: labelOf(e), type: "line"', html)
            self.assertIn("chipBtns.set(e.id, b)", html)
            summary = subprocess.run(["bash", str(SUMMARIZE), str(ec_file)],
                                     text=True, capture_output=True)
            self.assertEqual(summary.returncode, 0, summary.stderr)
            self.assertIn("| bcachefs | ec (replicas=3) |", summary.stdout)

    def test_generated_dashboard_preserves_current_data_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "index.html"
            result = run_script(
                DASHBOARD,
                "--runs",
                FIXTURE_RUNS,
                "--out",
                output,
                "--repo",
                "https://example.test/fsbench",
                "--run-cadence",
                "6-hourly cron + every push",
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("wrote", result.stdout)
            html = output.read_text()
            data = dashboard_data(html)

        self.assertEqual(data["latest"]["date"], "2026-07-16T10:02:00Z")
        self.assertEqual(data["latest"]["kernel"], "6.18.0-fixture")
        self.assertEqual(data["runCount"], 2)
        self.assertEqual(data["stale"], ["ext4/single", "zfs/mirror"])
        self.assertEqual(
            [entity["id"] for entity in data["entities"]],
            [
                "ext4/single",
                "xfs/zvol",
                "zfs/mirror",
                "btrfs/raid1",
                "bcachefs/replicas2",
            ],
        )
        self.assertEqual(
            data["metrics"],
            [
                {"key": key, "label": label, "unit": unit, "better": better}
                for key, label, unit, better in METRIC_CONTRACT
                + BLOCK_IO_METRIC_CONTRACT
            ],
        )
        for key, _label, _unit, _better in BLOCK_IO_METRIC_CONTRACT:
            self.assertIn("block-io-counters.py", str(data["docs"][key]["src"]))
        latest = data["latest"]["results"]
        self.assertEqual(latest["ext4/single"]["seqwrite_mbps"], 510.2)
        self.assertEqual(latest["btrfs/raid1"]["aging_mbps"], [42.0, 39.5, 37.0])
        self.assertIn("let trendDays = 30;  // 0 = all", html)
        self.assertIn("let explorerDays = 30;", html)
        self.assertIsNone(latest["zfs/mirror"]["reflink_ms"])
        self.assertIsNone(latest["bcachefs/replicas2"]["scrub_found"])
        self.assertEqual(
            latest["bcachefs/replicas2"]["calibration"],
            {"seqwrite_mbps": 404.0, "randwrite_iops": 14300.0},
        )
        self.assertEqual(
            latest["bcachefs/replicas2"]["version"],
            "tools 1.38.1 / module 1.38.1",
        )
        self.assertEqual(data["repo"], "https://example.test/fsbench")
        self.assertIsNone(data["hardwareProfile"])
        self.assertIsNone(data["benchmarkScenario"])
        self.assertEqual(data["setupDetails"], [])
        entities = {entity["id"]: entity for entity in data["entities"]}
        self.assertIn("reflink", entities["xfs/zvol"]["capabilities"])
        self.assertNotIn("reflink", entities["ext4/single"]["capabilities"])
        self.assertEqual(data["historyBranch"], "results-data")
        self.assertEqual(data["runCadence"], "6-hourly cron + every push")
        self.assertIn(
            "(DATA.runCadence ? ` (${DATA.runCadence}).` : \".\")",
            html,
        )
        self.assertIn(
            "Runs produced before this barrier was added",
            data["docs"]["sparse_create_ms"]["text"],
        )
        self.assertIn('href="https://github.com/nasty-project/nasty"', html)
        for legacy_section in (
            "Latest run",
            "Snapshot aging",
            "Trends across runs",
            "Table view",
        ):
            self.assertIn(legacy_section, html)
        self.assertIn("Summary indices", html)
        self.assertIn("How to read these results", html)
        self.assertIn("not an industry-standard benchmark suite", html)
        self.assertIn("The monitoring database profile uses direct I/O", html)
        self.assertIn("This does not certify the whole filesystem", html)
        self.assertIn('label: "Corruption probe"', html)
        self.assertIn('["SURVIVED", "pass"', html)
        self.assertIn('["Native CoW"', html)
        self.assertIn('["Reflink"', html)
        self.assertIn('["UNPROVEN", "lucky"', html)
        self.assertIn("content.appendChild(buildScoreSummary(view));", html)
        self.assertIn("select a score", html)
        self.assertIn("to expand its normalized contributions", html)
        self.assertIn('class: "index-sort"', html)
        self.assertIn("let indexSortCol = null", html)
        self.assertIn('class: "index-detail-row"', html)
        self.assertIn('"aria-expanded": "false"', html)
        self.assertIn(
            "all detailed dashboard views remain available below",
            html,
        )
        self.assertLess(
            html.index("content.appendChild(buildScoreSummary(view));"),
            html.index('content.appendChild(el("h2", {}, "Latest run"));'),
        )
        self.assertIn("Explore trends", html)
        self.assertIn("content.appendChild(buildExplorer(view));", html)
        self.assertIn(
            "https://cdn.jsdelivr.net/npm/echarts@6.0.0/dist/echarts.min.js",
            html,
        )
        self.assertNotIn(
            '<script src="https://cdn.jsdelivr.net/npm/echarts',
            html,
        )
        self.assertIn("rebuild();\nloadExplorerLibrary();", html)
        self.assertIn(
            "sha384-F07Cpw5v8spSU0H113F33m2NQQ/o6GqPTnTjf45ssG4Q6q58ZwhxBiQtIaqvnSpR",
            html,
        )
        self.assertIn(
            "the existing dashboard charts are unaffected",
            html,
        )
        self.assertEqual(
            [
                run["results"].get("ext4/single", {}).get("seqwrite_mbps")
                for run in data["runs"]
            ],
            [510.2, None],
        )
        self.assertEqual(
            [
                run["results"].get("btrfs/raid1", {}).get("seqwrite_mbps")
                for run in data["runs"]
            ],
            [None, 360.0],
        )

    def test_dashboard_distinguishes_runs_from_compacted_trend_points(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs = tmp / "runs"
            shutil.copytree(FIXTURE_RUNS / "100", runs / "100")
            shutil.copytree(FIXTURE_RUNS / "100", runs / "101")
            shutil.copytree(FIXTURE_RUNS / "101", runs / "102")
            output = tmp / "index.html"

            result = run_script(
                DASHBOARD,
                "--runs",
                runs,
                "--out",
                output,
                "--window",
                1,
            )
            data = dashboard_data(output.read_text())

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(data["runCount"], 3)
        self.assertEqual(len(data["runs"]), 2)
        self.assertTrue(data["runs"][0]["agg"])

    def test_dashboard_only_exposes_hardware_metrics_when_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs = tmp / "runs"
            shutil.copytree(FIXTURE_RUNS, runs)
            result_path = runs / "101" / "result-btrfs-raid1.json"
            document = json.loads(result_path.read_text())
            for index, (key, _label, _unit, _better) in enumerate(
                HARDWARE_METRIC_CONTRACT, start=1
            ):
                document["results"][key] = index * 1000
            result_path.write_text(json.dumps(document))
            output = tmp / "index.html"

            result = run_script(DASHBOARD, "--runs", runs, "--out", output)
            data = dashboard_data(output.read_text())

        self.assertEqual(result.returncode, 0, result.stderr)
        hardware_metrics = [
            (metric["key"], metric["label"], metric["unit"], metric["better"])
            for metric in data["metrics"]
            if metric["key"] in {item[0] for item in HARDWARE_METRIC_CONTRACT}
        ]
        self.assertEqual(hardware_metrics, HARDWARE_METRIC_CONTRACT)

    def test_dashboard_allows_missing_legacy_profile_but_rejects_conflicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"
            output = Path(tmp) / "index.html"
            shutil.copytree(FIXTURE_RUNS, runs)
            args = (
                "--runs",
                runs,
                "--out",
                output,
                "--hardware-profile",
                "farm3",
                "--expected-hardware-profile",
                "farm3",
                "--allow-missing-hardware-profile",
            )

            legacy = run_script(DASHBOARD, *args)
            legacy_data = dashboard_data(output.read_text())
            conflicting_file = runs / "101" / "result-btrfs-raid1.json"
            document = json.loads(conflicting_file.read_text())
            document["hardware_profile"] = "sas-hdd"
            conflicting_file.write_text(json.dumps(document))
            conflicting = run_script(DASHBOARD, *args)

        self.assertEqual(legacy.returncode, 0, legacy.stderr)
        self.assertEqual(legacy_data["hardwareProfile"], "farm3")
        self.assertIsNone(legacy_data["runCadence"])
        self.assertEqual(conflicting.returncode, 1)
        self.assertIn(
            "hardware_profile must be 'farm3', got 'sas-hdd'", conflicting.stderr
        )

    def test_dashboard_validates_and_displays_benchmark_scenario(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"
            output = Path(tmp) / "index.html"
            shutil.copytree(FIXTURE_RUNS, runs)
            for result_file in runs.glob("*/*.json"):
                document = json.loads(result_file.read_text())
                document["benchmark_scenario"] = "hybrid-isolated"
                result_file.write_text(json.dumps(document))

            accepted = run_script(
                DASHBOARD,
                "--runs",
                runs,
                "--out",
                output,
                "--expected-benchmark-scenario",
                "hybrid-isolated",
            )
            html = output.read_text()
            data = dashboard_data(html)
            conflicting_file = runs / "100" / "result-ext4-single.json"
            document = json.loads(conflicting_file.read_text())
            document["benchmark_scenario"] = "other"
            conflicting_file.write_text(json.dumps(document))
            rejected = run_script(
                DASHBOARD,
                "--runs",
                runs,
                "--out",
                output,
                "--expected-benchmark-scenario",
                "hybrid-isolated",
            )

        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertEqual(data["benchmarkScenario"], "hybrid-isolated")
        self.assertIn(
            '(DATA.benchmarkScenario ? ` · ${DATA.benchmarkScenario}` : "")',
            html,
        )
        self.assertIn("Benchmark scenario: ${DATA.benchmarkScenario}.", html)
        self.assertEqual(rejected.returncode, 1)
        self.assertIn(
            "benchmark_scenario must be 'hybrid-isolated', got 'other'",
            rejected.stderr,
        )

    def test_dashboard_displays_explicit_test_setup(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "index.html"
            result = run_script(
                DASHBOARD,
                "--runs",
                FIXTURE_RUNS,
                "--out",
                output,
                "--setup-detail",
                "Physical media=Six SAS HDDs",
                "--setup-detail",
                "Topology=Four members plus one rebuild spare",
            )
            html = output.read_text()
            data = dashboard_data(html)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            data["setupDetails"],
            [
                {"label": "Physical media", "value": "Six SAS HDDs"},
                {
                    "label": "Topology",
                    "value": "Four members plus one rebuild spare",
                },
            ],
        )
        self.assertIn('setup.appendChild(el("h2", {}, "Test setup"));', html)
        self.assertIn("description.textContent = detail.value", html)

    def test_dashboard_links_to_other_environments(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "index.html"
            result = run_script(
                DASHBOARD,
                "--runs",
                FIXTURE_RUNS,
                "--out",
                output,
                "--dashboard-link",
                "Real hardware=real-hw/",
                "--dashboard-link",
                "SAS HDD=sas-hdd/",
            )
            html = output.read_text()
            data = dashboard_data(html)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            data["dashboardLinks"],
            [
                {"label": "Real hardware", "url": "real-hw/"},
                {"label": "SAS HDD", "url": "sas-hdd/"},
            ],
        )
        self.assertIn('"aria-label": "Other benchmark environments"', html)
        self.assertIn("anchor.textContent = link.label", html)


class AuditRegressionTests(unittest.TestCase):
    def test_workload_nulls_distinguish_skipped_and_missing_measurements(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"
            shutil.copytree(FIXTURE_RUNS, runs)
            path = runs / "101" / "result-btrfs-raid1.json"
            doc = json.loads(path.read_text())
            doc["results"]["metadata_tree_xattr_ms"] = None
            path.write_text(json.dumps(doc))

            skipped = run_audit(runs)
            self.assertEqual(skipped.returncode, 0, skipped.stdout + skipped.stderr)
            self.assertIn("no anomalies found", skipped.stdout)

            doc["extra_workloads"] = True
            path.write_text(json.dumps(doc))
            unsupported_xattrs = run_audit(runs)
            self.assertEqual(unsupported_xattrs.returncode, 0, unsupported_xattrs.stdout)
            self.assertIn("metadata_tree_xattr_ms: extended attributes were not measured",
                          unsupported_xattrs.stdout)

            doc["results"]["metadata_tree_create_ms"] = None
            path.write_text(json.dumps(doc))
            failed = run_audit(runs)
            self.assertEqual(failed.returncode, 1, failed.stdout + failed.stderr)
            self.assertIn("metadata_tree_create_ms: unexpectedly null", failed.stdout)

    def test_representative_history_has_no_anomalies(self):
        result = run_audit(FIXTURE_RUNS)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("audited 2 runs, 3 entities in latest", result.stdout)
        self.assertIn("no anomalies found", result.stdout)

    def test_integrity_failure_is_a_hard_anomaly(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"
            shutil.copytree(FIXTURE_RUNS, runs)
            result_file = runs / "101" / "result-btrfs-raid1.json"
            document = json.loads(result_file.read_text())
            document["results"]["data_intact"] = False
            result_file.write_text(json.dumps(document))

            result = run_audit(runs)

        self.assertEqual(result.returncode, 1)
        self.assertIn("## HARD anomalies", result.stdout)
        self.assertIn(
            "btrfs/raid1: data NOT intact after scrub — self-healing failed",
            result.stdout,
        )

    def test_fiemap_null_is_expected_without_reflink_support(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"
            shutil.copytree(FIXTURE_RUNS, runs)
            for name in ("result-ext4-single.json", "result-zfs-mirror.json"):
                shutil.copy2(runs / "100" / name, runs / "101" / name)

            result = run_audit(runs)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("audited 2 runs, 5 entities in latest", result.stdout)
        self.assertIn("no anomalies found", result.stdout)

    def test_fiemap_null_is_rejected_with_reflink_support(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"
            shutil.copytree(FIXTURE_RUNS, runs)
            result_file = runs / "101" / "result-xfs-zvol.json"
            document = json.loads(result_file.read_text())
            document["results"]["reflink_fiemap_shared"] = None
            result_file.write_text(json.dumps(document))

            result = run_audit(runs)

        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "xfs/zvol.reflink_fiemap_shared: unexpectedly null",
            result.stdout,
        )

    def test_reflink_null_is_rejected_for_current_zfs_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"
            shutil.copytree(FIXTURE_RUNS, runs)
            result_file = runs / "101" / "result-zfs-mirror.json"
            shutil.copy2(runs / "100" / result_file.name, result_file)
            document = json.loads(result_file.read_text())
            document["schema_version"] = 6
            document["block_queue"] = [{
                "device": "/dev/loop0",
                "scheduler": "none",
                "nr_requests": 128,
                "read_ahead_kb": 128,
                "nomerges": 0,
                "rotational": 0,
                "wbt_lat_usec": 2000,
            }]
            result_file.write_text(json.dumps(document))

            result = run_audit(runs)

        self.assertEqual(result.returncode, 1)
        self.assertIn("zfs/mirror.reflink_ms: unexpectedly null", result.stdout)

    def test_missing_latest_metric_is_a_hard_anomaly(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"
            shutil.copytree(FIXTURE_RUNS, runs)
            result_file = runs / "101" / "result-btrfs-raid1.json"
            document = json.loads(result_file.read_text())
            del document["results"]["sparse_grow_bytes"]
            result_file.write_text(json.dumps(document))

            result = run_audit(runs)

        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "btrfs/raid1: schema document.results: missing metrics: "
            "sparse_grow_bytes",
            result.stdout,
        )

    def test_wrong_latest_metric_type_is_a_hard_anomaly(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"
            shutil.copytree(FIXTURE_RUNS, runs)
            result_file = runs / "101" / "result-btrfs-raid1.json"
            document = json.loads(result_file.read_text())
            document["results"]["seqwrite_mbps"] = "fast"
            result_file.write_text(json.dumps(document))

            result = run_audit(runs)

        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "btrfs/raid1: schema document.results.seqwrite_mbps: "
            "expected number, got str",
            result.stdout,
        )

    def test_idle_latency_above_loaded_is_a_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"
            shutil.copytree(FIXTURE_RUNS, runs)
            result_file = runs / "101" / "result-btrfs-raid1.json"
            document = json.loads(result_file.read_text())
            document["results"]["lat_idle_p99_ms"] = 12.0
            document["results"]["lat_load_p99_ms"] = 8.0
            result_file.write_text(json.dumps(document))

            result = run_audit(runs)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("## Warnings", result.stdout)
        self.assertIn(
            "btrfs/raid1: trivial-op latency idle > under-load "
            "(12.0 > 8.0 ms)",
            result.stdout,
        )

    def test_historical_documents_are_not_forced_through_current_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"
            shutil.copytree(FIXTURE_RUNS, runs)
            result_file = runs / "100" / "result-ext4-single.json"
            document = json.loads(result_file.read_text())
            del document["results"]["sparse_grow_bytes"]
            result_file.write_text(json.dumps(document))

            result = run_audit(runs)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("no anomalies found", result.stdout)

    def test_incomplete_latest_matrix_is_a_hard_anomaly(self):
        result = run_script(AUDIT, FIXTURE_RUNS)

        self.assertEqual(result.returncode, 1)
        self.assertIn("latest run missing configurations:", result.stdout)

    def test_real_hardware_allows_skipped_enospc_and_degraded_phases(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"
            shutil.copytree(FIXTURE_RUNS, runs)
            result_file = runs / "101" / "result-btrfs-raid1.json"
            document = json.loads(result_file.read_text())
            document["devices"] = "/dev/sdb /dev/sdc /dev/sdd /dev/sde"
            for key in (
                "degraded_randwrite_iops",
                "degraded_randread_iops",
                "rebuild_s",
                "nearfull95_write_mbps",
                "nearfull99_write_mbps",
                "nearfull95_pct",
                "nearfull99_pct",
                "enospc_delete_ok",
                "enospc_recover_ok",
            ):
                document["results"][key] = None
            result_file.write_text(json.dumps(document))

            result = run_audit(runs)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("no anomalies found", result.stdout)

    def test_reclaim_timeout_reports_restored_space(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"
            shutil.copytree(FIXTURE_RUNS, runs)
            result_file = runs / "101" / "result-btrfs-raid1.json"
            document = json.loads(result_file.read_text())
            document["results"]["reclaim_s"] = None
            document["results"]["reclaim_free_pct"] = 82.4
            result_file.write_text(json.dumps(document))

            result = run_audit(runs)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(
            "btrfs/raid1: reclaim did not finish within 300s; "
            "82.4% restored, target 85%",
            result.stdout,
        )

    def test_schema_v3_reclaim_timeout_uses_80_percent_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"
            shutil.copytree(FIXTURE_RUNS, runs)
            result_file = runs / "101" / "result-btrfs-raid1.json"
            document = json.loads(result_file.read_text())
            document["schema_version"] = 3
            document["results"]["reclaim_s"] = None
            document["results"]["reclaim_free_pct"] = 78.4
            result_file.write_text(json.dumps(document))

            result = run_audit(runs)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(
            "btrfs/raid1: reclaim did not finish within 300s; "
            "78.4% restored, target 80%",
            result.stdout,
        )

    def test_expected_scenario_and_configuration_set_are_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"
            shutil.copytree(FIXTURE_RUNS, runs)
            for result_file in runs.glob("*/*.json"):
                document = json.loads(result_file.read_text())
                document["benchmark_scenario"] = "hybrid-isolated"
                result_file.write_text(json.dumps(document))
            entities = [
                "btrfs/raid1",
                "bcachefs/replicas2",
                "xfs/zvol",
            ]
            configuration_args = [
                item
                for entity in entities
                for item in ("--expected-configuration", entity)
            ]

            accepted = run_script(
                AUDIT,
                "--expected-benchmark-scenario",
                "hybrid-isolated",
                *configuration_args,
                runs,
            )
            missing = run_script(
                AUDIT,
                "--expected-benchmark-scenario",
                "hybrid-isolated",
                *configuration_args,
                "--expected-configuration",
                "ext4/single",
                runs,
            )
            conflicting_file = runs / "100" / "result-ext4-single.json"
            document = json.loads(conflicting_file.read_text())
            document["benchmark_scenario"] = "other"
            conflicting_file.write_text(json.dumps(document))
            rejected = run_script(
                AUDIT,
                "--allow-partial",
                "--expected-benchmark-scenario",
                "hybrid-isolated",
                runs,
            )

        self.assertEqual(accepted.returncode, 0, accepted.stdout + accepted.stderr)
        self.assertIn("no anomalies found", accepted.stdout)
        self.assertEqual(missing.returncode, 1)
        self.assertIn("latest run missing configurations: ext4/single", missing.stdout)
        self.assertEqual(rejected.returncode, 1)
        self.assertIn(
            "benchmark_scenario must be 'hybrid-isolated', got 'other'",
            rejected.stderr,
        )


class ResultSchemaTests(unittest.TestCase):
    def write_complete_result_set(self, directory):
        configurations = json.loads(SCHEMA.read_text())["configurations"]
        template = json.loads(
            (FIXTURE_RUNS / "101" / "result-btrfs-raid1.json").read_text()
        )
        paths = []
        for entity in configurations:
            fs, layout = entity.split("/", 1)
            document = template.copy()
            document["fs"] = fs
            document["layout"] = layout
            path = Path(directory) / f"result-{fs}-{layout}.json"
            path.write_text(json.dumps(document))
            paths.append(path)
        return paths

    def test_manifest_preserves_dashboard_metric_contract(self):
        schema = json.loads(SCHEMA.read_text())
        metrics = schema["metrics"]
        expected_cards = (
            METRIC_CONTRACT[:3]
            + HARDWARE_METRIC_CONTRACT[:5]
            + METRIC_CONTRACT[3:7]
            + HARDWARE_METRIC_CONTRACT[5:]
            + METRIC_CONTRACT[7:]
        )
        failure_index = next(
            index
            for index, metric in enumerate(expected_cards)
            if metric[0] == "rebuild_s"
        ) + 1
        expected_cards[failure_index:failure_index] = FAILURE_DOMAIN_CARD_METRIC_CONTRACT
        expected_cards += BLOCK_IO_METRIC_CONTRACT

        self.assertEqual(schema["schema_version"], 8)
        self.assertEqual(
            [
                (metric["key"], metric["label"], metric["unit"], metric["better"])
                for metric in metrics
                if metric["display"] == "card"
            ],
            expected_cards,
        )
        self.assertEqual(len({metric["key"] for metric in metrics}), len(metrics))
        optional = {
            metric["key"]
            for metric in metrics
            if not metric.get("required", True)
        }
        self.assertEqual(
            optional,
            {metric[0] for metric in HARDWARE_METRIC_CONTRACT}
            | FAILURE_DOMAIN_METRICS
            | FAILURE_RECOVERY_METRICS,
        )
        dashboard = DASHBOARD.read_text()
        score_model = dashboard[
            dashboard.index("const SCORE_MODEL") : dashboard.index("const scoreMetric")
        ]
        for key, _label, _unit, _better in (
            HARDWARE_METRIC_CONTRACT + BLOCK_IO_METRIC_CONTRACT
        ):
            self.assertNotIn(key, score_model)

    def test_block_queue_provenance_resolves_stacked_devices(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sysfs = root / "class" / "block"
            devices = root / "devices"
            sysfs.mkdir(parents=True)

            for name, scheduler, rotational in (
                ("sda", "none [mq-deadline] kyber", 1),
                ("sdb", "[none] mq-deadline", 0),
            ):
                disk = devices / name
                partition = disk / f"{name}1"
                queue = disk / "queue"
                partition.mkdir(parents=True)
                queue.mkdir()
                (disk / "dev").write_text(f"8:{0 if name == 'sda' else 16}\n")
                (partition / "partition").write_text("1\n")
                (queue / "scheduler").write_text(scheduler + "\n")
                (queue / "nr_requests").write_text("128\n")
                (queue / "read_ahead_kb").write_text("256\n")
                (queue / "nomerges").write_text("0\n")
                (queue / "rotational").write_text(f"{rotational}\n")
                if name == "sda":
                    (queue / "wbt_lat_usec").write_text("75000\n")
                (sysfs / name).symlink_to(disk, target_is_directory=True)
                (sysfs / f"{name}1").symlink_to(
                    partition, target_is_directory=True
                )

            dm = devices / "dm-0"
            slaves = dm / "slaves"
            slaves.mkdir(parents=True)
            (dm / "dev").write_text("253:0\n")
            (slaves / "sda1").symlink_to(sysfs / "sda1")
            (slaves / "sdb1").symlink_to(sysfs / "sdb1")
            (sysfs / "dm-0").symlink_to(dm, target_is_directory=True)

            result = run_script(
                BLOCK_QUEUE_PROVENANCE,
                "--sysfs-root",
                sysfs,
                "/dev/dm-0",
                "/dev/sda1",
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(result.stdout),
            [
                {
                    "device": "/dev/sda",
                    "scheduler": "mq-deadline",
                    "nr_requests": 128,
                    "read_ahead_kb": 256,
                    "nomerges": 0,
                    "rotational": 1,
                    "wbt_lat_usec": 75000,
                },
                {
                    "device": "/dev/sdb",
                    "scheduler": "none",
                    "nr_requests": 128,
                    "read_ahead_kb": 256,
                    "nomerges": 0,
                    "rotational": 0,
                    "wbt_lat_usec": None,
                },
            ],
        )

    def test_block_io_counters_keep_partitions_as_leaves(self):
        def stat_line(read_ios, read_sectors, write_ios, write_sectors, discard=None):
            fields = [read_ios, 0, read_sectors, 0, write_ios, 0, write_sectors, 0, 0, 0, 0]
            if discard is not None:
                fields += [discard[0], 0, discard[1], 0, 0, 0]
            return " ".join(map(str, fields)) + "\n"

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sysfs = root / "class" / "block"
            devices = root / "devices"
            sysfs.mkdir(parents=True)

            disk = devices / "sda"
            disk.mkdir(parents=True)
            (disk / "dev").write_text("8:0\n")
            (disk / "stat").write_text(stat_line(900, 900, 900, 900, (9, 9)))
            (sysfs / "sda").symlink_to(disk, target_is_directory=True)
            for number in (1, 2):
                partition = disk / f"sda{number}"
                partition.mkdir()
                (partition / "partition").write_text(f"{number}\n")
                (partition / "dev").write_text(f"8:{number}\n")
                (partition / "stat").write_text(stat_line(1, 2, 3, 4, (0, 0)))
                (sysfs / f"sda{number}").symlink_to(
                    partition, target_is_directory=True
                )

            loop = devices / "loop7"
            loop.mkdir()
            (loop / "dev").write_text("7:7\n")
            (loop / "stat").write_text(stat_line(10, 20, 30, 40))
            (sysfs / "loop7").symlink_to(loop, target_is_directory=True)

            dm = devices / "dm-0"
            (dm / "slaves").mkdir(parents=True)
            (dm / "dev").write_text("253:0\n")
            (dm / "stat").write_text(stat_line(500, 500, 500, 500, (5, 5)))
            (dm / "slaves" / "sda1").symlink_to(sysfs / "sda1")
            (sysfs / "dm-0").symlink_to(dm, target_is_directory=True)

            roots = ("/dev/dm-0", "/dev/sda1", "/dev/sda2", "/dev/loop7")
            before = run_script(BLOCK_IO_COUNTERS, "--sysfs-root", sysfs, "snapshot", *roots)
            self.assertEqual(before.returncode, 0, before.stderr)
            self.assertEqual(
                sorted(entry["device"] for entry in json.loads(before.stdout).values()),
                ["/dev/loop7", "/dev/sda1", "/dev/sda2"],
            )

            (disk / "sda1" / "stat").write_text(stat_line(2, 10, 5, 12, (1, 8)))
            (disk / "stat").write_text(stat_line(9999, 9999, 9999, 9999, (99, 99)))
            (loop / "stat").write_text(stat_line(10, 20, 31, 48))
            delta = run_script(
                BLOCK_IO_COUNTERS, "--sysfs-root", sysfs, "delta", before.stdout, *roots
            )
            self.assertEqual(delta.returncode, 0, delta.stderr)
            document = json.loads(delta.stdout)
            self.assertEqual(
                document["total"],
                {
                    "read_ios": 1, "read_bytes": 8 * 512,
                    "write_ios": 3, "write_bytes": 16 * 512,
                    "discard_ios": None, "discard_bytes": None,
                },
            )
            leaves = {leaf["device"]: leaf for leaf in document["leaves"]}
            self.assertEqual(leaves["/dev/sda1"]["discard_bytes"], 8 * 512)
            self.assertEqual(leaves["/dev/sda2"]["write_bytes"], 0)

            (loop / "stat").write_text(stat_line(10, 20, 29, 40))
            decreased = run_script(
                BLOCK_IO_COUNTERS, "--sysfs-root", sysfs, "delta", before.stdout, *roots
            )
            self.assertNotEqual(decreased.returncode, 0)
            self.assertIn("/dev/loop7: write_ios decreased", decreased.stderr)

            (sysfs / "loop7").unlink()
            vanished = run_script(
                BLOCK_IO_COUNTERS, "--sysfs-root", sysfs, "delta", before.stdout, *roots
            )
            self.assertNotEqual(vanished.returncode, 0)
            self.assertIn("leaf devices changed inside the window", vanished.stderr)

    def test_scenario_and_topology_are_optional_nonempty_strings(self):
        schema = json.loads(SCHEMA.read_text())

        for key in ("benchmark_scenario", "topology"):
            self.assertEqual(
                schema["document"][key],
                {"type": "string", "nonempty": True, "required": False},
            )
        result = run_script(
            VALIDATOR,
            FIXTURE_RUNS / "101" / "result-btrfs-raid1.json",
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_schema_v6_requires_block_queue_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            result_file = Path(tmp) / "result.json"
            document = json.loads(
                (FIXTURE_RUNS / "101" / "result-btrfs-raid1.json").read_text()
            )
            document["schema_version"] = 6
            result_file.write_text(json.dumps(document))

            result = run_script(VALIDATOR, result_file)

        self.assertEqual(result.returncode, 1)
        self.assertIn("document: missing keys: block_queue", result.stderr)

    def test_schema_version_zero_cannot_bypass_required_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            result_file = Path(tmp) / "result.json"
            result_file.write_text('{"schema_version": 0}')

            result = run_script(VALIDATOR, result_file)

        self.assertEqual(result.returncode, 1)
        self.assertIn("schema_version: must be positive", result.stderr)
        self.assertIn("document: missing keys:", result.stderr)

    def test_configurations_match_benchmark_matrix(self):
        schema = json.loads(SCHEMA.read_text())
        matrix = re.findall(
            r"^\s+- fs: (\S+)\n\s+layout: (\S+)",
            BENCH_WORKFLOW.read_text(),
            re.MULTILINE,
        )

        self.assertEqual(
            list(schema["configurations"]),
            [f"{fs}/{layout}" for fs, layout in matrix],
        )

    def test_nullable_metrics_declare_capability_or_special_handling(self):
        schema = json.loads(SCHEMA.read_text())
        unscoped = [
            metric["key"]
            for metric in schema["metrics"]
            if metric.get("nullable") and "capability" not in metric
        ]

        self.assertEqual(
            unscoped,
            [
                "lat_load_p99_ms",
                "lat_load_max_ms",
                "db_oltp_read_iops",
                "db_oltp_write_iops",
                "mon_db_read_iops",
                "mon_db_write_iops",
                "mon_db_wal_sync_p99_ms",
                "vm_image_read_iops",
                "vm_image_write_iops",
                "metadata_tree_create_ms",
                "metadata_tree_stat_ms",
                "metadata_tree_rename_ms",
                "metadata_tree_xattr_ms",
                "metadata_tree_delete_ms",
            ],
        )

    def test_configuration_capabilities_are_known_and_unique(self):
        schema = json.loads(SCHEMA.read_text())
        metric_capabilities = {
            metric["capability"]
            for metric in schema["metrics"]
            if "capability" in metric
        }
        configuration_sets = list(schema["configurations"].values())
        configuration_sets += [
            capabilities
            for scenario in schema["scenario_configurations"].values()
            for capabilities in scenario.values()
        ]
        configured_capabilities = {
            capability
            for capabilities in configuration_sets
            for capability in capabilities
        }

        self.assertEqual(configured_capabilities, metric_capabilities)
        for capabilities in configuration_sets:
            self.assertEqual(len(capabilities), len(set(capabilities)))

    def test_all_representative_results_validate(self):
        fixtures = sorted(FIXTURE_RUNS.glob("*/*.json"))
        result = run_script(VALIDATOR, *fixtures)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("validated 5 result file(s)", result.stdout)

    def test_complete_result_set_is_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self.write_complete_result_set(tmp)

            result = run_script(VALIDATOR, "--complete-set", *paths)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            f"validated {len(paths)} result file(s) as a complete matrix",
            result.stdout,
        )

    def test_incomplete_result_set_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self.write_complete_result_set(tmp)
            missing = paths.pop()
            missing_document = json.loads(missing.read_text())
            missing_entity = (
                f"{missing_document['fs']}/{missing_document['layout']}"
            )
            missing.unlink()

            result = run_script(VALIDATOR, "--complete-set", *paths)

        self.assertEqual(result.returncode, 1)
        self.assertIn(
            f"result set missing configurations: {missing_entity}",
            result.stderr,
        )

    def test_duplicate_result_configuration_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self.write_complete_result_set(tmp)
            duplicate = Path(tmp) / "duplicate.json"
            shutil.copy2(paths[0], duplicate)

            result = run_script(VALIDATOR, "--complete-set", *paths, duplicate)

        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "result set has duplicate configurations: ext4/single",
            result.stderr,
        )

    def test_expected_hardware_profile_is_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            result_file = Path(tmp) / "result.json"
            document = json.loads(
                (FIXTURE_RUNS / "101" / "result-btrfs-raid1.json").read_text()
            )
            document["hardware_profile"] = "sas-hdd"
            result_file.write_text(json.dumps(document))

            accepted = run_script(
                VALIDATOR,
                "--expected-hardware-profile",
                "sas-hdd",
                result_file,
            )
            rejected = run_script(
                VALIDATOR,
                "--expected-hardware-profile",
                "farm3",
                result_file,
            )

        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertEqual(rejected.returncode, 1)
        self.assertIn(
            "hardware_profile must be 'farm3', got 'sas-hdd'", rejected.stderr
        )

    def test_expected_benchmark_scenario_is_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            result_file = Path(tmp) / "result.json"
            document = json.loads(
                (FIXTURE_RUNS / "101" / "result-btrfs-raid1.json").read_text()
            )
            document["benchmark_scenario"] = "hybrid-isolated"
            result_file.write_text(json.dumps(document))

            accepted = run_script(
                VALIDATOR,
                "--expected-benchmark-scenario",
                "hybrid-isolated",
                result_file,
            )
            rejected = run_script(
                VALIDATOR,
                "--expected-benchmark-scenario",
                "other",
                result_file,
            )

        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertEqual(rejected.returncode, 1)
        self.assertIn(
            "benchmark_scenario must be 'other', got 'hybrid-isolated'",
            rejected.stderr,
        )

    def test_malformed_benchmark_scenario_reports_a_schema_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            result_file = Path(tmp) / "result.json"
            document = json.loads(
                (FIXTURE_RUNS / "101" / "result-btrfs-raid1.json").read_text()
            )
            document["benchmark_scenario"] = ["three-copy-v1"]
            result_file.write_text(json.dumps(document))

            result = run_script(VALIDATOR, result_file)

        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "document.benchmark_scenario: expected string, got list", result.stderr
        )
        self.assertNotIn("Traceback", result.stderr)

    def test_explicit_three_configuration_complete_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for fixture in sorted((FIXTURE_RUNS / "101").glob("*.json")):
                path = Path(tmp) / fixture.name
                shutil.copy2(fixture, path)
                paths.append(path)
            documents = [json.loads(path.read_text()) for path in paths]
            entities = [f"{doc['fs']}/{doc['layout']}" for doc in documents]
            configuration_args = [
                item
                for entity in entities
                for item in ("--expected-configuration", entity)
            ]

            accepted = run_script(
                VALIDATOR,
                "--complete-set",
                *configuration_args,
                *paths,
            )
            missing = run_script(
                VALIDATOR,
                "--complete-set",
                *configuration_args,
                *paths[:-1],
            )
            unexpected_path = Path(tmp) / "unexpected.json"
            unexpected_document = documents[0].copy()
            unexpected_document["fs"] = "ext4"
            unexpected_document["layout"] = "single"
            unexpected_path.write_text(json.dumps(unexpected_document))
            unexpected = run_script(
                VALIDATOR,
                "--complete-set",
                *configuration_args,
                *paths,
                unexpected_path,
            )
            duplicate_path = Path(tmp) / "duplicate.json"
            shutil.copy2(paths[0], duplicate_path)
            duplicate = run_script(
                VALIDATOR,
                "--complete-set",
                *configuration_args,
                *paths,
                duplicate_path,
            )

        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertEqual(missing.returncode, 1)
        self.assertIn(
            f"result set missing configurations: {entities[-1]}", missing.stderr
        )
        self.assertEqual(unexpected.returncode, 1)
        self.assertIn(
            "result set has unknown configurations: ext4/single",
            unexpected.stderr,
        )
        self.assertEqual(duplicate.returncode, 1)
        self.assertIn(
            f"result set has duplicate configurations: {entities[0]}",
            duplicate.stderr,
        )

    def test_history_publication_requires_complete_result_set(self):
        workflow = BENCH_WORKFLOW.read_text()

        validation = workflow.index("Validate complete result set")
        publication = workflow.index("Append results to history branch")

        self.assertLess(validation, publication)
        self.assertIn(
            "validate-result.py --complete-set incoming/result-*.json",
            workflow,
        )
        self.assertIn("name: Store hosted results", workflow)
        self.assertNotIn("actions/deploy-pages", workflow)

    def test_only_hosted_dashboard_advertises_six_hour_cadence(self):
        hosted = BENCH_WORKFLOW.read_text()
        pages = PAGES_WORKFLOW.read_text()

        self.assertIn("cron: '17 */6 * * *'", hosted)
        self.assertNotIn("*/2", hosted)
        self.assertEqual(pages.count("--run-cadence"), 1)
        self.assertIn("--run-cadence '6-hourly cron + every push'", pages)

    def test_hardware_results_use_separate_history_and_dashboard(self):
        hosted = BENCH_WORKFLOW.read_text()
        hardware = HARDWARE_BENCH_WORKFLOW.read_text()
        sas_hdd = SAS_HDD_BENCH_WORKFLOW.read_text()
        pages = PAGES_WORKFLOW.read_text()

        self.assertIn("git -C data push origin results-data", hosted)
        self.assertIn("cp LICENSE-DATA data/LICENSE", hosted)
        self.assertNotIn("modern-fs-benchmark-run", hosted)
        self.assertNotIn("BENCH_DEVICES", hosted)
        self.assertIn("results-real-hw", hardware)
        self.assertIn(
            "git -C hardware-data push origin results-real-hw", hardware
        )
        self.assertIn("cp LICENSE-DATA hardware-data/LICENSE", hardware)
        self.assertIn('startswith("/dev/")', hardware)
        self.assertNotIn("actions/deploy-pages", hardware)
        self.assertIn("standard-data/runs", pages)
        self.assertIn("hardware-data/runs", pages)
        self.assertIn("site/real-hw/index.html", pages)
        self.assertIn("results-real-hw-sas-hdd", sas_hdd)
        self.assertNotIn("results-data", sas_hdd)
        self.assertIn(
            "git -C sas-hdd-data push origin results-real-hw-sas-hdd", sas_hdd
        )
        self.assertIn("hardware-profile:sas-hdd", sas_hdd)
        self.assertIn("--expected-hardware-profile sas-hdd", sas_hdd)
        self.assertIn("sas-hdd-data/runs", pages)
        self.assertIn("site/sas-hdd/index.html", pages)
        self.assertIn("site/sas-hdd/hybrid-tier/index.html", pages)
        self.assertIn("site/sas-hdd/hybrid-tier-v2/index.html", pages)
        self.assertIn("site/sas-hdd/three-copy/index.html", pages)
        self.assertNotIn("site/real-hw/sas-hdd/index.html", pages)
        self.assertIn("id: sas-hdd-history", pages)
        self.assertIn(
            "if: steps.sas-hdd-history.outputs.present == 'true'", pages
        )
        self.assertNotIn("continue-on-error: true", pages)
        self.assertIn("--expected-hardware-profile farm3", pages)
        self.assertIn("--allow-missing-hardware-profile", pages)
        self.assertIn("--expected-hardware-profile sas-hdd", pages)
        self.assertIn("Devices=Four 16 GiB loop devices", pages)
        self.assertIn("they are not independent physical disks", pages)
        self.assertIn("Physical media=Six independent 6 TB", pages)
        self.assertIn("Physical media=Eleven drives", pages)
        self.assertIn("Role use=Btrfs uses the 4 GiB", pages)
        self.assertIn("Btrfs=Single-profile Btrfs on eight-HDD md RAID10", pages)
        self.assertIn("ZFS=Four HDD mirror vdevs", pages)
        self.assertIn("bcachefs=Replicated HDD background target", pages)
        self.assertIn("Real hardware (farm3)=real-hw/", pages)
        self.assertIn("SAS HDD=sas-hdd/", pages)
        self.assertIn("Hosted CI=../", pages)
        self.assertIn("Real hardware (farm3)=../real-hw/", pages)
        self.assertIn("Hosted CI=../../", pages)
        self.assertIn("SAS HDD baseline=../", pages)
        self.assertIn("Hybrid tier v1=../hybrid-tier/", pages)
        self.assertIn("Hybrid tier v2=../hybrid-tier-v2/", pages)
        self.assertLess(
            pages.index("actions/upload-pages-artifact"),
            pages.index("actions/deploy-pages"),
        )

    def test_result_artifacts_replace_failed_attempts_on_retry(self):
        for workflow_path in (
            BENCH_WORKFLOW,
            HARDWARE_BENCH_WORKFLOW,
            SAS_HDD_BENCH_WORKFLOW,
            HYBRID_TIER_WORKFLOW,
            HYBRID_TIER_V2_WORKFLOW,
            THREE_COPY_WORKFLOW,
        ):
            workflow = workflow_path.read_text()
            upload = workflow.index("uses: actions/upload-artifact@v7")
            publish = workflow.index("\n  publish:", upload)
            self.assertIn("overwrite: true", workflow[upload:publish])

    def test_slow_runner_retry_ignores_publisher_only_failures(self):
        workflow = RERUN_SLOW_WORKFLOW.read_text()

        self.assertIn("Rerun failed benchmark jobs on fresh runners", workflow)
        self.assertIn(
            "/attempts/${{ github.event.workflow_run.run_attempt }}/jobs", workflow
        )
        self.assertIn('startswith(\"bench (\")', workflow)
        self.assertIn('.conclusion == \"failure\"', workflow)
        self.assertIn('.conclusion == \"timed_out\"', workflow)
        self.assertIn("not retrying publisher failures", workflow)
        self.assertIn("[.status, .run_attempt] | @tsv", workflow)
        self.assertIn("ignoring stale attempt", workflow)

    def test_unversioned_results_use_v1_contract(self):
        result = run_script(
            VALIDATOR,
            FIXTURE_RUNS / "100" / "result-ext4-single.json",
        )

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_schema_v2_requires_reclaim_telemetry(self):
        with tempfile.TemporaryDirectory() as tmp:
            result_file = Path(tmp) / "result.json"
            document = json.loads(
                (FIXTURE_RUNS / "101" / "result-btrfs-raid1.json").read_text()
            )
            del document["results"]["reclaim_free_pct"]
            result_file.write_text(json.dumps(document))

            result = run_script(VALIDATOR, result_file)

        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "document.results: missing metrics: reclaim_free_pct",
            result.stderr,
        )

    def test_schema_v4_requires_large_directory_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            result_file = Path(tmp) / "result.json"
            schema = json.loads(SCHEMA.read_text())
            document = json.loads(
                (FIXTURE_RUNS / "101" / "result-btrfs-raid1.json").read_text()
            )
            document["schema_version"] = 4
            introduced = [
                metric["key"]
                for metric in schema["metrics"]
                if metric.get("introduced") == 4
            ]
            for key in introduced:
                document["results"][key] = 1
            del document["results"]["largedir_stat_warm_ms"]
            result_file.write_text(json.dumps(document))

            result = run_script(VALIDATOR, result_file)

        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "document.results: missing metrics: largedir_stat_warm_ms",
            result.stderr,
        )

    def test_wrong_metric_type_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            result_file = Path(tmp) / "result.json"
            document = json.loads(
                (FIXTURE_RUNS / "101" / "result-btrfs-raid1.json").read_text()
            )
            document["results"]["seqwrite_mbps"] = "fast"
            result_file.write_text(json.dumps(document))

            result = run_script(VALIDATOR, result_file)

        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "document.results.seqwrite_mbps: expected number, got str",
            result.stderr,
        )

    def test_optional_hardware_metrics_are_validated_when_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            result_file = Path(tmp) / "result.json"
            document = json.loads(
                (FIXTURE_RUNS / "101" / "result-btrfs-raid1.json").read_text()
            )
            for key, _label, _unit, _better in HARDWARE_METRIC_CONTRACT:
                document["results"][key] = 1234.5
            result_file.write_text(json.dumps(document))

            valid = run_script(VALIDATOR, result_file)
            document["results"]["randwrite8_iops"] = None
            result_file.write_text(json.dumps(document))
            invalid = run_script(VALIDATOR, result_file)

        self.assertEqual(valid.returncode, 0, valid.stderr)
        self.assertEqual(invalid.returncode, 1)
        self.assertIn(
            "document.results.randwrite8_iops: null is not allowed",
            invalid.stderr,
        )

    def test_missing_metric_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            result_file = Path(tmp) / "result.json"
            document = json.loads(
                (FIXTURE_RUNS / "101" / "result-btrfs-raid1.json").read_text()
            )
            del document["results"]["sparse_grow_bytes"]
            result_file.write_text(json.dumps(document))

            result = run_script(VALIDATOR, result_file)

        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "document.results: missing metrics: sparse_grow_bytes",
            result.stderr,
        )

    def test_benchmark_validates_result_before_reporting_success(self):
        source = RUN_BENCH.read_text()

        write_result = source.index('> "$RESULT_FILE"')
        finalize_call = source.index("  finalize_result", write_result)
        finalize_function = source.index("finalize_result()")
        validate_result = source.index(
            'python3 "$SCRIPT_DIR/validate-result.py" "$RESULT_FILE"',
            finalize_function,
        )
        report_success = source.index('log "done: $RESULT_FILE"', finalize_function)

        self.assertLess(write_result, finalize_call)
        self.assertLess(validate_result, report_success)

    def test_three_copy_extends_result_before_finalization(self):
        benchmark = RUN_BENCH.read_text()
        runner = (ROOT / "scripts" / "run-sas-hdd-three-copy.sh").read_text()
        library = (ROOT / "scripts" / "lib" / "sas-hdd-three-copy.sh").read_text()

        self.assertIn("BENCH_DEFER_RESULT_FINALIZATION=0", benchmark)
        self.assertIn("if (( ! BENCH_DEFER_RESULT_FINALIZATION )); then", benchmark)
        deferred_write = runner.index(
            "BENCH_DEFER_RESULT_FINALIZATION=1 write_result"
        )
        extend_result = runner.index("three_copy_extend_result", deferred_write)
        add_metrics = library.index(".results += {")
        finalize_result = library.index("finalize_result", add_metrics)

        self.assertLess(deferred_write, extend_result)
        self.assertLess(add_metrics, finalize_result)

    def test_cleanup_failure_makes_successful_benchmark_fail(self):
        source = RUN_BENCH.read_text()

        self.assertIn("if ! teardown_devices && ((status == 0)); then", source)
        self.assertIn("trap cleanup_on_exit EXIT", source)

    def test_cleanup_allows_reused_loop_device_number(self):
        result = run_benchmark_shell(
            r'''
fs_teardown() { :; }
luks_close_all() { :; }
log() { printf 'log:%s\n' "$*"; }
attached='/dev/loop1 /dev/loop2'
losetup() {
  if [ "$1" = -d ]; then
    case " $attached " in
      *" $2 "*) attached=${attached/"$2"/}; printf 'detached:%s\n' "$2" ;;
      *) return 1 ;;
    esac
  else
    case " $attached " in *" $1 "*) return 0 ;; *) return 1 ;; esac
  fi
}
rm() { printf 'removed:%s\n' "$2"; }
LOOPS_CREATED=1
ALL_LOOPS=(/dev/loop1 /dev/loop1 /dev/loop2)
DISK_DIR=/tmp/fsbench-test
teardown_devices
'''
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout.splitlines(),
            [
                "detached:/dev/loop1",
                "detached:/dev/loop2",
                "removed:/tmp/fsbench-test",
            ],
        )

    def test_benchmark_emits_current_schema_version(self):
        schema_version = json.loads(SCHEMA.read_text())["schema_version"]
        match = re.search(r"'\(\{schema_version: (\d+),", RUN_BENCH.read_text())

        self.assertIsNotNone(match)
        self.assertEqual(int(match.group(1)), schema_version)

    def test_benchmark_supports_optional_result_provenance_overrides(self):
        source = RUN_BENCH.read_text()
        write_result = source[source.index("write_result() {") :]

        self.assertIn("${BENCH_RESULT_DEVICES:-${BENCH_DEVICES:-loop}}", write_result)
        self.assertIn("${BENCH_RESULT_NDEV:-${#DEVICES[@]}}", write_result)
        self.assertIn(
            "${BENCH_RESULT_DEVICE_SIZE_BYTES:-$(blockdev --getsize64",
            write_result,
        )
        self.assertIn('${BENCH_SCENARIO:-}', write_result)
        self.assertIn('${BENCH_TOPOLOGY:-}', write_result)
        for variable in (
            "BENCH_RESULT_DEVICES",
            "BENCH_RESULT_NDEV",
            "BENCH_RESULT_DEVICE_SIZE_BYTES",
        ):
            self.assertNotIn(variable, source[: source.index("write_result() {")])

    def test_summary_heading_only_includes_scenario_when_present(self):
        fixture = FIXTURE_RUNS / "101" / "result-btrfs-raid1.json"
        default = subprocess.run(
            ["bash", str(SUMMARIZE), str(fixture)],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        with tempfile.TemporaryDirectory() as tmp:
            result_file = Path(tmp) / "result.json"
            document = json.loads(fixture.read_text())
            document["benchmark_scenario"] = "hybrid-isolated"
            result_file.write_text(json.dumps(document))
            scenario = subprocess.run(
                ["bash", str(SUMMARIZE), str(result_file)],
                cwd=ROOT,
                check=False,
                capture_output=True,
                text=True,
            )

        self.assertEqual(default.returncode, 0, default.stderr)
        self.assertEqual(default.stdout.splitlines()[0], "### Filesystem benchmark results")
        self.assertEqual(scenario.returncode, 0, scenario.stderr)
        self.assertEqual(
            scenario.stdout.splitlines()[0],
            "### Filesystem benchmark results — hybrid-isolated",
        )


class MetadataTreeWorkloadTests(unittest.TestCase):
    def test_emits_per_operation_timings(self):
        with tempfile.TemporaryDirectory() as base:
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "workloads" / "metadata-tree.py"),
                 base, "--dirs", "3", "--files-per-dir", "4"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            doc = json.loads(result.stdout)
            self.assertEqual(doc["entries"], 12)
            for key in ("create_ms", "stat_ms", "rename_ms", "xattr_ms", "delete_ms"):
                self.assertIsInstance(doc[key], float, key)
            self.assertFalse(os.path.exists(os.path.join(base, "mdtree")))


class BenchmarkPhaseTests(unittest.TestCase):
    phases = [
        "phase_host_calibration",
        "setup_benchmark_filesystem",
        "phase_sequential_write",
        "phase_random_write",
        "phase_random_read",
        "phase_sequential_read",
        "phase_trivial_latency",
        "phase_source_tree",
        "phase_sparse_files",
        "phase_large_directory",
        "phase_aging",
        "phase_snapshot_reclaim",
        "phase_snapshot_scaling",
        "phase_compression",
        "phase_divergence",
        "phase_extra_workloads",
        "phase_degraded_rebuild",
        "phase_corruption_scrub",
        "phase_enospc",
        "write_result",
    ]

    def test_phases_run_in_destructive_order(self):
        stubs = "\n".join(
            f"{phase}() {{ printf '%s\\n' {phase}; }}" for phase in self.phases
        )

        result = run_benchmark_shell(f"{stubs}\nrun_benchmark_phases")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), self.phases)

    def test_extra_workloads_run_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            on = run_benchmark_shell(r"""
fio() {
  for arg; do
    case $arg in
      *.fio) cat "$arg" >&2 ;;
      --output=*)
        echo '{"jobs":[{"read":{"iops":120},"write":{"iops":90},"sync":{"lat_ns":{"percentile":{"99.000000":2500000}}}}]}' > "${arg#--output=}" ;;
    esac
  done
}
block_io_begin() { :; }
block_io_end() { :; }
log() { :; }
python3() { echo '{"create_ms":1,"stat_ms":2,"rename_ms":3,"xattr_ms":null,"delete_ms":5}'; }
DATA="$2/data"
RESULTS_DIR="$2/results"
mkdir -p "$RESULTS_DIR/raw"
BENCH_ID=test-test
RUNTIME=1
unset BENCH_EXTRA_WORKLOADS
phase_extra_workloads
printf '%s\n' "$EXTRA_WORKLOADS_RAN" "$DB_OLTP_READ_IOPS" "$MON_DB_WAL_SYNC_MS" \
  "$VM_IMAGE_WRITE_IOPS" "$METADATA_TREE_RENAME_MS" "$METADATA_TREE_XATTR_MS"
""", tmp)
        self.assertEqual(on.returncode, 0, on.stderr)
        self.assertEqual(on.stdout.splitlines(), ["true", "120", "2.5", "90", "3", "null"])
        self.assertIn("[oltp]", on.stderr)
        self.assertIn("[wal]", on.stderr)
        self.assertIn("[vm-image]", on.stderr)
        self.assertIn("directory=", on.stderr)
        self.assertNotIn("@DIR@", on.stderr)
        self.assertNotIn("@SIZE@", on.stderr)
        self.assertNotIn("@RUNTIME@", on.stderr)
        self.assertNotIn("--name", on.stderr)

    def test_extra_workloads_are_wired_after_baseline(self):
        source = RUN_BENCH.read_text()
        body = source[
            source.index("run_benchmark_phases() {") : source.index("cleanup_on_exit() {")
        ]
        self.assertIn("phase_extra_workloads", body)
        self.assertLess(
            body.index("run_baseline_phases"), body.index("phase_extra_workloads")
        )
        self.assertLess(
            body.index("phase_extra_workloads"), body.index("phase_degraded_rebuild")
        )

    def test_extra_workloads_skipped_only_by_three_copy(self):
        source = RUN_BENCH.read_text()
        run_body = source[
            source.index("run_benchmark_phases() {") : source.index(
                "cleanup_on_exit() {", source.index("run_benchmark_phases() {")
            )
        ]
        self.assertIn("phase_extra_workloads", run_body)

        three_copy = (ROOT / "scripts" / "run-sas-hdd-three-copy.sh").read_text()
        body = three_copy[
            three_copy.index("three_copy_run_phases() {") : three_copy.index(
                "main() {", three_copy.index("three_copy_run_phases() {")
            )
        ]
        self.assertNotIn("phase_extra_workloads", body)

        for runner in ("run-sas-hdd-hybrid-tier.sh", "run-sas-hdd-hybrid-tier-v2.sh"):
            hybrid = (ROOT / "scripts" / runner).read_text()
            self.assertIn("run_benchmark_phases", hybrid)

    def test_extra_workloads_flag_in_result_when_phase_ran(self):
        source = RUN_BENCH.read_text()
        self.assertIn('--argjson extra_workloads "$EXTRA_WORKLOADS_RAN"', source)
        self.assertIn("(if $extra_workloads then {extra_workloads: true} else {} end)", source)

    def test_metadata_tree_failure_keeps_phase_soft(self):
        stubs = "fio() { :; }\nblock_io_begin() { :; }\nblock_io_end() { :; }\nlog() { printf '%s\\n' \"$*\" >&2; }\njq() { echo '{}'; }\npython3() { return 1; }\nDATA=$(mktemp -d)\nRESULTS_DIR=$(mktemp -d)\nmkdir -p \"$RESULTS_DIR/raw\"\nBENCH_ID=test-test\nRUNTIME=1\n"
        result = run_benchmark_shell(f"{stubs}\nphase_extra_workloads")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("metadata tree workload failed", result.stderr)

    def test_sparse_create_starts_after_shared_sync_barrier(self):
        source = RUN_BENCH.read_text()
        sparse_phase = source[
            source.index("phase_sparse_files() {") : source.index(
                "# --- Phase 3.8", source.index("phase_sparse_files() {")
            )
        ]
        definitions = [
            path
            for path in ROOT.rglob("*.sh")
            if "phase_sparse_files() {" in path.read_text()
        ]

        self.assertLess(
            sparse_phase.index("\nsync\n"),
            sparse_phase.index("t = time.perf_counter()"),
        )
        self.assertEqual(definitions, [RUN_BENCH])

        with tempfile.TemporaryDirectory() as tmp:
            events = Path(tmp) / "events"
            result = run_benchmark_shell(
                r'''
DATA=$2
EVENTS=$3
log() { :; }
sync() { printf 'sync\n' >> "$EVENTS"; }
python3() {
  cat >/dev/null
  [ "$(cat "$EVENTS")" = sync ] || return 42
  printf '%s\n' '{"sparse_create_ms":1,"sparse_create_bytes":0,"sparse_grow_ms":1,"sparse_grow_bytes":0}'
}
jq() { printf '0\n'; }
phase_sparse_files
''',
                tmp,
                events,
            )
            event_text = events.read_text()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(event_text, "sync\n")

    def test_block_io_window_brackets_the_workload(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = r"""
DATA=$2
SEQ_SIZE=2G
log() { :; }
block_io_begin() { printf 'begin\n' >> "$DATA/events"; }
block_io_end() {
  printf 'end %s\n' "$1" >> "$DATA/events"
  BLOCK_IO_READ_BYTES=0
  BLOCK_IO_WRITE_BYTES=4096
}
fio_json() {
  printf 'fio\n' >> "$DATA/events"
  printf '%s\n' '{"jobs":[{"write":{"bw_bytes":1048576,"io_bytes":2048}}]}' \
    > "$DATA/fio.json"
  printf '%s\n' "$DATA/fio.json"
}
phase_sequential_write
printf '%s\n' "$SEQWRITE_WRITE_AMP"
"""
            result = run_benchmark_shell(source, tmp)
            events = (Path(tmp) / "events").read_text().splitlines()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "2")
        self.assertEqual(events, ["begin", "fio", "end seqwrite"])

    def test_degraded_write_failure_captures_before_and_after_diagnostics(self):
        with tempfile.TemporaryDirectory() as tmp:
            events = Path(tmp) / "events"
            result = run_benchmark_shell(
                r'''
SPARE_DEV=/dev/spare
DATA=/mnt/data
RUNTIME=30
READ_SIZE=2G
EVENTS=$2
log() { :; }
fs_degrade() { :; }
fs_degraded_diagnostics() { printf 'diagnostics:%s\n' "$1" >> "$EVENTS"; }
fio_json() { printf 'fio:%s\n' "$1" >> "$EVENTS"; return 5; }
fs_drop_caches() { :; }
fs_rebuild() { :; }
set +e
phase_degraded_rebuild
status=$?
set -e
printf '%s\n' "$status"
''',
                events,
            )

            event_text = events.read_text().splitlines()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "1")
        self.assertEqual(
            event_text,
            [
                "diagnostics:before",
                "fio:degraded-randwrite",
                "diagnostics:after",
            ],
        )

    def test_degraded_write_passes_backend_fio_arguments(self):
        with tempfile.TemporaryDirectory() as tmp:
            events = Path(tmp) / "events"
            result = run_benchmark_shell(
                r'''
SPARE_DEV=/dev/spare
DATA=/mnt/data
RUNTIME=30
READ_SIZE=2G
EVENTS=$2
DEGRADED_WRITE_FIO_ARGS=(--fallocate=none)
log() { :; }
fs_degrade() { :; }
fs_degraded_diagnostics() { :; }
fio_json() {
  printf '%s\n' "$*" >> "$EVENTS"
  if [ "$1" = degraded-randwrite ]; then
    printf '{"jobs":[{"write":{"iops":123}}]}\n' > "$EVENTS-write.json"
    printf '%s\n' "$EVENTS-write.json"
  else
    printf '{"jobs":[{"read":{"iops":456}}]}\n' > "$EVENTS-read.json"
    printf '%s\n' "$EVENTS-read.json"
  fi
}
fs_drop_caches() { :; }
fs_rebuild() { return 1; }
phase_degraded_rebuild
''',
                events,
            )

            event_text = events.read_text().splitlines()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--fdatasync=16 --fallocate=none", event_text[0])
        self.assertNotIn("--fallocate=none", event_text[1])

    def test_btrfs_raid6_scopes_degraded_write_workaround(self):
        result = run_benchmark_shell(
            r'''
configure_benchmark btrfs raid6
printf 'raid6:%s\n' "${DEGRADED_WRITE_FIO_ARGS[*]}"
configure_benchmark btrfs raid1
printf 'raid1:%s\n' "${DEGRADED_WRITE_FIO_ARGS[*]}"
'''
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout.splitlines(),
            ["raid6:--fallocate=none", "raid1:"],
        )

    def test_btrfs_raid6_degraded_diagnostics_capture_required_evidence(self):
        backend = (ROOT / "scripts" / "fs" / "btrfs.sh").read_text()

        self.assertIn('"$prefix-btrfs.txt"', backend)
        self.assertIn('"$prefix-dmesg.txt"', backend)
        self.assertIn('findmnt "$MNT"', backend)
        self.assertIn('btrfs filesystem show "$MNT"', backend)
        self.assertIn('btrfs filesystem usage -T "$MNT"', backend)
        self.assertIn('btrfs device stats "$MNT"', backend)
        self.assertIn("dmesg --time-format iso --color=never", backend)

    def test_block_io_window_opens_after_a_sync_barrier(self):
        result = run_benchmark_shell(
            r"""
BLOCK_IO_ROOTS=(/dev/fake)
sync() { printf 'sync\n' >&2; }
python3() { printf 'python3 %s\n' "${*:2}" >&2; printf '{}\n'; }
block_io_begin
"""
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stderr.splitlines(),
            ["sync", "python3 --timeout 3600 /dev/fake", "python3 snapshot /dev/fake"]
        )

    def test_block_io_ratio_rejects_zero_denominator(self):
        result = run_benchmark_shell("block_io_ratio 4096 0\n")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("positive denominator", result.stderr)

    def test_sequential_write_phase_can_run_with_stubs(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = r'''
DATA=$2
SEQ_SIZE=2G
log() { :; }
block_io_begin() { :; }
block_io_end() { BLOCK_IO_READ_BYTES=0; BLOCK_IO_WRITE_BYTES=0; }
block_io_ratio() { printf '1\n'; }
fio_json() {
  printf '%s\n' "$*" > "$DATA/fio-call"
  printf '%s\n' "$DATA/fio.json"
}
jq() { printf '321.5\n'; }
phase_sequential_write
printf '%s\n' "$SEQWRITE_MBPS"
'''
            result = run_benchmark_shell(source, tmp)
            fio_call = (Path(tmp) / "fio-call").read_text().strip()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "321.5")
        self.assertEqual(
            fio_call,
            f"seqwrite --directory={tmp} --rw=write --bs=1M "
            "--size=2G --end_fsync=1",
        )

    def test_hosted_random_write_does_not_run_hardware_scaling(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = r'''
DATA=$2
RUNTIME=30
BENCH_DEVICES=
log() { :; }
block_io_begin() { :; }
block_io_end() { BLOCK_IO_READ_BYTES=0; BLOCK_IO_WRITE_BYTES=0; }
block_io_ratio() { printf '1\n'; }
fio_json() {
  printf '%s\n' "$*" >> "$DATA/fio-calls"
  printf '%s\n' "$DATA/fio.json"
}
jq() { printf '123.5\n'; }
phase_random_write
printf '%s %s %s %s %s\n' \
  "$RANDWRITE8_IOPS" "$RANDWRITE16_IOPS" \
  "$RANDWRITE4_SHARDED_IOPS" "$RANDWRITE8_SHARDED_IOPS" \
  "$RANDWRITE16_SHARDED_IOPS"
'''
            result = run_benchmark_shell(source, tmp)
            calls = (Path(tmp) / "fio-calls").read_text().splitlines()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "null null null null null")
        self.assertEqual(len(calls), 2)
        self.assertFalse(any("--numjobs=8" in call for call in calls))
        self.assertFalse(any("--numjobs=16" in call for call in calls))

    def test_hardware_random_write_runs_8_and_16_workers(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = r'''
DATA=$2
RUNTIME=30
BENCH_DEVICES=/dev/fake
BENCH_HARDWARE_RANDOM_SCALING=1
log() { :; }
block_io_begin() { :; }
block_io_end() { BLOCK_IO_READ_BYTES=0; BLOCK_IO_WRITE_BYTES=0; }
block_io_ratio() { printf '1\n'; }
rm() { printf 'rm\n' >> "$DATA/events"; }
sync() { printf 'sync\n' >> "$DATA/events"; }
fio_json() {
  printf '%s\n' "$1" >> "$DATA/events"
  printf '%s\n' "$*" >> "$DATA/fio-calls"
  printf '%s\n' "$DATA/fio.json"
}
jq() { printf '123.5\n'; }
phase_random_write
printf '%s %s %s %s %s\n' \
  "$RANDWRITE8_IOPS" "$RANDWRITE16_IOPS" \
  "$RANDWRITE4_SHARDED_IOPS" "$RANDWRITE8_SHARDED_IOPS" \
  "$RANDWRITE16_SHARDED_IOPS"
'''
            result = run_benchmark_shell(source, tmp)
            calls = (Path(tmp) / "fio-calls").read_text().splitlines()
            events = (Path(tmp) / "events").read_text().splitlines()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "123.5 123.5 123.5 123.5 123.5")
        self.assertEqual(len(calls), 7)
        self.assertTrue(any("--size=128M" in call and "--numjobs=8" in call for call in calls))
        self.assertTrue(any("--size=64M" in call and "--numjobs=16" in call for call in calls))
        sharded = [call for call in calls if call.startswith("randwrite-sharded")]
        self.assertEqual(len(sharded), 3)
        expected = {
            "randwrite-sharded4": ("--size=256M", "--numjobs=4"),
            "randwrite-sharded8": ("--size=128M", "--numjobs=8"),
            "randwrite-sharded16": ("--size=64M", "--numjobs=16"),
        }
        for call in sharded:
            size, jobs = expected[call.split()[0]]
            self.assertIn(size, call)
            self.assertIn(jobs, call)
            self.assertIn("--nrfiles=1", call)
            self.assertIn("--thread=0", call)
            self.assertIn("--create_serialize=0", call)
            self.assertIn("--filename_format=$jobname.$jobnum.$filenum", call)
            self.assertIn("--group_reporting", call)
        self.assertEqual(
            events,
            [
                "randwrite", "rm", "randwrite-par", "rm",
                "randwrite-par8", "rm", "randwrite-par16", "rm", "sync",
                "randwrite-sharded4", "rm", "sync",
                "randwrite-sharded8", "rm", "sync",
                "randwrite-sharded16", "rm", "sync",
            ],
        )

    def test_hardware_random_read_runs_8_and_16_workers_cold(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = r'''
DATA=$2
READ_SIZE=2G
RUNTIME=30
BENCH_DEVICES=/dev/fake
BENCH_HARDWARE_RANDOM_SCALING=1
cache_drops=0
log() { :; }
block_io_begin() { :; }
block_io_end() { BLOCK_IO_READ_BYTES=0; BLOCK_IO_WRITE_BYTES=0; }
block_io_ratio() { printf '1\n'; }
fio() { :; }
fs_drop_caches() { cache_drops=$((cache_drops + 1)); }
fio_json() {
  printf '%s\n' "$*" >> "$DATA/fio-calls"
  printf '%s\n' "$DATA/fio.json"
}
jq() { printf '456.5\n'; }
phase_random_read
printf '%s %s %s\n' "$RANDREAD8_IOPS" "$RANDREAD16_IOPS" "$cache_drops"
'''
            result = run_benchmark_shell(source, tmp)
            calls = (Path(tmp) / "fio-calls").read_text().splitlines()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "456.5 456.5 4")
        self.assertEqual(len(calls), 4)
        self.assertTrue(any("--io_size=64M" in call and "--numjobs=8" in call for call in calls))
        self.assertTrue(any("--io_size=32M" in call and "--numjobs=16" in call for call in calls))

    def test_skipped_degraded_phase_resets_optional_metrics(self):
        source = r'''
FS=ext4
LAYOUT=single
SPARE_DEV=
DEG_WRITE_IOPS=1
DEG_READ_IOPS=2
REBUILD_S=3
log() { :; }
phase_degraded_rebuild
printf '%s %s %s\n' "$DEG_WRITE_IOPS" "$DEG_READ_IOPS" "$REBUILD_S"
'''

        result = run_benchmark_shell(source)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "null null null")

    def test_large_directory_phase_runs_with_tiny_file_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = r'''
DATA=$2
LARGEDIR_FILES=3
cache_drops=0
log() { :; }
block_io_begin() { :; }
block_io_end() { BLOCK_IO_READ_BYTES=0; BLOCK_IO_WRITE_BYTES=0; }
block_io_ratio() { printf '1\n'; }
sync() { :; }
now_ms() { printf '1\n'; }
fs_drop_caches() { cache_drops=$((cache_drops + 1)); }
jq() {
  python3 -c 'import sys; values=sorted(map(int, sys.stdin)); print(values[len(values)//2])'
}
phase_large_directory
directory_left=0
[ ! -e "$DATA/large-dir" ] || directory_left=1
printf '%s %s %s %s %s %s %s\n' \
  "$LARGEDIR_CREATE_MS" "$LARGEDIR_READDIR_COLD_MS" \
  "$LARGEDIR_STAT_COLD_MS" "$LARGEDIR_STAT_WARM_MS" \
  "$LARGEDIR_DELETE_MS" "$cache_drops" "$directory_left"
'''

            result = run_benchmark_shell(source, tmp)

        self.assertEqual(result.returncode, 0, result.stderr)
        values = [int(value) for value in result.stdout.split()]
        self.assertEqual(len(values), 7)
        self.assertTrue(all(value >= 0 for value in values[:5]))
        self.assertEqual(values[5:], [2, 0])


class BackendConfigurationTests(unittest.TestCase):
    def test_io_barrier_per_backend(self):
        cases = (
            (
                "zfs",
                "single",
                ["sync", "zpool sync fsbench", "zpool wait -t free fsbench", "zpool sync fsbench"],
            ),
            ("xfs", "single", ["sync", "fsfreeze -f /mnt/x", "fsfreeze -u /mnt/x"]),
            (
                "xfs",
                "zvol",
                [
                    "sync",
                    "fsfreeze -f /mnt/x",
                    "fsfreeze -u /mnt/x",
                    "zpool sync fsbench",
                    "zpool wait -t free fsbench",
                    "zpool sync fsbench",
                ],
            ),
            ("ext4", "single", ["sync", "fsfreeze -f /mnt/x", "fsfreeze -u /mnt/x"]),
            ("btrfs", "raid1", ["sync", "btrfs subvolume sync /mnt/x", "sync"]),
        )
        for fs, layout, expected in cases:
            with self.subTest(fs=fs, layout=layout):
                result = run_benchmark_shell(
                    r"""
source "$SCRIPT_DIR/fs/$2.sh"
LAYOUT=$3
MNT=/mnt/x
sync() { printf 'sync\n'; }
zpool() { printf 'zpool %s\n' "$*"; }
fsfreeze() { printf 'fsfreeze %s\n' "$*"; }
btrfs() { printf 'btrfs %s\n' "$*" >&3; }
exec 3>&1
fs_io_barrier
""",
                    fs,
                    layout,
                )

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.splitlines(), expected)

    def test_bcachefs_io_barrier_deletes_dead_snapshots_then_flushes_journal(self):
        with tempfile.TemporaryDirectory() as tmp:
            fsdir = Path(tmp) / "fs"
            (fsdir / "internal").mkdir(parents=True)
            delete = fsdir / "internal" / "trigger_delete_dead_snapshots"
            flush = fsdir / "internal" / "trigger_journal_flush"
            delete.write_text("")
            flush.write_text("")
            result = run_benchmark_shell(
                r"""
source "$SCRIPT_DIR/fs/bcachefs.sh"
DEVICES=(/dev/disk/by-partlabel/member0)
sync() { printf 'sync\n'; }
readlink() {
  case "$2" in
    /dev/*) printf '/dev/sdb3\n' ;;
    /sys/class/block/sdb3/bcachefs/..) printf '%s\n' "$FAKE_FS" ;;
    *) return 1 ;;
  esac
}
FAKE_FS=$2
fs_io_barrier
""",
                fsdir,
            )
            written = (delete.read_text(), flush.read_text())

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "sync\n")
        self.assertEqual(written, ("1\n", "1\n"))

    def test_zfs_enables_block_cloning_for_new_pools(self):
        source = ZFS_BACKEND.read_text()

        self.assertIn("FS_REFLINK=1", source)

    def test_xfs_zvol_does_not_reserve_space_needed_by_snapshots(self):
        source = XFS_BACKEND.read_text()

        self.assertIn("-o refreservation=none", source)
        self.assertIn("zvol_resolve_device", source)
        self.assertIn('name=$(zvol_id "$candidate"', source)

    def test_ext4_initializes_inode_tables_at_mkfs(self):
        source = EXT4_BACKEND.read_text()

        self.assertIn("-E lazy_itable_init=0,lazy_journal_init=0", source)

    def test_bcachefs_ec_evacuation_is_bounded_and_diagnostic(self):
        backend = BCACHEFS_BACKEND.read_text()
        debug = BCACHEFS_DEBUG.read_text()

        self.assertIn("bcachefs_evacuate_with_diagnostics", backend)
        self.assertIn('die "bcachefs EC evacuation failed or timed out"', backend)
        for evidence in (
            "bcachefs reconcile status",
            "internal/moving_ctxts",
            "internal/new_stripes",
            "options/ec_stripe_buf_limit",
            "options/move_bytes_in_flight",
            "/proc/sysrq-trigger",
            "dmesg --color=never",
        ):
            self.assertIn(evidence, debug)

    def test_standalone_bcachefs_ec_reproducer_matches_failure_path(self):
        reproducer = BCACHEFS_REPRO.read_text()
        workflow = BCACHEFS_REPRO_WORKFLOW.read_text()

        for command in (
            "bcachefs format -f --erasure_code --replicas=3",
            "bcachefs device offline --force",
            "bcachefs device add",
            "bcachefs_evacuate_with_diagnostics",
        ):
            self.assertIn(command, reproducer)
        self.assertIn("workflow_dispatch", workflow)
        self.assertIn("if: always()", workflow)

    def test_btrfs_raid6_reproducer_isolates_degraded_write_variables(self):
        reproducer = BTRFS_RAID6_REPRO.read_text()
        workflow = BTRFS_RAID6_REPRO_WORKFLOW.read_text()

        for command in (
            "modprobe btrfs",
            'mkfs.btrfs -f -d raid6 -m raid1c3',
            'mount -t btrfs -o degraded,noatime',
            'losetup "$MISSING_DEV"',
            'grep -q MISSING',
            '--randrepeat=1',
            '--fdatasync=16',
            '--fallocate=none',
            'os.fdatasync(fd)',
            'filefrag -v "$TEST_FILE"',
            'btrfs device stats "$MNT"',
            'dmesg --time-format iso --color=never',
        ):
            self.assertIn(command, reproducer)
        for variable in (
            "PRELOAD_SIZE",
            "FALLOCATE_MODE",
            "SYNC_MODE",
            "MISSING_INDEX",
        ):
            self.assertIn(variable, reproducer)
            self.assertIn(variable, workflow)
        self.assertIn("workflow_dispatch", workflow)
        self.assertIn("fail-fast: false", workflow)
        self.assertIn("fresh-default-fdatasync-devid2", workflow)
        self.assertIn("preloaded-none-fdatasync-devid2", workflow)
        self.assertIn("preloaded-default-no-sync-devid2", workflow)
        self.assertIn("preloaded-default-fdatasync-devid4", workflow)
        self.assertIn("if: always()", workflow)

    def test_hardware_workflow_requires_managed_runner(self):
        workflow = HARDWARE_BENCH_WORKFLOW.read_text()

        self.assertIn("runs-on: [self-hosted, linux, x64, fs-benchmark]", workflow)
        self.assertIn("modern-fs-benchmark-run", workflow)
        self.assertIn("managed benchmark wrapper is not installed", workflow)
        self.assertIn("--capabilities", workflow)
        self.assertIn("hardware-random-scaling-v2", workflow)
        self.assertIn("$GITHUB_RUN_ID", workflow)
        self.assertIn("/var/lib/modern-fs-benchmark/results/", workflow)
        self.assertNotIn("scripts/install-deps.sh", workflow)
        self.assertIn("ENABLE_HARDWARE_BENCHMARKS", workflow)
        self.assertIn("max-parallel: 1", workflow)
        for key, _label, _unit, _better in HARDWARE_METRIC_CONTRACT:
            self.assertIn(key, workflow)

    def test_sas_hdd_workflow_is_profile_isolated(self):
        workflow = SAS_HDD_BENCH_WORKFLOW.read_text()

        self.assertIn(
            "runs-on: [self-hosted, linux, x64, fs-benchmark-sas-hdd]",
            workflow,
        )
        self.assertNotIn(
            "runs-on: [self-hosted, linux, x64, fs-benchmark]", workflow
        )
        self.assertIn("ENABLE_SAS_HDD_BENCHMARKS", workflow)
        self.assertIn("hardware-profile:sas-hdd", workflow)
        self.assertIn('--revision "${{ github.sha }}"', workflow)
        self.assertIn('.benchmark_revision == $expected_revision', workflow)
        self.assertIn("results-real-hw-sas-hdd", workflow)
        self.assertIn('startswith("/dev/disk/by-id/")', workflow)
        self.assertIn("timeout-minutes: 180", workflow)

    def test_sas_hdd_runners_wait_for_cancelled_benchmark_cleanup(self):
        for path in (
            MANAGED_HARDWARE_RUNNER,
            ROOT / "scripts" / "managed-sas-hdd-hybrid-tier-runner.sh",
            ROOT / "scripts" / "managed-sas-hdd-three-copy-runner.sh",
        ):
            runner = path.read_text()
            self.assertIn("flock -w 3600 9", runner)
            self.assertIn(
                "timed out waiting for another filesystem benchmark to finish",
                runner,
            )

    def test_sas_hdd_provisioning_and_launcher_enforce_safety_boundary(self):
        provisioner = (ROOT / "contrib" / "sas-hdd" / "provision-storage.sh").read_text()
        launcher = (ROOT / "contrib" / "sas-hdd" / "modern-fs-benchmark-run").read_text()
        deployer_path = ROOT / "contrib" / "sas-hdd" / "deploy-runner.sh"
        deployer = deployer_path.read_text()

        self.assertIn("FORBIDDEN_OS_DISK=/dev/sda", provisioner)
        self.assertIn("lsblk -snrpo NAME", provisioner)
        self.assertIn('/sys/class/block/$node/holders/*', provisioner)
        self.assertIn("swapon --show=NAME", provisioner)
        self.assertIn("zpool status -LP", provisioner)
        self.assertIn("partprobe", provisioner)
        self.assertIn("--check", provisioner)
        self.assertLess(
            provisioner.index("if (( check_only ))"),
            provisioner.index("wipefs --all"),
        )
        self.assertIn('wipefs --all --force "${device}-part1"', provisioner)
        self.assertIn("! -user root -o -perm /022", launcher)
        self.assertIn("-type l", launcher)
        self.assertIn("installed_revision", launcher)
        self.assertIn("MANAGED_DEVICE_SIZE_BYTES=17179869184", launcher)

        self.assertIn("git -C \"$repo_root\" fetch origin main", deployer)
        self.assertIn("git -C \"$repo_root\" archive \"$revision\"", deployer)
        self.assertIn("runner_service stop", deployer)
        self.assertIn("runner_service start", deployer)
        self.assertIn("deployment failed; restoring", deployer)
        for installed_launcher in (
            "modern-fs-benchmark-run",
            "modern-fs-benchmark-hybrid-tier-run",
            "modern-fs-benchmark-hybrid-tier-v2-run",
            "modern-fs-benchmark-three-copy-run",
        ):
            self.assertIn(installed_launcher, deployer)
        syntax = subprocess.run(
            ["bash", "-n", str(deployer_path)],
            text=True,
            capture_output=True,
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)

        refused = subprocess.run(
            [str(ROOT / "contrib" / "sas-hdd" / "provision-storage.sh")],
            text=True,
            capture_output=True,
            env={**os.environ, "CONFIRM_DESTROY_SAS_HDD": "wrong"},
        )
        self.assertEqual(refused.returncode, 2)
        self.assertIn("refusing", refused.stderr)

    def test_hybrid_tier_workflow_is_scenario_isolated(self):
        workflow = HYBRID_TIER_WORKFLOW.read_text()
        baseline = SAS_HDD_BENCH_WORKFLOW.read_text()
        pages = PAGES_WORKFLOW.read_text()

        self.assertIn("group: fs-bench-sas-hdd-storage", workflow)
        self.assertIn("group: fs-bench-sas-hdd-storage", baseline)
        self.assertIn("benchmark-scenario:hybrid-tier-v1", workflow)
        self.assertIn("results-real-hw-sas-hdd-hybrid-tier-v1", workflow)
        self.assertIn("needs.bench.result == 'success'", workflow)
        self.assertIn("hybrid-cleanup-btrfs-complete", workflow)
        self.assertIn("hybrid-cleanup-zfs-complete", workflow)
        self.assertIn("hybrid-cleanup-bcachefs-complete", workflow)
        self.assertIn('.fs == "btrfs" and .ndev == 12', workflow)
        self.assertIn('.fs == "zfs" and .ndev == 11', workflow)
        self.assertIn('.fs == "bcachefs" and .ndev == 11', workflow)
        self.assertIn("expected_btrfs_devices", workflow)
        self.assertIn("expected_tier_devices", workflow)
        self.assertIn(".devices == $expected_btrfs_devices", workflow)
        self.assertIn(".devices == $expected_tier_devices", workflow)
        self.assertIn("site/sas-hdd/hybrid-tier/index.html", pages)
        self.assertIn("--expected-benchmark-scenario hybrid-tier-v1", pages)
        self.assertNotIn("results-data", workflow)

        configurations = re.findall(
            r"^\s+- fs: (\S+)\n\s+layout: (\S+)", workflow, re.MULTILINE
        )
        self.assertEqual(
            configurations,
            [
                ("btrfs", "hybrid-dmcache"),
                ("zfs", "hybrid-special-l2arc"),
                ("bcachefs", "hybrid-native"),
            ],
        )

    def test_hybrid_tier_runner_installs_cleanup_before_mutation(self):
        runner = (ROOT / "scripts" / "run-sas-hdd-hybrid-tier.sh").read_text()
        topology = (ROOT / "scripts" / "lib" / "sas-hdd-hybrid-tier.sh").read_text()
        managed = (
            ROOT / "scripts" / "managed-sas-hdd-hybrid-tier-runner.sh"
        ).read_text()
        launcher = (
            ROOT / "contrib" / "sas-hdd" / "modern-fs-benchmark-hybrid-tier-run"
        ).read_text()

        self.assertLess(runner.index("trap hybrid_on_exit"), runner.index("hybrid_prepare"))
        self.assertIn("HDD RAID10 + mirrored dm-cache writeback", topology)
        self.assertIn("special mirror", topology)
        self.assertIn("--foreground_target=hot", topology)
        self.assertIn("--background_target=hdd", topology)
        self.assertIn("--promote_target=readcache", topology)
        self.assertIn("--metadata_target=hot", topology)
        self.assertIn("--durability=0", topology)
        self.assertIn("hybrid_assert_zpool_owned", topology)
        self.assertIn("hybrid_assert_no_imported_zpool_members", topology)
        self.assertIn("hybrid_assert_vg_owned", topology)
        self.assertIn("hybrid_assert_md_owned", topology)
        self.assertIn('findmnt -rn -o TARGET,SOURCE,FSTYPE', topology)
        self.assertIn('"$MNT" | "$MNT"/*', topology)
        self.assertIn("retains a block-device holder after cleanup", topology)
        self.assertIn('dmsetup remove --retry "$dm_name"', topology)
        self.assertIn('"$HYBRID_VG"-*', topology)
        self.assertIn("has non-scenario holder", topology)
        self.assertLess(
            topology.index("udevadm settle || failed=1"),
            topology.index('dmsetup remove --retry "$dm_name"'),
        )
        self.assertIn('mkfs.btrfs -f -d single -m single', topology)
        self.assertIn("BENCH_RESULT_NDEV=12", topology)
        self.assertIn("BENCH_RESULT_NDEV=11", topology)
        self.assertIn("cachefile=none", topology)
        self.assertIn('bcachefs fs usage -a -h "$MNT"', topology)
        self.assertIn('bcachefs show-super "${DEVICES[0]}"', topology)
        workflow = HYBRID_TIER_WORKFLOW.read_text()
        self.assertIn("verify-bcachefs-tier-placement.py", workflow)
        self.assertIn("prefix=incoming/raw/bcachefs-hybrid-native-hybrid", workflow)
        self.assertIn("cp incoming/raw/*.txt", workflow)
        self.assertIn("BENCH_RESULT_DEVICE_SIZE_BYTES=omit", topology)
        self.assertLess(
            topology.index("\n  hybrid_assert_no_imported_zpool_members\n"),
            topology.index('wipefs --all --force "$device"'),
        )
        self.assertIn("benchmark-scenario:$MANAGED_BENCHMARK_SCENARIO", managed)
        self.assertIn("/run/lock/modern-fs-benchmark.lock", managed)
        self.assertIn("/usr/bin/env -i", launcher)
        self.assertNotIn("$GITHUB", launcher)

    def test_hybrid_tier_v2_is_independent_and_comparable(self):
        workflow = HYBRID_TIER_V2_WORKFLOW.read_text()
        v1_workflow = HYBRID_TIER_WORKFLOW.read_text()
        runner = (ROOT / "scripts" / "run-sas-hdd-hybrid-tier-v2.sh").read_text()
        v1_runner = (ROOT / "scripts" / "run-sas-hdd-hybrid-tier.sh").read_text()
        topology = (
            ROOT / "scripts" / "lib" / "sas-hdd-hybrid-tier-v2.sh"
        ).read_text()
        shared_topology = (
            ROOT / "scripts" / "lib" / "sas-hdd-hybrid-tier.sh"
        ).read_text()
        managed = (
            ROOT / "scripts" / "managed-sas-hdd-hybrid-tier-runner.sh"
        ).read_text()
        launcher = (
            ROOT
            / "contrib"
            / "sas-hdd"
            / "modern-fs-benchmark-hybrid-tier-v2-run"
        ).read_text()
        pages = PAGES_WORKFLOW.read_text()

        self.assertIn("group: fs-bench-sas-hdd-storage", workflow)
        self.assertIn("benchmark-scenario:hybrid-tier-v2", workflow)
        self.assertIn("results-real-hw-sas-hdd-hybrid-tier-v2", workflow)
        self.assertIn("hybrid-v2-cleanup-btrfs-complete", workflow)
        self.assertIn("hybrid-v2-cleanup-zfs-complete", workflow)
        self.assertIn("hybrid-v2-cleanup-bcachefs-complete", workflow)
        self.assertIn('layout == "hybrid-native-3ssd"', workflow)
        self.assertIn('topology == "native-three-ssd-writeback"', workflow)
        self.assertNotEqual(workflow, v1_workflow)

        configurations = re.findall(
            r"^\s+- fs: (\S+)\n\s+layout: (\S+)", workflow, re.MULTILINE
        )
        self.assertEqual(
            configurations,
            [
                ("btrfs", "hybrid-dmcache"),
                ("zfs", "hybrid-special-l2arc"),
                ("bcachefs", "hybrid-native-3ssd"),
            ],
        )
        self.assertLess(
            runner.index("trap hybrid_v2_on_exit"),
            runner.index("hybrid_v2_prepare"),
        )
        self.assertIn("source \"$SCRIPT_DIR/lib/sas-hdd-hybrid-tier.sh\"", topology)
        self.assertIn("--foreground_target=hot", topology)
        self.assertIn("--promote_target=hot", topology)
        self.assertIn("--background_target=hdd", topology)
        self.assertIn("--metadata_target=hot", topology)
        self.assertIn("--label=hot.ssd2", topology)
        self.assertNotIn("--durability=0", topology)
        self.assertIn("promote_whole_extents=0", topology)
        self.assertIn("hybrid_v2_assert_bcachefs_options", topology)
        self.assertIn("bcachefs reconcile status", topology)
        self.assertIn("time_stats/data_promote", topology)
        self.assertIn("hybrid_capture_topology hybrid-v2", topology)
        self.assertIn("hybrid_capture_topology hybrid", v1_runner)
        self.assertIn("local suffix=${1:-hybrid}", shared_topology)
        self.assertIn(
            'local prefix="$RESULTS_DIR/raw/$BENCH_ID-$suffix"', shared_topology
        )
        self.assertIn("Verify bcachefs promotion evidence", workflow)
        self.assertIn("Verify bcachefs tier placement evidence", workflow)
        self.assertIn(
            "prefix=incoming/raw/bcachefs-hybrid-native-3ssd-hybrid-v2", workflow
        )
        self.assertIn("cp incoming/raw/*.txt", workflow)
        self.assertIn("hybrid-tier-topology-v2", managed)
        self.assertIn("MANAGED_BENCHMARK_SCENARIO=hybrid-tier-v2", launcher)
        self.assertIn("/usr/bin/env -i", launcher)
        self.assertNotIn("$GITHUB", launcher)
        self.assertIn("site/sas-hdd/hybrid-tier-v2/index.html", pages)
        self.assertIn("--expected-benchmark-scenario hybrid-tier-v2", pages)

    def test_three_copy_scenario_has_explicit_failure_domain_contract(self):
        workflow = THREE_COPY_WORKFLOW.read_text()
        runner = (ROOT / "scripts" / "run-sas-hdd-three-copy.sh").read_text()
        topology = (ROOT / "scripts" / "lib" / "sas-hdd-three-copy.sh").read_text()
        managed = (
            ROOT / "scripts" / "managed-sas-hdd-three-copy-runner.sh"
        ).read_text()
        launcher = (
            ROOT / "contrib" / "sas-hdd" / "modern-fs-benchmark-three-copy-run"
        ).read_text()
        pages = PAGES_WORKFLOW.read_text()
        zfs = ZFS_BACKEND.read_text()
        bcachefs = BCACHEFS_BACKEND.read_text()
        layered = (ROOT / "scripts" / "lib" / "layered.sh").read_text()

        configurations = re.findall(
            r"^\s+- fs: (\S+)\n\s+layout: (\S+)", workflow, re.MULTILINE
        )
        self.assertEqual(
            configurations,
            [
                ("ext4", "md-raid1"),
                ("xfs", "md-raid1"),
                ("btrfs", "raid1c3"),
                ("zfs", "mirror3"),
                ("bcachefs", "replicas3"),
                ("btrfs", "raid1"),
            ],
        )
        self.assertIn("group: fs-bench-sas-hdd-storage", workflow)
        self.assertIn("benchmark-scenario:three-copy-v1", workflow)
        self.assertIn("failure-domain-dm-error-v1", workflow)
        self.assertIn("results-real-hw-sas-hdd-three-copy-v1", workflow)
        self.assertIn("needs.bench.result == 'success'", workflow)
        self.assertIn("ENABLE_SAS_HDD_THREE_COPY_BENCHMARKS", workflow)
        self.assertIn(
            '(.results.post_double_scrub_ok | type) == "boolean"', workflow
        )
        self.assertIn("THREE_COPY_BCACHEFS_RECONCILE_TIMEOUT=600", topology)
        self.assertIn("THREE_COPY_BCACHEFS_DIAGNOSTICS", topology)
        self.assertIn("timeout --signal=TERM --kill-after=10s", topology)
        self.assertIn("three_copy_capture_bcachefs_reconcile_diagnostics", topology)
        diagnostics = (
            ROOT / "scripts" / "capture-bcachefs-reconcile-diagnostics.sh"
        ).read_text()
        self.assertIn("/proc/sysrq-trigger", diagnostics)
        self.assertIn("dmesg --time-format iso", diagnostics)
        self.assertIn("journalctl -k", diagnostics)
        self.assertIn("/proc/diskstats", diagnostics)
        self.assertIn("--kill-after=", diagnostics)
        self.assertIn("did not complete one-member recovery", topology)
        self.assertIn("did not complete two-member recovery", topology)
        self.assertIn("recovery_status -ne 124", topology)
        self.assertIn("THREE_COPY_BCACHEFS_RECONCILE_TIMED_OUT", topology)
        self.assertIn("three_copy_stop_bcachefs_wait", runner)
        self.assertIn(
            "did not preserve data and I/O through one member loss", topology
        )
        self.assertIn(
            "did not preserve data and I/O through two member losses", topology
        )
        self.assertIn(
            "skipping corruption because one-member recovery did not complete",
            runner,
        )
        self.assertIn(
            'die "$FS/$LAYOUT did not survive and recover from two member losses"',
            topology,
        )
        self.assertIn(
            '.fs == "bcachefs" and .layout == "replicas3"', workflow
        )
        self.assertIn("native-two-copy-three-device-control", workflow)
        self.assertIn("cp incoming/raw/*.txt", workflow)
        self.assertIn("three-copy-bcachefs.txt", workflow)
        self.assertIn("post-double-scrub-counts.txt", workflow)
        self.assertIn("bcachefs_only:", workflow)
        self.assertIn("inputs.bcachefs_only != true", workflow)
        self.assertIn("diagnostic_args+=(--diagnostics)", workflow)
        self.assertIn('status=0', workflow)
        self.assertIn('exit "$status"', workflow)
        self.assertLess(workflow.index('cp -a "$source_dir/."'), workflow.index('exit "$status"'))

        self.assertLess(
            runner.index("trap three_copy_on_exit"),
            runner.index("three_copy_cleanup_stale"),
        )
        self.assertIn("three_copy_phase_single_loss", runner)
        self.assertIn("three_copy_phase_double_loss", runner)
        self.assertIn('dmsetup load "$name" --table "$table"', topology)
        self.assertIn('table="0 $sectors error"', topology)
        self.assertIn(
            '[[ $target == error ]] && suspend_options=(--nolockfs)', topology
        )
        self.assertIn(
            'dmsetup suspend "${suspend_options[@]}" "$name"', topology
        )
        self.assertIn("fsbench-three-copy-v1-$name", topology)
        self.assertIn("three_copy_assert_topology_owned", topology)
        self.assertIn("three_copy_assert_detached", topology)
        self.assertIn("three_copy_rebuild_one", topology)
        self.assertIn("three_copy_rebuild_two", topology)
        self.assertIn("bcachefs device remove", topology)
        self.assertIn('bcachefs reconcile wait "$MNT"', topology)
        self.assertIn('bcachefs reconcile status "$MNT"', topology)
        self.assertIn("three_copy_wipe_owned_mappings", topology)
        self.assertIn("three_copy_assert_mapping_owned", topology)
        self.assertIn("three_copy_assert_topology_mapping", topology)
        self.assertIn("required mapping $name is missing", topology)
        self.assertIn("THREE_COPY_TOPOLOGY_ID", topology)
        self.assertIn("ZFS pool fsbench GUID does not match this run", topology)
        self.assertIn("POST_DOUBLE_SCRUB_OK=true", topology)
        self.assertIn(
            "grep -q 'Error summary:[[:space:]]*no errors found' <<<\"$out\"",
            topology,
        )
        self.assertIn("$FS == btrfs && $LAYOUT == raid1", topology)
        self.assertLess(
            runner.index("three_copy_wipe_owned_mappings"),
            runner.index("three_copy_restore_members"),
        )
        fresh_reset = topology[
            topology.index("three_copy_prepare_fresh_double_loss()") :
            topology.index("three_copy_final_scrub()")
        ]
        self.assertLess(
            fresh_reset.index("three_copy_wipe_owned_mappings"),
            fresh_reset.index("three_copy_restore_members"),
        )

        self.assertIn("mirror3)", zfs)
        self.assertIn('vdevs=(mirror "${DEVICES[@]}")', zfs)
        self.assertIn('= replicas3 ]', bcachefs)
        self.assertIn('--replicas=3 "${DEVICES[@]}"', bcachefs)
        self.assertIn("BENCH_MD_INITIAL_SYNC", layered)

        self.assertIn("exactly three member roles are required", managed)
        self.assertIn("exactly two spare roles are required", managed)
        self.assertIn("BENCH_SPARE_DEVICES", managed)
        self.assertIn("BENCH_MD_INITIAL_SYNC=1", managed)
        self.assertIn("diagnostics are supported only for bcachefs/replicas3", managed)
        self.assertIn("THREE_COPY_BCACHEFS_DIAGNOSTICS", managed)
        self.assertIn("MANAGED_BENCHMARK_SCENARIO=three-copy-v1", launcher)
        self.assertIn("/usr/bin/env -i", launcher)
        self.assertNotIn("$GITHUB", launcher)
        self.assertIn("site/sas-hdd/three-copy/index.html", pages)
        self.assertIn("--expected-benchmark-scenario three-copy-v1", pages)
        self.assertIn("shared controller and expander", pages)
        self.assertIn("Build three-copy placeholder", pages)
        self.assertIn("has-results=false", pages)
        self.assertIn("outputs.has-results == 'true'", pages)
        dashboard = (ROOT / "scripts" / "make-dashboard.py").read_text()
        self.assertIn("data intact after one loss", dashboard)
        self.assertIn("final scrub completed", dashboard)

        schema = json.loads(SCHEMA.read_text())
        scenario = schema["scenario_configurations"]["three-copy-v1"]
        self.assertEqual(
            list(scenario), [f"{fs}/{layout}" for fs, layout in configurations]
        )
        self.assertTrue(
            all("failure_domains" in capabilities for capabilities in scenario.values())
        )
        self.assertTrue(
            all(
                "failure_recovery" in capabilities
                for entity, capabilities in scenario.items()
                if entity != "btrfs/raid1"
            )
        )
        self.assertNotIn("failure_recovery", scenario["btrfs/raid1"])
        self.assertEqual(
            {
                metric["key"]
                for metric in schema["metrics"]
                if metric.get("capability") == "failure_domains"
            },
            FAILURE_DOMAIN_METRICS,
        )
        self.assertEqual(
            {
                metric["key"]
                for metric in schema["metrics"]
                if metric.get("capability") == "failure_recovery"
            },
            FAILURE_RECOVERY_METRICS,
        )
        self.assertTrue(
            all(
                metric.get("required_with_capability") is True
                for metric in schema["metrics"]
                if metric["key"] in FAILURE_DOMAIN_METRICS | FAILURE_RECOVERY_METRICS
            )
        )

    def test_bcachefs_reconcile_timeout_is_bounded_and_recorded(self):
        library = ROOT / "scripts" / "lib" / "sas-hdd-three-copy.sh"
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [
                    "bash",
                    "-c",
                    r'''
source "$1"
RESULTS_DIR=$2
BENCH_ID=bcachefs-replicas3
MNT=/mnt/fsbench
mkdir -p "$RESULTS_DIR/raw"
timeout() {
  while [[ $1 == --* ]]; do shift; done
  shift
  if [[ $MODE == wait && $1 == bcachefs && $2 == reconcile && $3 == wait ]]; then
    return 124
  fi
  if [[ $MODE == status && $1 == bcachefs && $2 == reconcile && $3 == status ]]; then
    return 124
  fi
  "$@"
}
bcachefs() {
  [[ $1 == reconcile ]] || return 1
  if [[ $2 == status ]]; then
    printf 'Scan pending: 0\n'
  fi
}
MODE=wait
three_copy_wait_bcachefs_reconcile wait-timeout
printf 'wait_status=%s\n' "$?"
printf 'wait_timed_out=%s\n' "$THREE_COPY_BCACHEFS_RECONCILE_TIMED_OUT"
MODE=status
three_copy_wait_bcachefs_reconcile status-timeout
printf 'status_status=%s\n' "$?"
printf 'status_timed_out=%s\n' "$THREE_COPY_BCACHEFS_RECONCILE_TIMED_OUT"
''',
                    "bash",
                    str(library),
                    tmp,
                ],
                cwd=ROOT,
                check=False,
                capture_output=True,
                text=True,
            )

            wait_outcome = (
                Path(tmp)
                / "raw"
                / "bcachefs-replicas3-wait-timeout-reconcile-outcome.txt"
            ).read_text()
            status = (
                Path(tmp)
                / "raw"
                / "bcachefs-replicas3-wait-timeout-reconcile-status.txt"
            ).read_text()
            status_outcome = (
                Path(tmp)
                / "raw"
                / "bcachefs-replicas3-status-timeout-reconcile-outcome.txt"
            ).read_text()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("wait_status=124", result.stdout)
        self.assertIn("wait_timed_out=1", result.stdout)
        self.assertIn("status_status=124", result.stdout)
        self.assertIn("status_timed_out=0", result.stdout)
        self.assertIn("wait_exit_status=124", wait_outcome)
        self.assertIn("status_exit_status=0", wait_outcome)
        self.assertIn("timeout_seconds=600", wait_outcome)
        self.assertIn("wait_exit_status=0", status_outcome)
        self.assertIn("status_exit_status=124", status_outcome)
        self.assertEqual(status, "Scan pending: 0\n")

    def test_three_copy_publish_filter_only_allows_bcachefs_negative_results(self):
        workflow = THREE_COPY_WORKFLOW.read_text()
        match = re.search(
            r"jq -e -s .*?\n\s+'(all\(\.\[\];.*?\))' \\\n\s+incoming/result-\*\.json",
            workflow,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        result_filter = match.group(1)
        devices = (
            "/dev/disk/by-id/wwn-0x5000c50094426153-part1 "
            "/dev/disk/by-id/wwn-0x5000c5009441febb-part1 "
            "/dev/disk/by-id/wwn-0x5000c50094426003-part1"
        )
        document = {
            "hardware_profile": "sas-hdd",
            "benchmark_scenario": "three-copy-v1",
            "benchmark_revision": "revision",
            "devices": devices,
            "ndev": 3,
            "fs": "bcachefs",
            "layout": "replicas3",
            "topology": "native-three-copy",
            "results": {
                "single_loss_data_intact": True,
                "post_single_rebuild_data_intact": False,
                "degraded_randwrite_iops": 10,
                "degraded_randread_iops": 10,
                "rebuild_s": None,
                "double_loss_mounted": True,
                "double_loss_data_intact": True,
                "double_loss_randwrite_iops": 10,
                "double_loss_randread_iops": 10,
                "double_rebuild_s": None,
                "post_double_rebuild_data_intact": False,
                "post_double_scrub_s": None,
                "post_double_scrub_ok": False,
            },
        }

        def verify(candidate):
            return subprocess.run(
                [
                    "jq",
                    "-e",
                    "-s",
                    "--arg",
                    "expected_revision",
                    "revision",
                    "--arg",
                    "expected_devices",
                    devices,
                    result_filter,
                ],
                input=json.dumps(candidate),
                check=False,
                capture_output=True,
                text=True,
            )

        bcachefs_result = verify(document)
        document.update(
            {"fs": "ext4", "layout": "md-raid1", "topology": "mdraid1-three-copy"}
        )
        ext4_result = verify(document)

        self.assertEqual(bcachefs_result.returncode, 0, bcachefs_result.stderr)
        self.assertNotEqual(ext4_result.returncode, 0)

    def test_three_copy_capability_metrics_are_schema_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            document = json.loads(
                (FIXTURE_RUNS / "101" / "result-btrfs-raid1.json").read_text()
            )
            document.update(
                {
                    "benchmark_scenario": "three-copy-v1",
                    "hardware_profile": "sas-hdd",
                }
            )
            control = tmp / "control.json"
            control.write_text(json.dumps(document))
            missing_domains = run_script(VALIDATOR, control)

            document["results"].update(
                {
                    "single_loss_data_intact": True,
                    "post_single_rebuild_data_intact": True,
                    "double_loss_mounted": False,
                    "double_loss_data_intact": False,
                }
            )
            control.write_text(json.dumps(document))
            valid_control = run_script(VALIDATOR, control)

            document["layout"] = "raid1c3"
            true_three_copy = tmp / "raid1c3.json"
            true_three_copy.write_text(json.dumps(document))
            missing_recovery = run_script(VALIDATOR, true_three_copy)

        self.assertEqual(missing_domains.returncode, 1)
        self.assertIn("single_loss_data_intact", missing_domains.stderr)
        self.assertEqual(valid_control.returncode, 0, valid_control.stderr)
        self.assertEqual(missing_recovery.returncode, 1)
        self.assertIn("post_double_scrub_ok", missing_recovery.stderr)

    def test_three_copy_control_recovery_nulls_are_expected(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "100"
            run_dir.mkdir()
            document = json.loads(
                (FIXTURE_RUNS / "101" / "result-btrfs-raid1.json").read_text()
            )
            document.update(
                {
                    "hardware_profile": "sas-hdd",
                    "benchmark_scenario": "three-copy-v1",
                    "topology": "native-two-copy-three-device-control",
                    "devices": "/dev/disk/by-id/member0 /dev/disk/by-id/member1 /dev/disk/by-id/member2",
                    "ndev": 3,
                }
            )
            document["results"].update(
                {
                    "single_loss_data_intact": True,
                    "post_single_rebuild_data_intact": True,
                    "double_loss_mounted": False,
                    "double_loss_data_intact": False,
                    "double_loss_randwrite_iops": None,
                    "double_loss_randread_iops": None,
                    "double_rebuild_s": None,
                    "post_double_rebuild_data_intact": None,
                    "post_double_scrub_s": None,
                    "post_double_scrub_ok": None,
                }
            )
            (run_dir / "result-btrfs-raid1.json").write_text(json.dumps(document))

            result = run_script(
                AUDIT,
                "--expected-hardware-profile",
                "sas-hdd",
                "--expected-benchmark-scenario",
                "three-copy-v1",
                "--expected-configuration",
                "btrfs/raid1",
                tmp,
            )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("unexpectedly null", result.stdout)

    def test_three_copy_failed_recovery_is_a_hard_anomaly(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "100"
            run_dir.mkdir()
            document = json.loads(
                (FIXTURE_RUNS / "101" / "result-btrfs-raid1.json").read_text()
            )
            document.update(
                {
                    "hardware_profile": "sas-hdd",
                    "benchmark_scenario": "three-copy-v1",
                    "fs": "bcachefs",
                    "layout": "replicas3",
                    "topology": "native-three-copy",
                    "devices": "/dev/member0 /dev/member1 /dev/member2",
                    "ndev": 3,
                }
            )
            document["results"].update(
                {
                    "single_loss_data_intact": True,
                    "post_single_rebuild_data_intact": False,
                    "double_loss_mounted": True,
                    "double_loss_data_intact": True,
                    "double_loss_randwrite_iops": 10,
                    "double_loss_randread_iops": 10,
                    "double_rebuild_s": None,
                    "post_double_rebuild_data_intact": False,
                    "post_double_scrub_s": None,
                    "post_double_scrub_ok": False,
                }
            )
            result_file = run_dir / "result-bcachefs-replicas3.json"
            result_file.write_text(json.dumps(document))

            validation = run_script(VALIDATOR, result_file)

            result = run_script(
                AUDIT,
                "--expected-hardware-profile",
                "sas-hdd",
                "--expected-benchmark-scenario",
                "three-copy-v1",
                "--expected-configuration",
                "bcachefs/replicas3",
                tmp,
            )

        self.assertEqual(validation.returncode, 0, validation.stderr)
        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "bcachefs/replicas3: post_single_rebuild_data_intact is not true",
            result.stdout,
        )
        self.assertIn("bcachefs/replicas3.double_rebuild_s: unexpectedly null", result.stdout)

    def test_bcachefs_tier_placement_evidence_is_verified(self):
        def super_dump(hot_count):
            lines = [
                "  metadata_target: hot",
                "  foreground_target: hot",
                "  background_target: hdd",
                f"  promote_target: {'hot' if hot_count == 3 else 'readcache'}",
            ]
            labels = [
                *(f"hdd.disk{i}" for i in range(8)),
                *(f"hot.ssd{i}" for i in range(hot_count)),
            ]
            if hot_count == 2:
                labels.append("readcache.ssd0")
            for index, label in enumerate(labels):
                hot = label.startswith("hot.")
                model = (
                    "HUSMM1640ASS200"
                    if not label.startswith("hdd.")
                    else "ST6000NM0095"
                )
                lines.extend(
                    [
                        f"Device {index}: /dev/test{index} {model}",
                        f"  Label: {label}",
                        f"  Has data: {'journal,btree' if hot else '(none)'}",
                        f"  Rotational: {0 if model == 'HUSMM1640ASS200' else 1}",
                    ]
                )
            return "\n".join(lines) + "\n"

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            usage = tmp / "usage.txt"
            super_path = tmp / "super.txt"
            usage.write_text(
                "Data type Required/total Durability Devices Usage\n"
                "Btree usage:\n"
                "hdd.disk0 (device 0):\n"
                "hdd.disk1 (device 1):\n"
                "hdd.disk2 (device 2):\n"
                "hdd.disk3 (device 3):\n"
                "hdd.disk4 (device 4):\n"
                "hdd.disk5 (device 5):\n"
                "hdd.disk6 (device 6):\n"
                "hdd.disk7 (device 7):\n"
                "hot.ssd0 (device 8):\n"
                "hot.ssd1 (device 9):\n"
                "hot.ssd2 (device 10):\n"
                "readcache.ssd0 (device 10):\n"
            )

            for hot_count, promote_target in ((2, "readcache"), (3, "hot")):
                super_path.write_text(super_dump(hot_count))
                accepted = run_script(
                    TIER_PLACEMENT_VALIDATOR,
                    "--usage",
                    usage,
                    "--super",
                    super_path,
                    "--expected-hot-count",
                    hot_count,
                    "--expected-promote-target",
                    promote_target,
                )
                self.assertEqual(accepted.returncode, 0, accepted.stderr)

            super_path.write_text(
                super_dump(3).replace(
                    "  Label: hdd.disk0\n  Has data: (none)",
                    "  Label: hdd.disk0\n  Has data: journal,btree",
                )
            )
            rejected = run_script(
                TIER_PLACEMENT_VALIDATOR,
                "--usage",
                usage,
                "--super",
                super_path,
                "--expected-hot-count",
                3,
                "--expected-promote-target",
                "hot",
            )

        self.assertEqual(rejected.returncode, 1)
        self.assertIn("hdd.disk0 contains forbidden allocation types", rejected.stderr)

    def test_hybrid_preflight_rejects_devices_in_foreign_zpool(self):
        topology = ROOT / "scripts" / "lib" / "sas-hdd-hybrid-tier.sh"
        probe = subprocess.run(
            [
                "bash",
                "-c",
                f"""
                source {shlex.quote(str(topology))}
                die() {{ printf '%s\n' "$*" >&2; exit 42; }}
                zpool() {{
                  case "$1" in
                    list) printf 'foreign_pool\n' ;;
                    status) printf '  /dev/null ONLINE\n' ;;
                  esac
                }}
                HYBRID_ALL_DEVICES=(/dev/null)
                hybrid_assert_no_imported_zpool_members
                """,
            ],
            text=True,
            capture_output=True,
        )

        self.assertEqual(probe.returncode, 42, probe.stderr)
        self.assertIn("still owned by imported ZFS pool foreign_pool", probe.stderr)

    def test_hybrid_tier_versions_have_distinct_publication_boundaries(self):
        v1 = HYBRID_TIER_WORKFLOW.read_text()
        v2 = HYBRID_TIER_V2_WORKFLOW.read_text()

        for marker in (
            "fs-bench-real-hw-sas-hdd-hybrid-tier-v2",
            "modern-fs-benchmark-hybrid-tier-v2-run",
            "sas-hdd-hybrid-tier-v2-results-",
            "results-real-hw-sas-hdd-hybrid-tier-v2",
        ):
            self.assertIn(marker, v2)
            self.assertNotIn(marker, v1)

    def test_hybrid_tier_provisioner_has_fixed_roles_and_confirmation(self):
        provisioner_path = (
            ROOT / "contrib" / "sas-hdd" / "provision-hybrid-tier-storage.sh"
        )
        provisioner = provisioner_path.read_text()

        self.assertIn("FORBIDDEN_OS_DISK=/dev/sda", provisioner)
        self.assertIn("HDD_SECTORS=268435456", provisioner)
        self.assertIn("HOT_SECTORS=134217728", provisioner)
        self.assertIn("META_SECTORS=8388608", provisioner)
        self.assertIn("Elements in grown defect list", provisioner)
        self.assertIn("fsbench-hybrid-readcache", provisioner)
        self.assertIn("/run/lock/modern-fs-benchmark.lock", provisioner)
        self.assertLess(
            provisioner.index("if (( check_only ))"),
            provisioner.index('wipefs --all --force "$device"'),
        )

        refused = subprocess.run(
            [str(provisioner_path)],
            text=True,
            capture_output=True,
            env={**os.environ, "CONFIRM_DESTROY_SAS_HDD_HYBRID": "wrong"},
        )
        self.assertEqual(refused.returncode, 2)
        self.assertIn("refusing", refused.stderr)

    def test_hybrid_cleanup_rejects_failed_unmount(self):
        topology = ROOT / "scripts" / "lib" / "sas-hdd-hybrid-tier.sh"
        result = subprocess.run(
            [
                "bash",
                "-c",
                f'''
set -euo pipefail
MNT=/mnt/fsbench-test
source "{topology}"
HYBRID_ALL_DEVICES=()
sync() {{ :; }}
findmnt() {{ printf '/mnt/fsbench-test fsbench_hybrid zfs\n'; }}
umount() {{ return 1; }}
zpool() {{ return 1; }}
vgs() {{ return 1; }}
udevadm() {{ :; }}
if hybrid_cleanup; then
  exit 1
fi
''',
            ],
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_hybrid_cleanup_rejects_foreign_descendant_mount(self):
        topology = ROOT / "scripts" / "lib" / "sas-hdd-hybrid-tier.sh"
        result = subprocess.run(
            [
                "bash",
                "-c",
                f'''
set -euo pipefail
MNT=/mnt/fsbench-test
die() {{ printf 'ERROR: %s\n' "$*" >&2; exit 1; }}
source "{topology}"
findmnt() {{ printf '/mnt/fsbench-test/child /dev/foreign ext4\n'; }}
if (hybrid_assert_mounts_owned); then
  exit 1
fi
''',
            ],
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("foreign ext4 mount", result.stderr)

    def test_hybrid_scenario_capabilities_are_explicit(self):
        schema = json.loads(SCHEMA.read_text())
        self.assertEqual(
            schema["scenario_configurations"]["hybrid-tier-v1"],
            {
                "btrfs/hybrid-dmcache": [
                    "snapshots",
                    "compression",
                    "reflink",
                    "snapscale",
                ],
                "zfs/hybrid-special-l2arc": [
                    "snapshots",
                    "compression",
                    "reflink",
                    "snapscale",
                ],
                "bcachefs/hybrid-native": [
                    "snapshots",
                    "compression",
                    "reflink",
                    "snapscale",
                ],
            },
        )
        self.assertEqual(
            schema["scenario_configurations"]["hybrid-tier-v2"],
            {
                "btrfs/hybrid-dmcache": [
                    "snapshots",
                    "compression",
                    "reflink",
                    "snapscale",
                ],
                "zfs/hybrid-special-l2arc": [
                    "snapshots",
                    "compression",
                    "reflink",
                    "snapscale",
                ],
                "bcachefs/hybrid-native-3ssd": [
                    "snapshots",
                    "compression",
                    "reflink",
                    "snapscale",
                ],
            },
        )
        self.assertIn("include_device_size", RUN_BENCH.read_text())

    def test_hosted_and_hardware_workflows_use_same_matrix(self):
        def matrix_profile(path):
            workflow = path.read_text()
            matrix = workflow[
                workflow.index("      matrix:\n") : workflow.index("    env:\n")
            ]
            pattern = re.compile(
                r"^\s+- fs: (\S+)\n\s+layout: (\S+)(.*?)"
                r"(?=^\s+- fs:|\Z)",
                re.MULTILINE | re.DOTALL,
            )
            profile = []
            for fs, layout, options in pattern.findall(matrix):
                dev_size = re.search(r"^\s+dev_size: (\S+)", options, re.MULTILINE)
                aging = re.search(r"^\s+aging_iters: (\d+)", options, re.MULTILINE)
                profile.append(
                    (
                        fs,
                        layout,
                        dev_size.group(1) if dev_size else "16G",
                        int(aging.group(1)) if aging else 100,
                    )
                )
            return profile

        hosted = matrix_profile(BENCH_WORKFLOW)
        hardware = matrix_profile(HARDWARE_BENCH_WORKFLOW)
        sas_hdd = matrix_profile(SAS_HDD_BENCH_WORKFLOW)

        self.assertEqual(len(hosted), 28)
        self.assertEqual(hardware, hosted)
        self.assertEqual(sas_hdd, hosted)

    def test_nixos_module_keeps_machine_policy_in_cluster_configuration(self):
        flake = FLAKE.read_text()
        module = NIXOS_MODULE.read_text()
        managed = MANAGED_HARDWARE_RUNNER.read_text()

        self.assertIn("nixosModules.modern-fs-benchmark", flake)
        self.assertIn("config.boot.kernelPackages.bcachefs", module)
        self.assertNotIn("linuxPackages_", module)
        self.assertIn("devices must contain exactly four devices", module)
        self.assertIn("modern-fs-benchmark-run", module)
        self.assertIn('command = "${runBenchmark}/bin/', module)
        self.assertIn("config.boot.zfs.package", module)
        self.assertIn("config.boot.zfs.modulePackage", module)
        self.assertIn('[ "dm_raid" "dm_snapshot" "dm_integrity" ]', module)
        self.assertIn("flock -w 3600 9", managed)
        self.assertIn("zfsSingleDevice", module)
        self.assertIn("34359738368", managed)
        self.assertIn("resolves to a duplicate block device", managed)
        self.assertIn("export BENCH_HARDWARE_RANDOM_SCALING=1", managed)
        self.assertIn("hardware-random-scaling-v2", managed)
        self.assertIn("BENCH_HARDWARE_PROFILE", managed)
        self.assertIn("hardwareProfile", module)
        self.assertIn('/run/wrappers/bin/sudo', module)
        self.assertIn('CapabilityBoundingSet = lib.mkForce [ "~" ]', module)
        self.assertNotIn("BENCH_HARDWARE_RANDOM_SCALING", BENCH_WORKFLOW.read_text())
        self.assertNotIn("boot.supportedFilesystems", module)
        self.assertNotIn("results directory must be inside", module)
        self.assertIn("packages =", flake)
        self.assertIn("apps =", flake)

    def test_real_device_validation_precedes_signature_wipe(self):
        common = (ROOT / "scripts" / "lib" / "common.sh").read_text()

        stale_cleanup = common.index("    remove_stale_benchmark_mappings")
        validation = common.index('[ -b "$dev" ]')
        mount_check = common.index('is mounted — refusing')
        wipe = common.index('wipefs --all --force "$dev"')
        self.assertLess(stale_cleanup, validation)
        self.assertLess(validation, wipe)
        self.assertLess(mount_check, wipe)

    def test_lvm_mapping_cleanup_retries_after_udev_settles(self):
        common = (ROOT / "scripts" / "lib" / "common.sh").read_text()
        layered = (ROOT / "scripts" / "lib" / "layered.sh").read_text()

        self.assertIn('dmsetup remove --retry "${d##*/}"', common)
        self.assertIn('/sys/class/block/$node/holders/$holder', common)
        self.assertLess(
            layered.index("udevadm settle"),
            layered.index('dmsetup remove --retry "${d##*/}"'),
        )

    def test_md_integrity_parity_wraps_each_member_below_md(self):
        layered = (ROOT / "scripts" / "lib" / "layered.sh").read_text()
        schema = json.loads(SCHEMA.read_text())

        for layout in ("md-raid5-int", "md-raid6-int"):
            self.assertIn(f'"xfs/{layout}"', SCHEMA.read_text())
            self.assertIn(f'layout: {layout}', BENCH_WORKFLOW.read_text())
            self.assertIn(f"xfs/{layout}", schema["configurations"])
        self.assertIn("--integrity-bitmap-mode", layered)
        self.assertIn("--integrity-recalculate", layered)
        self.assertIn("--integrity crc32c", layered)
        self.assertIn('INTEGRITY_ACTIVE+=("/dev/mapper/fsbench-int$i")', layered)
        self.assertIn('mdadm "${md_args[@]}" "${INTEGRITY_ACTIVE[@]}"', layered)
        self.assertNotIn("--integrity-no-journal", layered)
        self.assertIn("md-integrity-parity-v1", MANAGED_HARDWARE_RUNNER.read_text())

    def test_dm_integrity_recalculation_accepts_terminal_numeric_position(self):
        layered = ROOT / "scripts" / "lib" / "layered.sh"
        result = subprocess.run(
            [
                "bash",
                "-c",
                f'''
set -euo pipefail
source "{layered}"
INTEGRITY_MAPPINGS=(/dev/mapper/fsbench-int0)
dmsetup() {{ printf '0 2048 integrity 0 2048 2048 B 1 recalculate\n'; }}
wipefs() {{ :; }}
sleep() {{ :; }}
die() {{ printf '%s\n' "$*" >&2; return 1; }}
layered_integrity_wait
''',
            ],
            text=True,
            capture_output=True,
        )

        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
