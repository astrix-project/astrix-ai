"""
Astrix AI - Atomic Snapshot & Time-Travel Revert Manager

Enables deterministic, zero-risk AI code mutations.
Takes micro-snapshots of files before any AST fix or AI synthesis,
allowing instantaneous atomic rollbacks with `astrix undo`.
"""

import os
import json
import time
import hashlib
from dataclasses import dataclass, asdict
from typing import List, Optional, Tuple


@dataclass
class SnapshotRecord:
    snapshot_id: str
    timestamp: float
    file_path: str
    relative_path: str
    original_hash: str
    original_content: str
    description: str


class AstrixSnapshotManager:
    """
    Manages atomic snapshots stored in .astrix/snapshots/
    """

    def __init__(self, workspace_root: Optional[str] = None):
        self.workspace_root = os.path.abspath(workspace_root or os.getcwd())
        self.snapshots_dir = os.path.join(self.workspace_root, ".astrix", "snapshots")
        self.index_file = os.path.join(self.snapshots_dir, "index.json")
        self._ensure_storage()

    def _ensure_storage(self):
        os.makedirs(self.snapshots_dir, exist_ok=True)
        # Protect .astrix snapshots and index from accidental git commits (protects secrets)
        astrix_root = os.path.dirname(self.snapshots_dir)
        gitignore_path = os.path.join(astrix_root, ".gitignore")
        if not os.path.exists(gitignore_path):
            try:
                with open(gitignore_path, "w", encoding="utf-8") as gf:
                    gf.write("*\n")
            except Exception:
                pass
        if not os.path.exists(self.index_file):
            with open(self.index_file, "w", encoding="utf-8") as f:
                json.dump([], f)

    def _load_index(self) -> List[dict]:
        try:
            with open(self.index_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []

    def _save_index(self, records: List[dict]):
        with open(self.index_file, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2)

    def take_snapshot(self, file_path: str, description: str = "Automated AI Mutation") -> str:
        """
        Takes a snapshot of target file before modifying it.
        Returns unique snapshot_id.
        """
        abs_path = os.path.abspath(file_path)
        real_workspace = os.path.realpath(self.workspace_root)
        real_target = os.path.realpath(abs_path)
        if not real_target.startswith(real_workspace + os.sep) and real_target != real_workspace:
            raise PermissionError(f"Security Violation: Target file [{file_path}] is outside workspace root [{self.workspace_root}].")

        if not os.path.exists(abs_path):
            raise FileNotFoundError(f"Target file does not exist: {file_path}")

        with open(abs_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()

        content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()[:12]
        timestamp = time.time()
        snapshot_id = f"snap_{int(timestamp)}_{content_hash[:6]}"
        rel_path = os.path.relpath(abs_path, self.workspace_root)

        record = SnapshotRecord(
            snapshot_id=snapshot_id,
            timestamp=timestamp,
            file_path=abs_path,
            relative_path=rel_path,
            original_hash=content_hash,
            original_content=content,
            description=description
        )

        index = self._load_index()
        index.append(asdict(record))
        self._save_index(index)
        return snapshot_id

    def revert_last_snapshot(self) -> Tuple[bool, str]:
        """
        Reverts the most recent snapshot.
        Returns (success: bool, message: str).
        """
        index = self._load_index()
        if not index:
            return False, "No snapshots found to revert."

        last_record = index.pop()
        target_file = last_record["file_path"]
        content = last_record["original_content"]

        # Security check: verify that target_file strictly resides within workspace_root
        real_workspace = os.path.realpath(self.workspace_root)
        real_target = os.path.realpath(target_file)
        if not real_target.startswith(real_workspace + os.sep) and real_target != real_workspace:
            return False, f"Security Violation: Target file [{target_file}] is outside workspace root [{self.workspace_root}]."

        try:
            os.makedirs(os.path.dirname(target_file), exist_ok=True)
            with open(target_file, "w", encoding="utf-8") as f:
                f.write(content)
            self._save_index(index)
            return True, (
                f"Successfully reverted [{last_record['relative_path']}] "
                f"to snapshot {last_record['snapshot_id']} ({last_record['description']})"
            )
        except Exception as e:
            return False, f"Failed to restore file {target_file}: {str(e)}"

    def list_snapshots(self) -> List[dict]:
        """
        Lists all available snapshots in reverse chronological order.
        """
        records = self._load_index()
        return list(reversed(records))

    def clear_snapshots(self):
        """
        Clears all snapshot history.
        """
        self._save_index([])
