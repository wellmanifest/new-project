#!/usr/bin/env python3
"""Tests for the prune_merged_worktrees tool."""

import subprocess
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.prune_merged_worktrees import prune_merged_worktrees, is_worktree_clean, is_ancestor


def test_prune_merged_worktrees_lifecycle(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()

    subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test User"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)

    f1 = repo / "file.txt"
    f1.write_text("initial")
    subprocess.run(["git", "-C", str(repo), "add", "file.txt"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "initial"], check=True)

    # Add worktree 1: merged
    wt1 = tmp_path / "wt1"
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "-b", "branch1", str(wt1)], check=True, capture_output=True)
    (wt1 / "branch1.txt").write_text("branch1")
    subprocess.run(["git", "-C", str(wt1), "add", "branch1.txt"], check=True)
    subprocess.run(["git", "-C", str(wt1), "commit", "-m", "branch1"], check=True)

    # Merge branch1 into main
    subprocess.run(["git", "-C", str(repo), "merge", "branch1", "-m", "merge branch1"], check=True, capture_output=True)

    # Add worktree 2: unmerged
    wt2 = tmp_path / "wt2"
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "-b", "branch2", str(wt2)], check=True, capture_output=True)
    (wt2 / "branch2.txt").write_text("branch2")
    subprocess.run(["git", "-C", str(wt2), "add", "branch2.txt"], check=True)
    subprocess.run(["git", "-C", str(wt2), "commit", "-m", "branch2"], check=True)

    # Add worktree 3: merged but dirty
    wt3 = tmp_path / "wt3"
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "-b", "branch3", str(wt3)], check=True, capture_output=True)
    # Merge branch3 into main
    subprocess.run(["git", "-C", str(repo), "merge", "branch3", "-m", "merge branch3"], check=True, capture_output=True)
    # make dirty
    (wt3 / "dirty.txt").write_text("dirty")

    # Run dry-run
    res_dry = prune_merged_worktrees(repo, target_branch="main", dry_run=True)
    pruned_paths_dry = [item["path"] for item in res_dry["pruned"]]
    assert str(wt1) in pruned_paths_dry
    assert str(wt2) not in pruned_paths_dry
    assert str(wt3) not in pruned_paths_dry

    # Run actual prune
    res_actual = prune_merged_worktrees(repo, target_branch="main", dry_run=False)
    pruned_paths = [item["path"] for item in res_actual["pruned"]]
    assert str(wt1) in pruned_paths
    assert not wt1.exists()

    # wt2 and wt3 must remain
    assert wt2.exists()
    assert wt3.exists()


# Every mutation below is confined to a new disposable repository. In
# particular, races update synthetic refs rather than any host checkout.
def _git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True,
        capture_output=True, text=True,
    ).stdout.strip()


def _merged_fixture(tmp_path, *, remote_target=False):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    for key, value in {
        "user.name": "Disposable Fixture",
        "user.email": "fixture@example.invalid",
        "commit.gpgsign": "false",
        "core.hooksPath": str(repo / ".no-hooks"),
    }.items():
        _git(repo, "config", key, value)
    (repo / "README").write_text("initial\n")
    _git(repo, "add", "README")
    _git(repo, "commit", "-qm", "initial fixture")
    initial = _git(repo, "rev-parse", "HEAD")
    branch = "ticket/001-disposable"
    wt = tmp_path / "linked"
    _git(repo, "worktree", "add", "-b", branch, str(wt))
    (wt / "delivered.txt").write_text("integrated fixture\n")
    _git(wt, "add", "delivered.txt")
    _git(wt, "commit", "-qm", "integrated fixture")
    _git(repo, "merge", "--ff-only", branch)
    head = _git(repo, "rev-parse", "HEAD")
    if remote_target:
        _git(repo, "update-ref", "refs/remotes/origin/main", head)
    return repo, wt, branch, initial, head


def test_declined_branch_delete_never_forces_or_globally_prunes(tmp_path, monkeypatch):
    from scripts import prune_merged_worktrees as module
    repo, wt, branch, _, head = _merged_fixture(tmp_path)
    original = module.git_cmd
    calls = []

    def decline(cwd, *args, **kwargs):
        calls.append(args)
        if args[:2] == ("branch", "-d") or (args[:1] == ("update-ref",) and "--stdin" in args):
            return subprocess.CompletedProcess(args, 1, "", "synthetic deletion refusal")
        return original(cwd, *args, **kwargs)

    monkeypatch.setattr(module, "git_cmd", decline)
    monkeypatch.setattr(
        module, "_delete_exact_branch",
        lambda *args: subprocess.CompletedProcess(args, 1, "", "synthetic deletion refusal"),
    )
    report = module.prune_merged_worktrees(repo)
    assert not wt.exists()
    assert _git(repo, "rev-parse", "refs/heads/" + branch) == head
    assert not any(args[:2] == ("branch", "-D") for args in calls)
    assert ("worktree", "prune") not in calls
    assert any(item.get("branch") == branch for item in report["skipped"])


def test_branch_advanced_after_removal_is_retained(tmp_path, monkeypatch):
    from scripts import prune_merged_worktrees as module
    repo, wt, branch, _, head = _merged_fixture(tmp_path)
    tree = _git(repo, "rev-parse", head + "^{tree}")
    advanced = _git(repo, "commit-tree", tree, "-p", head, "-m", "unique unmerged fixture")
    original = module.git_cmd

    def advance(cwd, *args, **kwargs):
        result = original(cwd, *args, **kwargs)
        if args[:2] == ("worktree", "remove") and result.returncode == 0:
            _git(repo, "update-ref", "refs/heads/" + branch, advanced, head)
        return result

    monkeypatch.setattr(module, "git_cmd", advance)
    module.prune_merged_worktrees(repo)
    assert not wt.exists()
    assert _git(repo, "rev-parse", "refs/heads/" + branch) == advanced
    assert _git(repo, "rev-parse", "main") == head


def test_target_changed_after_removal_retains_branch(tmp_path, monkeypatch):
    from scripts import prune_merged_worktrees as module
    repo, wt, branch, initial, head = _merged_fixture(tmp_path, remote_target=True)
    original = module.git_cmd

    def change_target(cwd, *args, **kwargs):
        result = original(cwd, *args, **kwargs)
        if args[:2] == ("worktree", "remove") and result.returncode == 0:
            _git(repo, "update-ref", "refs/remotes/origin/main", initial, head)
        return result

    monkeypatch.setattr(module, "git_cmd", change_target)
    module.prune_merged_worktrees(repo)
    assert not wt.exists()
    assert _git(repo, "rev-parse", "refs/heads/" + branch) == head
    assert _git(repo, "rev-parse", "refs/remotes/origin/main") == initial


def test_target_checkout_is_preserved(tmp_path):
    repo, _, _, _, head = _merged_fixture(tmp_path)
    _git(repo, "switch", "-c", "workspace-dev")
    target = tmp_path / "target-main"
    _git(repo, "worktree", "add", str(target), "main")
    prune_merged_worktrees(repo)
    assert target.is_dir()
    assert _git(repo, "rev-parse", "refs/heads/main") == head
    assert _git(target, "branch", "--show-current") == "main"


def test_ignored_data_and_unrelated_missing_registration_are_preserved(tmp_path, monkeypatch):
    from scripts import prune_merged_worktrees as module
    import shutil
    repo, wt, _, _, _ = _merged_fixture(tmp_path)
    _git(repo, "config", "core.excludesFile", str(repo / ".git/info/exclude"))
    (repo / ".git/info/exclude").write_text("ignored-data.txt\n")
    sentinel = wt / "ignored-data.txt"
    sentinel.write_text("unique ignored fixture data\n")
    module.prune_merged_worktrees(repo)
    assert sentinel.read_text() == "unique ignored fixture data\n"
    sentinel.unlink()
    missing = tmp_path / "missing"
    _git(repo, "worktree", "add", "-b", "ticket/002-missing", str(missing))
    shutil.rmtree(missing)
    original = module.git_cmd
    calls = []

    def observe(cwd, *args, **kwargs):
        calls.append(args)
        return original(cwd, *args, **kwargs)

    monkeypatch.setattr(module, "git_cmd", observe)
    module.prune_merged_worktrees(repo)
    assert not wt.exists()
    assert ("worktree", "prune") not in calls
    assert str(missing) in _git(repo, "worktree", "list", "--porcelain")


def test_branch_changed_before_removal_preserves_checkout(tmp_path, monkeypatch):
    from scripts import prune_merged_worktrees as module
    repo, wt, branch, _, head = _merged_fixture(tmp_path)
    tree = _git(repo, "rev-parse", head + "^{tree}")
    advanced = _git(repo, "commit-tree", tree, "-p", head, "-m", "unique before-removal fixture")
    original = module.get_worktrees

    def change_after_inventory(path):
        snapshot = original(path)
        _git(repo, "update-ref", "refs/heads/" + branch, advanced, head)
        return snapshot

    monkeypatch.setattr(module, "get_worktrees", change_after_inventory)
    report = module.prune_merged_worktrees(repo)
    assert wt.is_dir()
    assert _git(repo, "rev-parse", "refs/heads/" + branch) == advanced
    assert not report["pruned"]
    assert any("changed since observation" in item["reason"] for item in report["skipped"])


def test_symbolic_branch_race_never_deletes_another_ref(tmp_path, monkeypatch):
    from scripts import prune_merged_worktrees as module
    repo, wt, branch, _, head = _merged_fixture(tmp_path)
    unrelated = "refs/heads/unrelated"
    _git(repo, "update-ref", unrelated, head)
    original = module.git_cmd

    def replace_with_alias(cwd, *args, **kwargs):
        result = original(cwd, *args, **kwargs)
        if args[:2] == ("worktree", "remove") and result.returncode == 0:
            _git(repo, "symbolic-ref", "refs/heads/" + branch, unrelated)
        return result

    monkeypatch.setattr(module, "git_cmd", replace_with_alias)
    module.prune_merged_worktrees(repo)
    assert _git(repo, "rev-parse", unrelated) == head
    assert _git(repo, "rev-parse", "main") == head
    assert _git(repo, "symbolic-ref", "refs/heads/" + branch) == unrelated


def test_dirty_other_checkout_retains_shared_branch(tmp_path):
    repo, wt, branch, _, head = _merged_fixture(tmp_path)
    other = tmp_path / "other"
    _git(repo, "worktree", "add", "--force", str(other), branch)
    sentinel = other / "private-work.txt"
    sentinel.write_text("retained caller data\n")
    prune_merged_worktrees(repo)
    assert not wt.exists()
    assert sentinel.read_text() == "retained caller data\n"
    assert _git(repo, "rev-parse", "refs/heads/" + branch) == head
    assert _git(other, "rev-parse", "HEAD") == head


def _canonical_merged_fixture(tmp_path, *, ticket="ticket-010", slug="runtime-caches", phase="released"):
    import json
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    for key, value in {
        "user.name": "Disposable Fixture",
        "user.email": "fixture@example.invalid",
        "commit.gpgsign": "false",
        "core.hooksPath": str(repo / ".no-hooks"),
    }.items():
        _git(repo, "config", key, value)
    (repo / ".gitignore").write_text(
        "/.worktrees/\n"
        ".venv/\n"
        ".pytest_cache/\n"
        ".mypy_cache/\n"
        ".ruff_cache/\n"
        ".tox/\n"
        ".planfile/\n"
        "__pycache__/\n"
        "*.pyc\n"
        "*.egg-info/\n"
        ".env\n"
    )
    subactor = repo / ".subactor"
    subactor.mkdir()
    (subactor / ".gitignore").write_text("leases/\nsessions/\nrecovery/\nreceipts/\ncache/\nsnapshots/\n")
    (subactor / "manifest.json").write_text('{"schema":"subactor/v1"}\n')
    _git(repo, "add", ".gitignore", ".subactor/.gitignore", ".subactor/manifest.json")
    _git(repo, "commit", "-qm", "base")

    num = ticket.removeprefix("ticket-")
    branch = f"ticket/{num}-{slug}"
    stem = f"{ticket}--{slug}"
    wt = repo / ".worktrees" / stem
    wt.parent.mkdir(parents=True, exist_ok=True)
    _git(repo, "worktree", "add", "-b", branch, str(wt))
    pkg = wt / "pkg"
    pkg.mkdir()
    (pkg / "mod.py").write_text("VALUE = 1\n")
    _git(wt, "add", "pkg/mod.py")
    _git(wt, "commit", "-qm", "feature")
    _git(repo, "merge", "--no-ff", "-qm", "merge feature", branch)
    head = _git(wt, "rev-parse", "HEAD")

    leases = repo / ".subactor" / "leases"
    leases.mkdir(parents=True, exist_ok=True)
    lease_path = leases / f"{stem}.json"
    if phase is not None:
        lease_path.write_text(json.dumps({
            "schema": "wellmanifest.change-lease/v1",
            "leaseId": f"allocation-{stem}",
            "ticketId": ticket,
            "worktreeId": stem,
            "branchRef": f"refs/heads/{branch}",
            "phase": phase,
            "publicationFrozen": phase in {"publication_frozen", "dispatching", "approved"},
            "headSha": head,
        }))
    return repo, wt, branch, head, lease_path


def _populate_ignored_runtime_caches(wt: Path) -> None:
    (wt / ".venv" / "bin").mkdir(parents=True)
    (wt / ".venv" / "pyvenv.cfg").write_text("home = /usr/bin\n")
    (wt / ".venv" / "bin" / "python").symlink_to(sys.executable)
    (wt / ".pytest_cache" / "v" / "cache").mkdir(parents=True)
    (wt / ".pytest_cache" / "v" / "cache" / "nodeids").write_text("[]\n")
    (wt / ".mypy_cache").mkdir()
    (wt / ".ruff_cache").mkdir()
    (wt / ".planfile").mkdir()
    (wt / ".planfile" / "state.json").write_text("{}\n")
    (wt / ".subactor" / "cache").mkdir(parents=True)
    (wt / ".subactor" / "cache" / "autonomy-board.md").write_text("# Board\n")
    (wt / ".subactor" / "sessions").mkdir(parents=True)
    (wt / "pkg" / "__pycache__").mkdir(parents=True)
    (wt / "pkg" / "__pycache__" / "mod.cpython-313.pyc").write_bytes(b"pyc")
    (wt / "demo.egg-info").mkdir()
    (wt / "demo.egg-info" / "PKG-INFO").write_text("Name: demo\n")
    ro = wt / ".tox" / "readonly"
    ro.mkdir(parents=True)
    (ro / "cached.txt").write_text("cached\n")
    ro.chmod(0o500)


def test_canonical_released_worktree_with_ignored_runtime_caches_prunes_without_force(tmp_path, monkeypatch):
    import json
    from scripts import prune_merged_worktrees as module
    repo, wt, branch, _, _ = _canonical_merged_fixture(tmp_path, phase="released")
    _populate_ignored_runtime_caches(wt)
    assert not is_worktree_clean(wt)

    calls = []
    original = module.git_cmd

    def spy(cwd, *args):
        calls.append(args)
        return original(cwd, *args)

    monkeypatch.setattr(module, "git_cmd", spy)

    # Opt-out preserves ignored runtime caches
    opt_out = module.prune_merged_worktrees(repo, include_ignored_runtime=False)
    assert not opt_out["pruned"]
    assert wt.is_dir()

    # Dry-run reports would_remove without mutating caches
    dry = module.prune_merged_worktrees(repo, dry_run=True)
    assert len(dry["pruned"]) == 1
    assert dry["pruned"][0]["action"] == "would_remove"
    assert dry["pruned"][0]["cleanedIgnoredRuntime"] is True
    assert (wt / ".venv" / "pyvenv.cfg").is_file()

    # CLI execution with --include-ignored-runtime removes caches and prunes without --force
    exit_code = module.main(["--repo", str(repo), "--include-ignored-runtime", "--json"])
    assert exit_code == 0
    assert not wt.exists()
    assert not any("--force" in args or "-f" in args for args in calls if args[:2] == ("worktree", "remove"))
    branch_check = subprocess.run(
        ["git", "-C", str(repo), "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"],
        check=False,
    )
    assert branch_check.returncode != 0


def test_canonical_worktree_preserves_unknown_ignored_files_like_dotenv_and_snapshots(tmp_path):
    repo, wt, branch, head, _ = _canonical_merged_fixture(tmp_path, ticket="ticket-011", slug="dotenv", phase="released")
    _populate_ignored_runtime_caches(wt)
    dotenv = wt / ".env"
    dotenv.write_text("SECRET_TOKEN=keep-me\n")

    report = prune_merged_worktrees(repo)
    assert not report["pruned"]
    assert dotenv.read_text() == "SECRET_TOKEN=keep-me\n"
    assert _git(repo, "rev-parse", f"refs/heads/{branch}") == head

    dotenv.unlink()
    snap = wt / ".subactor" / "snapshots" / "recovery.json"
    snap.parent.mkdir(parents=True)
    snap.write_text('{"snapshot":true}\n')
    report2 = prune_merged_worktrees(repo)
    assert not report2["pruned"]
    assert snap.is_file()

    snap.unlink()
    snap.parent.rmdir()
    report3 = prune_merged_worktrees(repo)
    assert len(report3["pruned"]) == 1
    assert not wt.exists()


def test_canonical_worktree_requires_terminal_unlocked_lease(tmp_path):
    import json
    repo, wt, _, _, lease_path = _canonical_merged_fixture(tmp_path, ticket="ticket-012", slug="lease-gate", phase="claimed")
    _populate_ignored_runtime_caches(wt)

    for non_terminal in ("claimed", "editing", "validating", "publication_frozen"):
        data = json.loads(lease_path.read_text())
        data["phase"] = non_terminal
        data["publicationFrozen"] = non_terminal == "publication_frozen"
        lease_path.write_text(json.dumps(data))
        report = prune_merged_worktrees(repo)
        assert not report["pruned"]
        assert wt.is_dir()

    # Missing lease also refuses ignored-runtime cleanup
    saved = lease_path.read_bytes()
    lease_path.unlink()
    assert not prune_merged_worktrees(repo)["pruned"]
    assert wt.is_dir()

    # Terminal 'merged' lease while unlocked succeeds
    data = json.loads(saved)
    data["phase"] = "merged"
    data["publicationFrozen"] = False
    lease_path.write_text(json.dumps(data))
    if sys.platform != "win32":
        import fcntl
        lock_file = lease_path.with_name(lease_path.name + ".lock")
        with lock_file.open("w") as held:
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
            locked_report = prune_merged_worktrees(repo)
            assert not locked_report["pruned"]
            assert wt.is_dir()

    final_report = prune_merged_worktrees(repo)
    assert len(final_report["pruned"]) == 1
    assert not wt.exists()


def test_canonical_worktree_with_active_process_cwd_or_git_lock_is_preserved(tmp_path):
    repo, wt, _, _, _ = _canonical_merged_fixture(tmp_path, ticket="ticket-013", slug="busy-proc", phase="released")
    _populate_ignored_runtime_caches(wt)

    if sys.platform.startswith("linux") and Path("/proc").is_dir():
        sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], cwd=str(wt))
        try:
            busy_report = prune_merged_worktrees(repo)
            assert not busy_report["pruned"]
            assert any("active process" in item["reason"] for item in busy_report["skipped"])
            assert wt.is_dir()
        finally:
            sleeper.terminate()
            sleeper.wait(timeout=5)

    _git(repo, "worktree", "lock", str(wt))
    locked_report = prune_merged_worktrees(repo)
    assert not locked_report["pruned"]
    assert any("locked" in item["reason"] for item in locked_report["skipped"])
    assert wt.is_dir()

    _git(repo, "worktree", "unlock", str(wt))
    clean_report = prune_merged_worktrees(repo)
    assert len(clean_report["pruned"]) == 1
    assert not wt.exists()


def test_prune_holds_exclusive_lease_lock_and_aborts_on_mid_flight_lease_mutation(tmp_path, monkeypatch):
    import json
    import scripts.prune_merged_worktrees as prune_mod

    repo, wt, _, _, lease_path = _canonical_merged_fixture(
        tmp_path, ticket="ticket-014", slug="fenced-prune", phase="released"
    )
    _populate_ignored_runtime_caches(wt)
    lock_file = lease_path.with_name(lease_path.name + ".lock")

    # Dry-run must remain strictly read-only and never create a .json.lock file.
    dry = prune_merged_worktrees(repo, dry_run=True)
    assert len(dry["pruned"]) == 1
    assert not lock_file.exists()

    # Simulate a mid-flight uncooperative lease reactivation during runtime cleanup;
    # exact-inode/content CAS revalidation must abort BEFORE git worktree remove runs.
    original_remove_entry = prune_mod._remove_anchored_runtime_entry
    remove_git_calls: list[tuple[str, ...]] = []
    original_git_cmd = prune_mod.git_cmd

    def tracking_git_cmd(cwd: Path, *args: str):
        if len(args) >= 2 and args[0] == "worktree" and args[1] == "remove":
            remove_git_calls.append(args)
        return original_git_cmd(cwd, *args)

    mutated_once = False

    def racing_remove_entry(worktree: Path, rel_entry: str) -> None:
        nonlocal mutated_once
        original_remove_entry(worktree, rel_entry)
        if not mutated_once:
            mutated_once = True
            reactivated = json.loads(lease_path.read_text(encoding="utf-8"))
            reactivated["phase"] = "claimed"
            lease_path.write_text(json.dumps(reactivated), encoding="utf-8")

    monkeypatch.setattr(prune_mod, "git_cmd", tracking_git_cmd)
    monkeypatch.setattr(prune_mod, "_remove_anchored_runtime_entry", racing_remove_entry)

    raced_report = prune_merged_worktrees(repo)
    assert not raced_report["pruned"]
    assert not remove_git_calls
    assert wt.is_dir()
    assert any("claimed" in item["reason"] or "changed" in item["reason"] for item in raced_report["skipped"])

    # Restore terminal lease and verify exclusive flock is held DURING git worktree remove.
    settled = json.loads(lease_path.read_text(encoding="utf-8"))
    settled["phase"] = "released"
    lease_path.write_text(json.dumps(settled), encoding="utf-8")
    _populate_ignored_runtime_caches(wt)
    monkeypatch.setattr(prune_mod, "_remove_anchored_runtime_entry", original_remove_entry)

    observed_exclusive_lock = False
    if sys.platform != "win32":
        import fcntl

        def asserting_git_cmd(cwd: Path, *args: str):
            nonlocal observed_exclusive_lock
            if len(args) >= 2 and args[0] == "worktree" and args[1] == "remove":
                with lock_file.open("r") as probe:
                    try:
                        fcntl.flock(probe, fcntl.LOCK_SH | fcntl.LOCK_NB)
                    except BlockingIOError:
                        observed_exclusive_lock = True
            return original_git_cmd(cwd, *args)

        monkeypatch.setattr(prune_mod, "git_cmd", asserting_git_cmd)

    ok_report = prune_merged_worktrees(repo)
    assert len(ok_report["pruned"]) == 1
    assert not wt.exists()
    if sys.platform != "win32":
        assert observed_exclusive_lock is True


def test_self_ignoring_runtime_cache_contents_are_disposable(tmp_path):
    """ruff-style caches carry their own ``*`` ignore file, so Git lists their contents.

    The listed entries sit below an allowlisted root and must not make the
    released, merged checkout look dirty forever.
    """
    repo, wt, branch, _, _ = _canonical_merged_fixture(tmp_path, ticket="ticket-012", slug="self-ignoring")
    cache = wt / ".hypothesis"
    (cache / "examples" / "ab").mkdir(parents=True)
    (cache / ".gitignore").write_text("# Automatically created by a cache tool.\n*\n")
    (cache / "CACHEDIR.TAG").write_text("Signature: 8a477f597d28d172789f06886806bc55\n")
    (cache / "examples" / "ab" / "entry").write_bytes(b"example")
    listed = _git(wt, "status", "--porcelain=v1", "--untracked-files=all", "--ignored=matching")
    assert "!! .hypothesis/.gitignore" in listed

    report = prune_merged_worktrees(repo)
    assert [entry["action"] for entry in report["pruned"]] == ["removed"]
    assert report["pruned"][0]["cleanedIgnoredRuntime"] is True
    assert not wt.exists()
    assert subprocess.run(["git", "-C", str(repo), "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"],
                          check=False).returncode != 0


def test_nested_entries_follow_their_runtime_root(tmp_path):
    from scripts.prune_merged_worktrees import is_safe_ignored_runtime_path
    for rel in (".ruff_cache/.gitignore", ".ruff_cache/0.17.3/", ".planfile/sprints/",
                ".subactor/receipts/work-start/", ".subactor/cache/autonomy-board.md",
                ".pytest_cache/v/cache/nodeids"):
        assert is_safe_ignored_runtime_path(tmp_path, rel), rel
    for rel in (".subactor/snapshots/recovery.json", ".subactor/leases/ticket-1--x.json",
                ".subactor/manifest.json", ".env", "secrets/.ruff_cache/x", ".ruff_cache/../.env",
                "pkg/.planfile/state.json"):
        assert not is_safe_ignored_runtime_path(tmp_path, rel), rel


def _squash_merged_receipt_fixture(tmp_path, *, with_receipt=True, receipt_head=None, receipt_terminal=None):
    """Repo with a squash-merged ticket worktree and an optional terminal receipt."""
    import json
    from scripts import ticket_activity as activity

    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    for key, value in {
        "user.name": "Disposable Fixture",
        "user.email": "fixture@example.invalid",
        "commit.gpgsign": "false",
        "core.hooksPath": str(repo / ".no-hooks"),
    }.items():
        _git(repo, "config", key, value)
    (repo / "README").write_text("initial\n")
    _git(repo, "add", "README")
    _git(repo, "commit", "-qm", "initial fixture")

    branch = "ticket/001-squash"
    wt = repo / ".worktrees" / "ticket-001--squash"
    wt.parent.mkdir(parents=True, exist_ok=True)
    _git(repo, "worktree", "add", "-b", branch, str(wt))
    (wt / "delivered.txt").write_text("squashed fixture\n")
    _git(wt, "add", "delivered.txt")
    _git(wt, "commit", "-qm", "squashed feature")
    head = _git(wt, "rev-parse", "HEAD")

    _git(repo, "merge", "--squash", branch)
    _git(repo, "commit", "-qm", "ticket-001: squashed feature (#1)")
    terminal = _git(repo, "rev-parse", "HEAD")
    assert not is_ancestor(repo, head, terminal)

    if with_receipt:
        (repo / "governance").mkdir()
        (repo / "governance" / "ticket-activity.json").write_text(json.dumps({
            "$schema": "./ticket-activity.schema.json",
            "schema": "new-project.ticket-activity/v1",
            "registry": {
                "location": "git-common-dir",
                "path": "new-project/terminal-receipts.json",
                "missingPolicy": "status-projection",
            },
            "terminalOutcomes": {
                "merged": {
                    "verification": "git-ancestry-or-rewritten-patch-series",
                    "releasesReservation": True,
                },
            },
            "unsupportedOutcomePolicy": "remain-active",
        }))
        registry = repo / ".git" / "new-project" / "terminal-receipts.json"
        registry.parent.mkdir(parents=True, exist_ok=True)
        registry.write_text(json.dumps({
            "schema": "new-project.terminal-receipt-registry/v1",
            "repositoryRef": activity.repository_ref(repo),
            "receipts": [{
                "receiptRef": "receipt:github-pr:example/repo:1",
                "ticket": "ticket-001",
                "outcome": "merged",
                "headSha": receipt_head or head,
                "terminalSha": receipt_terminal or terminal,
                "targetBranch": "main",
                "occurredAt": "2026-12-18T18:00:00Z",
            }],
        }))
    return repo, wt, branch, head, terminal


def test_squash_merged_worktree_with_verified_terminal_receipt_prunes(tmp_path):
    repo, wt, branch, _, _ = _squash_merged_receipt_fixture(tmp_path)

    dry = prune_merged_worktrees(repo, dry_run=True)
    assert [entry["path"] for entry in dry["pruned"]] == [str(wt)]

    report = prune_merged_worktrees(repo)
    assert [entry["action"] for entry in report["pruned"]] == ["removed"]
    assert not wt.exists()
    assert subprocess.run(
        ["git", "-C", str(repo), "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"],
        check=False,
    ).returncode != 0


def test_squash_merged_worktree_without_receipt_is_preserved(tmp_path):
    repo, wt, branch, _, _ = _squash_merged_receipt_fixture(tmp_path, with_receipt=False)
    report = prune_merged_worktrees(repo)
    assert report["pruned"] == []
    assert any(
        item.get("branch") == branch and item["reason"].startswith("not merged into")
        for item in report["skipped"]
    )
    assert wt.exists()


def test_terminal_receipt_for_another_head_does_not_prune_squash_merge(tmp_path):
    repo, wt, _, _, _ = _squash_merged_receipt_fixture(tmp_path, receipt_head="0" * 40)
    report = prune_merged_worktrees(repo)
    assert report["pruned"] == []
    assert wt.exists()


def test_terminal_receipt_outside_target_does_not_prune_squash_merge(tmp_path):
    import json
    repo, wt, _, head, _ = _squash_merged_receipt_fixture(tmp_path, receipt_terminal=None)
    registry = repo / ".git" / "new-project" / "terminal-receipts.json"
    payload = json.loads(registry.read_text())
    payload["receipts"][0]["terminalSha"] = head
    registry.write_text(json.dumps(payload))
    report = prune_merged_worktrees(repo)
    assert report["pruned"] == []
    assert wt.exists()



def _preview_fixture(tmp_path):
    """Real squash, current-owner release and a later edit to the same file."""
    import hashlib
    import json

    from scripts import terminal_lease_release as release

    repo, wt, branch, head, landed = _squash_merged_receipt_fixture(tmp_path)
    (repo / "governance/ticket-allocation.json").write_bytes(
        (Path(__file__).resolve().parents[1] / "governance/ticket-allocation.json").read_bytes()
    )
    lease = repo / ".subactor/leases" / (wt.name + ".json")
    lease.parent.mkdir(parents=True)
    lease.write_text(json.dumps({
        "schema": release.canonical.LEASE_SCHEMA, "leaseId": "allocation-001",
        "repositoryRef": "local/" + hashlib.sha256(str(repo).encode()).hexdigest(),
        "targetBranch": "main", "ticketId": "ticket-001", "workstream": "governance",
        "branchRef": "refs/heads/" + branch, "worktreeId": wt.name,
        "ownerActor": "agent:fixture", "ownerSession": "owner-session", "phase": "claimed",
        "leaseRevision": 1, "fencingToken": 1, "eventSequence": 1,
        "issuedAt": "2026-10-28T00:00:00Z", "heartbeatAt": "2026-10-28T00:00:00Z",
        "expiresAt": "2026-10-28T00:30:00Z", "headSha": _git(wt, "rev-parse", "HEAD^"),
        "pullRequest": None, "validatorRunId": None, "publicationFrozen": False,
        "scopeHash": "1" * 64, "planHash": "2" * 64, "previousReceiptRef": None,
    }))
    registry = repo / ".git/new-project/terminal-receipts.json"
    request = {
        "schema": release.REQUEST_SCHEMA, "requestId": "fixture-release",
        "worktreeId": wt.name, "ownerActor": "agent:fixture", "ownerSession": "owner-session",
        "ownerHandoff": True, "expectedRevision": 1, "expectedFencingToken": 1,
        "expectedLeaseSha256": hashlib.sha256(lease.read_bytes()).hexdigest(),
        "terminalReceiptRef": json.loads(registry.read_bytes())["receipts"][0]["receiptRef"],
    }
    result = release.release_owner(repo, request, apply=True, actor="agent:fixture", session="owner-session")
    assert result["status"] == "released"
    (repo / "delivered.txt").write_text("subsequent change\n")
    _git(repo, "commit", "-qam", "edit after squash")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    return repo, wt, lease, registry, head, landed


def _preview_cli(repo, *args):
    script = Path(__file__).resolve().parents[1] / "scripts/prune_merged_worktrees.py"
    return subprocess.run(
        [sys.executable, "-B", str(script), "--repo", str(repo), "--json", *args],
        cwd=repo, capture_output=True, text=True, check=False,
    )


def test_one_preview_binds_exact_squash_and_retains_all_peers(tmp_path):
    import hashlib
    import json

    repo, wt, lease, registry, head, landed = _preview_fixture(tmp_path)
    peer = wt.parent / "ticket-002--peer"
    _git(repo, "worktree", "add", "-b", "ticket/002-peer", str(peer))
    assert len(prune_merged_worktrees(repo, dry_run=True)["pruned"]) == 2
    # Neither a reader nor Git status may create a missing lock or rewrite an index.
    lease.with_suffix(".json.lock").unlink()

    def before_after():
        return (
            _git(repo, "show-ref"), _git(repo, "worktree", "list", "--porcelain", "-z"),
            {path.relative_to(repo): (path.stat().st_mtime_ns, path.read_bytes())
             for path in repo.rglob("*") if path.is_file()},
        )

    (wt / "delivered.txt").touch()
    before = before_after()
    result = _preview_cli(repo, "--dry-run", "--preview-worktree", wt.name)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["readOnly"] and not report["grantsAuthority"] and report["ownerReviewPossible"]
    assert report["ticket"] == "ticket-001" and report["worktreeId"] == wt.name
    assert report["branchRef"] == "refs/heads/ticket/001-squash"
    assert report["path"] == str(wt) and report["headSha"] == head
    assert report["targetRef"] == "refs/remotes/origin/main"
    assert report["targetSha"] == _git(repo, "rev-parse", "HEAD") != landed
    assert report["leaseSha256"] == hashlib.sha256(lease.read_bytes()).hexdigest()
    assert report["leaseRevision"] == report["fencingToken"] == 3
    assert report["receipt"] == json.loads(registry.read_bytes())["receipts"][0]
    assert report["registrySha256"] == hashlib.sha256(registry.read_bytes()).hexdigest()
    assert peer.name not in result.stdout and "would_remove" not in result.stdout
    assert before == before_after()


def test_preview_never_falls_through_to_fleet(tmp_path, monkeypatch):
    import pytest

    from scripts import prune_merged_worktrees as tool

    def unexpected(*args, **kwargs):
        pytest.fail("fleet operation or selector guessing")

    monkeypatch.setattr(tool, "prune_merged_worktrees", unexpected)
    monkeypatch.setattr(tool, "preview_worktree", unexpected)
    flag = "--preview-worktree"
    name = "ticket-001--example"
    for args in ([flag, name], [flag], [flag, name, flag, name], [flag, ""],
                 [flag, "../" + name], [flag, name + "/"], [flag, "ticket-001"], [flag, name + "\n"],
                 [flag, "ticket-01--example"], [flag, name + "*"], [flag, "ticket-001--A"]):
        with pytest.raises(SystemExit) as exc:
            tool.main(["--repo", str(tmp_path), *([] if args == [flag, name] else ["--dry-run"]), *args])
        assert exc.value.code == 2


def _blocked_preview(repo, wt, **kwargs):
    from scripts import prune_merged_worktrees as tool

    row = tool.preview_worktree(repo, wt.name, **kwargs)
    assert row["readOnly"] and not row["grantsAuthority"] and not row["ownerReviewPossible"], row
    assert row["reason"] and "pruned" not in row
    return row["reason"]


def test_preview_rejects_duplicate_registration_alias_and_unregistered_path(tmp_path, monkeypatch):
    from scripts import prune_merged_worktrees as tool

    repo, wt, *_ = _preview_fixture(tmp_path)
    missing = wt.parent / "ticket-099--missing"
    missing.mkdir()
    peer = tmp_path / wt.name
    _git(repo, "worktree", "add", "-b", "ticket/002-peer", str(peer))
    original = subprocess.run

    def observe(args, **kwargs):
        if "-C" in args:
            assert Path(args[args.index("-C") + 1]) not in (peer, missing)
        return original(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", observe)
    assert "registration" in _blocked_preview(repo, missing)
    assert "registration" in _blocked_preview(repo, wt)
    assert "primary" in _blocked_preview(wt, wt)
    assert "canonical" in tool.preview_worktree(repo, "../" + wt.name)["reason"]
    alias = tmp_path / "alias"
    alias.symlink_to(repo, target_is_directory=True)
    assert "canonical" in _blocked_preview(alias, wt)
    assert not (missing / ".git").exists()


def test_preview_keeps_busy_locked_and_dirty_checkouts(tmp_path):
    import fcntl

    from scripts import prune_merged_worktrees as tool

    repo, wt, lease, *_ = _preview_fixture(tmp_path)
    _git(repo, "worktree", "lock", str(wt))
    assert "locked" in _blocked_preview(repo, wt)
    _git(repo, "worktree", "unlock", str(wt))
    with lease.with_suffix(".json.lock").open("rb") as stream:
        fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert "lock active" in _blocked_preview(repo, wt)
    git_dir = Path(_git(wt, "rev-parse", "--path-format=absolute", "--git-dir"))
    lock = git_dir / "index.lock"
    lock.touch()
    assert "index.lock" in _blocked_preview(repo, wt) and lock.exists()
    lock.unlink()
    with (wt / "README").open("rb") as stream:
        # A separate CLI process can observe the open descriptor of its caller.
        result = _preview_cli(repo, "--dry-run", "--preview-worktree", wt.name)
        assert result.returncode == 1 and "in use by active process" in result.stdout
        assert stream.read() == b"initial\n"
    (repo / ".git/info/exclude").write_text(".env\n.pytest_cache/\n")
    cache = wt / ".pytest_cache"
    cache.mkdir()
    (cache / "state").write_text("keep")
    assert "ignored" in _blocked_preview(repo, wt, include_ignored_runtime=False)
    report = tool.preview_worktree(repo, wt.name)
    assert report["ownerReviewPossible"] and report["ignoredRuntimeCount"] == 1
    for name in (".env", ".untracked"):
        item = wt / name
        item.write_text("owner-only")
        assert "dirty" in _blocked_preview(repo, wt) and item.read_text() == "owner-only"
        item.unlink()
    (wt / "delivered.txt").write_text("local edits\n")
    assert "dirty" in _blocked_preview(repo, wt)
    _git(wt, "update-index", "--assume-unchanged", "delivered.txt")
    assert "conceal" in _blocked_preview(repo, wt)
    assert (cache / "state").read_text() == "keep"
    assert (wt / "delivered.txt").read_text() == "local edits\n"


def test_preview_lease_and_receipt_must_bind_the_same_ticket_and_history(tmp_path):
    import json

    repo, wt, lease, registry, head, landed = _preview_fixture(tmp_path)
    original = lease.read_bytes()
    receipt_data = registry.read_bytes()
    for field, altered in (
        ("worktreeId", "ticket-002--squash"), ("branchRef", "refs/heads/ticket/001-other"),
        ("repositoryRef", "example/elsewhere"), ("ticketId", "ticket-002"), ("targetBranch", "other"),
        ("headSha", landed), ("phase", "claimed"), ("phase", "closed"), ("publicationFrozen", True),
        ("leaseRevision", 0), ("fencingToken", True),
    ):
        lease.write_text(json.dumps({**json.loads(original), field: altered}))
        _blocked_preview(repo, wt)
    lease.write_bytes(original.replace(b"{", b'{"ownerActor":"other",', 1))
    _blocked_preview(repo, wt)
    lease.unlink()
    _blocked_preview(repo, wt)
    lease.write_bytes(original)
    data = json.loads(receipt_data)
    row = data["receipts"][0]
    for receipts in (
        [], [dict(row, ticket="ticket-002")], [dict(row, headSha=landed)],
        [dict(row, terminalSha=head)], [dict(row, targetBranch="other")], [dict(row, outcome="closed")],
        [row, dict(row, receiptRef="receipt:other")],
    ):
        registry.write_text(json.dumps({**data, "receipts": receipts}))
        _blocked_preview(repo, wt)
    registry.unlink()
    _blocked_preview(repo, wt)
    registry.write_bytes(receipt_data)
    assert "target" in _blocked_preview(repo, wt, target_branch="ticket/001-squash")
    _git(repo, "update-ref", "refs/remotes/origin/main", head + "^")
    assert "receipt" in _blocked_preview(repo, wt)


def test_preview_rechecks_evidence_when_ownership_or_refs_change(tmp_path, monkeypatch):
    import json

    from scripts import prune_merged_worktrees as tool

    repo, wt, lease, registry, _, landed = _preview_fixture(tmp_path)
    original = tool._preview_contents
    for change in (
        lambda: lease.write_bytes(lease.read_bytes() + b"\n"),
        lambda: registry.write_bytes(registry.read_bytes() + b"\n"),
        lambda: _git(repo, "update-ref", "refs/remotes/origin/main", landed),
        lambda: (wt / ".new-file").write_text("preserve"),
    ):
        def alter_once(*args, change=change):
            result = original(*args)
            monkeypatch.setattr(tool, "_preview_contents", original)
            change()
            return result

        monkeypatch.setattr(tool, "_preview_contents", alter_once)
        _blocked_preview(repo, wt)
    assert json.loads(lease.read_bytes())["phase"] == "released"
    assert (wt / ".new-file").read_text() == "preserve"


def test_preview_cli_modes_and_visible_peers(tmp_path, monkeypatch, capsys):
    import json
    import runpy

    import pytest

    from scripts import prune_merged_worktrees as tool

    repo, wt, *_ = _preview_fixture(tmp_path)
    peer = wt.parent / "ticket-002--peer"
    _git(repo, "worktree", "add", "-b", "ticket/002-peer", str(peer))
    original = subprocess.run

    def observe(args, **kwargs):
        if "-C" in args:
            assert Path(args[args.index("-C") + 1]) in (repo, wt)
        return original(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", observe)
    args = ["--repo", str(repo), "--dry-run", "--preview-worktree", wt.name]
    assert tool.main(args) == 0
    assert "No action authorized" in capsys.readouterr().out
    script = Path(tool.__file__)
    monkeypatch.syspath_prepend(str(script.parent))
    monkeypatch.setattr(sys, "argv", [str(script), *args, "--json"])
    monkeypatch.setattr(sys, "dont_write_bytecode", False)
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(script), run_name="__main__")
    assert exit_info.value.code == 0
    assert json.loads(capsys.readouterr().out)["ownerReviewPossible"]
    (wt / ".unknown").touch()
    assert tool.main(args) == 1
    assert "Preview blocked" in capsys.readouterr().out
    assert peer.is_dir()


def test_preview_fails_closed_when_inspection_is_incomplete(tmp_path, monkeypatch):
    from scripts import prune_merged_worktrees as tool

    repo, wt, *_ = _preview_fixture(tmp_path)
    unavailable = tmp_path / "processes"
    assert tool._worktree_in_use(wt, proc_root=unavailable, require_inventory=True)
    unavailable.mkdir()
    with monkeypatch.context() as patch:
        original = Path.iterdir

        def denied(path):
            if path == unavailable:
                raise PermissionError
            return original(path)

        patch.setattr(Path, "iterdir", denied)
        assert tool._worktree_in_use(wt, proc_root=unavailable, require_inventory=True)
    with monkeypatch.context() as patch:
        original_is_dir = Path.is_dir
        patch.setattr(Path, "is_dir", lambda p: p != Path("/proc/self/fd") and original_is_dir(p))
        assert "process" in _blocked_preview(repo, wt)
    with monkeypatch.context() as patch:
        patch.setenv("GIT_INDEX_FILE", str(tmp_path / "alternate-index"))
        assert "environment" in _blocked_preview(repo, wt)
    nonrepo = tmp_path / "not-git"
    (nonrepo / ".git").mkdir(parents=True)
    assert "Git observation" in _blocked_preview(nonrepo, wt)
    _git(repo, "update-ref", "refs/remotes/other/main", "HEAD")
    assert "remote" in _blocked_preview(repo, wt, target_branch="refs/remotes/other/main")
    (repo / ".git/shallow").write_text(_git(repo, "rev-parse", "HEAD") + "\n")
    assert "incomplete" in _blocked_preview(repo, wt)


def test_preview_refuses_registration_races_and_other_gitdirs(tmp_path, monkeypatch):
    from scripts import prune_merged_worktrees as tool

    repo, wt, *_ = _preview_fixture(tmp_path)
    original = tool._preview_git
    with monkeypatch.context() as patch:
        def repeated_field(path, *args):
            raw = original(path, *args)
            if args[0] == "worktree":
                return raw.replace("HEAD ", "HEAD 0\0HEAD ", 1)
            return raw

        patch.setattr(tool, "_preview_git", repeated_field)
        assert "ambiguous" in _blocked_preview(repo, wt)
    with monkeypatch.context() as patch:
        def stale_head(path, *args):
            raw = original(path, *args)
            if args[0] == "worktree":
                return raw.replace(_git(wt, "rev-parse", "HEAD"), "a" * 40)
            return raw

        patch.setattr(tool, "_preview_git", stale_head)
        assert "identity" in _blocked_preview(repo, wt)
    peer = wt.parent / "ticket-002--peer"
    _git(repo, "worktree", "add", "-b", "ticket/002-peer", str(peer))
    pointer = wt / ".git"
    pointer.write_bytes((peer / ".git").read_bytes())
    assert "backlink" in _blocked_preview(repo, wt)
    pointer.unlink()
    pointer.symlink_to(peer / ".git")
    assert "noncanonical" in _blocked_preview(repo, wt)


def test_preview_preserves_in_progress_operations_locks_and_linked_policy(tmp_path):
    repo, wt, *_ = _preview_fixture(tmp_path)
    git_dir = Path(_git(wt, "rev-parse", "--path-format=absolute", "--git-dir"))
    for mark in (
        git_dir / "MERGE_HEAD", repo / ".git/packed-refs.lock",
        repo / ".git/refs/heads/ticket/001-squash.lock", repo / ".git/refs/remotes/origin/main.lock",
    ):
        mark.write_text(_git(repo, "rev-parse", "HEAD") + "\n")
        assert "in progress" in _blocked_preview(repo, wt)
        assert mark.exists()
        mark.unlink()
    policy = repo / "governance/ticket-activity.json"
    real = tmp_path / "policy.json"
    policy.rename(real)
    policy.symlink_to(real)
    assert "policy" in _blocked_preview(repo, wt)
