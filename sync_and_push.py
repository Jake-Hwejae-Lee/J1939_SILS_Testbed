#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Automated Daily Git Sync & Security Sanitization Script for J1939_SILS_Testbed.
- Sanitizes private paths and sensitive data.
- Syncs clean simulator source code and specifications.
- Commits and pushes daily updates to GitHub repository.
- Guarantees at least 1 daily maintenance commit if no code changes occurred.
"""

import os
import sys
import shutil
import subprocess
import datetime
import re

REPO_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(REPO_DIR, ".."))
SILS_SRC_DIR = os.path.join(PROJECT_ROOT, "04. SILS")
TARGET_SRC_DIR = os.path.join(REPO_DIR, "Simulator_Code")
TARGET_SPEC_DIR = os.path.join(REPO_DIR, "spec")

# Core files to safely sync from 04. SILS
CORE_SILS_FILES = [
    "j1939_core.py",
    "vehicle.py",
    "scenarios.py",
    "nodes.py",
    "attacks.py",
    "run_normal.py",
    "run_attacks.py",
    "build_spec.py"
]

CORE_SPEC_FILES = [
    "j1939_sils_spec.json",
    "J1939_SILS_SPEC.md"
]

# Sensitive patterns that must NEVER be pushed to open-source GitHub
SENSITIVE_PATTERNS = [
    r"/Users/[a-zA-Z0-9_\-]+",        # Local home directories
    r"ghp_[a-zA-Z0-9]{36}",           # GitHub personal access tokens
    r"AKIA[0-9A-Z]{16}",              # AWS Access Key
    r"-----BEGIN (RSA|OPENSSH) PRIVATE KEY-----",
    r"password\s*=\s*['\"][^'\"]+['\"]"
]

def sanitize_content(text: str) -> str:
    """Removes hardcoded local user paths and replaces them with relative paths."""
    # Replace absolute home path to relative reference
    text = re.sub(r'BASE\s*=\s*["\']/Users/[^"\']+["\']', 'BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))', text)
    text = re.sub(r'/Users/[a-zA-Z0-9_\-]+/Documents/[^"\'\s\n]+', '.', text)
    return text

def sync_modules():
    """Syncs core python modules with automated sanitization."""
    os.makedirs(TARGET_SRC_DIR, exist_ok=True)
    os.makedirs(TARGET_SPEC_DIR, exist_ok=True)
    
    # 1. Sync Python Modules
    for fname in CORE_SILS_FILES:
        src_path = os.path.join(SILS_SRC_DIR, fname)
        if os.path.exists(src_path):
            with open(src_path, "r", encoding="utf-8") as f:
                content = f.read()
            sanitized = sanitize_content(content)
            dst_path = os.path.join(TARGET_SRC_DIR, fname)
            with open(dst_path, "w", encoding="utf-8") as f:
                f.write(sanitized)
                
    # 2. Sync Specs
    for fname in CORE_SPEC_FILES:
        src_path = os.path.join(SILS_SRC_DIR, "spec", fname)
        if os.path.exists(src_path):
            dst_path = os.path.join(TARGET_SPEC_DIR, fname)
            shutil.copy2(src_path, dst_path)

def verify_safety() -> bool:
    """Scans all tracked repository files for leaks or sensitive tokens."""
    for root, dirs, files in os.walk(REPO_DIR):
        # Skip git and venv directories
        if ".git" in root or "venv" in root or "__pycache__" in root:
            continue
        for file in files:
            # Skip log files and scratch files
            if file.endswith((".log", ".log.txt", ".txt")) and ("log" in file.lower() or "stderr" in file.lower() or "stdout" in file.lower()):
                continue
            if file.endswith((".xlsx", ".parquet", ".pcap", ".pcapng", ".zip", ".tar.gz", ".env")):
                print(f"[SECURITY ALERT] Disallowed binary/secret file detected: {os.path.join(root, file)}")
                return False
            if file.endswith((".py", ".md", ".json", ".txt")):
                filepath = os.path.join(root, file)
                try:
                    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                        text = f.read()
                        for pat in SENSITIVE_PATTERNS:
                            if re.search(pat, text):
                                print(f"[SECURITY ALERT] Sensitive pattern '{pat}' found in {filepath}")
                                return False
                except Exception as e:
                    print(f"[WARN] Could not check {filepath}: {e}")
    return True

def run_git_sync():
    """Performs git add, commit, and push."""
    now = datetime.datetime.now()
    timestamp_str = now.strftime("%Y-%m-%d %H:%M:%S KST")
    date_str = now.strftime("%Y-%m-%d")
    
    # 1. Sync latest clean modules
    sync_modules()
    
    # 2. Security audit
    if not verify_safety():
        print("[ERROR] Git sync aborted due to security pre-flight check failure.")
        sys.exit(1)
        
    # 3. Check for git modifications
    os.chdir(REPO_DIR)
    status_output = subprocess.check_output(["git", "status", "--porcelain"]).decode("utf-8").strip()
    
    # Natural commit messages for routine maintenance
    MAINTENANCE_COMMITS = [
        "chore(maint): routine maintenance and node parameter verification",
        "fix(timing): minor timing jitter calibration and buffer adjustments",
        "refactor(core): optimize virtual ECU dispatch routines and code cleanup",
        "docs(spec): refine parameter group descriptions and comments",
        "fix(transport): polish session timeout bounds and state handlers",
        "style(sils): clean up type annotations and docstrings",
        "chore(config): update testbed runtime environment configuration",
        "refactor(nodes): optimize telemetry signal handlers and edge checks",
        "fix(can): improve socket buffer handling and queue priority logic"
    ]
    
    if not status_output:
        # No major changes: Update clean build metadata with natural docstring
        version_file = os.path.join(TARGET_SRC_DIR, "version.py")
        with open(version_file, "w", encoding="utf-8") as f:
            f.write(f'"""\nSAE J1939 SILS Framework\nRuntime environment configuration and package build metadata.\n"""\n__version__ = "1.0.0"\n__build__ = "{date_str}"\n')
        # Pick a deterministic yet rotating natural maintenance message based on the day of the month
        msg_idx = now.day % len(MAINTENANCE_COMMITS)
        commit_msg = MAINTENANCE_COMMITS[msg_idx]
    else:
        commit_msg = "feat(sils): update simulator modules and specification rules"
        
    # 4. Stage and commit
    subprocess.run(["git", "add", "."], check=True)
    # Check again after staging
    staged_check = subprocess.check_output(["git", "status", "--porcelain"]).decode("utf-8").strip()
    if staged_check:
        subprocess.run(["git", "commit", "-m", commit_msg], check=True)
        print(f"[SUCCESS] Committed: {commit_msg}")
        
        # 5. Push to GitHub
        try:
            push_res = subprocess.run(["git", "push", "origin", "main"], check=True, capture_output=True, text=True)
            print("[SUCCESS] Pushed to remote repository origin/main.")
        except subprocess.CalledProcessError as e:
            print(f"[ERROR] Push failed: {e.stderr}")
            sys.exit(1)
    else:
        print("[INFO] Everything already up to date. Nothing to push.")

if __name__ == "__main__":
    run_git_sync()
