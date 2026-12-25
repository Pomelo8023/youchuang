# -*- coding: utf-8 -*-
"""
柚创 .working_dir 磁盘清理脚本
- 删除超过 N 天（默认 30 天）的任务目录及其产物（final_video、artifacts、uploads 等）
- 清理 logs 目录下超过 N 天的旧日志
- 打印本次释放的空间

用法：
    python scripts/cleanup_working_dir.py            # 默认 30 天
    python scripts/cleanup_working_dir.py --days 7   # 只留 7 天内
    python scripts/cleanup_working_dir.py --dry-run  # 只预览不删除

建议配合宝塔"计划任务"每周运行一次，例如：
    cd /path/to/youchuang && /www/server/pyporject_evn/xxx/bin/python scripts/cleanup_working_dir.py --days 30
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
log = logging.getLogger("cleanup")

# 项目根目录（脚本位于 <root>/scripts/ 下）
ROOT = Path(__file__).resolve().parent.parent
WORKING_DIR = ROOT / ".working_dir"
LOGS_DIR = ROOT / "logs"


def _dir_size(path: Path) -> int:
    total = 0
    for p in path.rglob("*"):
        if p.is_file():
            try:
                total += p.stat().st_size
            except OSError:
                pass
    return total


def cleanup_working_dir(days: int, dry_run: bool) -> int:
    if not WORKING_DIR.exists():
        log.info(".working_dir 不存在，跳过")
        return 0
    cutoff = time.time() - days * 86400
    freed = 0
    removed = 0
    for entry in sorted(WORKING_DIR.iterdir()):
        if not entry.is_dir():
            continue
        try:
            mtime = entry.stat().st_mtime
        except OSError:
            continue
        if mtime >= cutoff:
            continue
        size = _dir_size(entry)
        if dry_run:
            log.info("[预览] 将删除 %s（%s，%d 天前）", entry.name, _fmt(size), int((time.time() - mtime) / 86400))
        else:
            try:
                for p in sorted(entry.rglob("*"), reverse=True):
                    if p.is_file():
                        p.unlink()
                    elif p.is_dir():
                        p.rmdir()
                entry.rmdir()
                log.info("已删除 %s（%s）", entry.name, _fmt(size))
            except OSError as e:
                log.warning("删除 %s 失败: %s", entry.name, e)
                continue
        freed += size
        removed += 1
    log.info("共处理 %d 个任务目录，释放 %s", removed, _fmt(freed))
    return removed


def cleanup_logs(days: int, dry_run: bool) -> int:
    if not LOGS_DIR.exists():
        return 0
    cutoff = time.time() - days * 86400
    freed = 0
    removed = 0
    for f in LOGS_DIR.iterdir():
        if not f.is_file():
            continue
        try:
            if f.stat().st_mtime < cutoff:
                size = f.stat().st_size
                if dry_run:
                    log.info("[预览] 将删除日志 %s", f.name)
                else:
                    f.unlink()
                    log.info("已删除日志 %s", f.name)
                freed += size
                removed += 1
        except OSError:
            continue
    if removed:
        log.info("日志清理 %d 个，释放 %s", removed, _fmt(freed))
    return removed


def _fmt(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / 1024 / 1024:.1f} MB"


def main() -> None:
    parser = argparse.ArgumentParser(description="柚创 .working_dir 与日志清理")
    parser.add_argument("--days", type=int, default=30, help="保留最近 N 天的文件（默认 30 天）")
    parser.add_argument("--dry-run", action="store_true", help="只预览不删除")
    args = parser.parse_args()

    if args.days <= 0:
        log.error("--days 必须大于 0")
        sys.exit(1)

    mode = "（预览模式）" if args.dry_run else ""
    log.info("清理任务目录：保留 %d 天 %s", args.days, mode)
    cleanup_working_dir(args.days, args.dry_run)
    cleanup_logs(args.days, args.dry_run)
    log.info("完成")


if __name__ == "__main__":
    main()
