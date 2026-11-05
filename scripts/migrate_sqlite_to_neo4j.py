#!/usr/bin/env python3
"""把旧 SQLite 图谱补入 Neo4j（用于修复历史降级造成的双存储分裂）。

只做增量写入：图谱不存在时新建图元数据；实体 / 关系 / 约束 / 本体快照用 upsert 合并。
旧库里遗留的 pending 作业会标为 failed，避免迁移后永远显示“处理中”。
默认 dry-run，确认计数后再加 ``--apply``。
"""

from __future__ import annotations

import argparse
import sys

from graph_engine.config import Settings
from graph_engine.persistence import SqliteGraphStore
from graph_engine.persistence.neo4j_store import Neo4jGraphStore


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sqlite_path", help="旧 SQLite 文件，例如 data/engine.db")
    parser.add_argument("--apply", action="store_true", help="实际写入 Neo4j（默认仅统计）")
    args = parser.parse_args()

    settings = Settings()
    source = SqliteGraphStore(args.sqlite_path)
    target = Neo4jGraphStore(
        uri=settings.neo4j_uri,
        user=settings.neo4j_user,
        password=settings.neo4j_password,
        database=settings.neo4j_database,
    )
    created = merged = entity_count = relation_count = job_count = 0
    try:
        for meta in source.list_graphs():
            exists = target.get_graph(meta.graph_id) is not None
            entities = source.list_entities(meta.graph_id, include_deprecated=True)
            relations = source.list_relations(meta.graph_id, include_deprecated=True)
            print(
                f"[{'merge' if exists else 'create'}] {meta.graph_id} "
                f"entities={len(entities)} relations={len(relations)} name={meta.name}"
            )
            if not args.apply:
                continue
            if exists:
                merged += 1
            else:
                target.create_graph(meta)
                created += 1
            for record in entities:
                target.upsert_entity(record)
                entity_count += 1
            for record in relations:
                target.upsert_relation(record)
                relation_count += 1

            constraints = source.get_constraints(meta.graph_id)
            if constraints:
                target.put_constraints(meta.graph_id, constraints)
            for ontology in source.list_ontologies(meta.graph_id):
                target.put_ontology(
                    meta.graph_id,
                    ontology_id=ontology["ontologyId"],
                    ontology_version=ontology["ontologyVersion"],
                    product=ontology["graphSchema"],
                )

            for job in source.list_jobs(graph_id=meta.graph_id, limit=10000):
                if target.get_job(job["jobId"]) is not None:
                    continue
                target.create_job(
                    job["jobId"], job["graphId"], job["task"], job.get("payload") or {}
                )
                if job["status"] == "pending":
                    target.update_job(
                        job["jobId"],
                        status="failed",
                        error="迁移前遗留的 pending 任务未执行；请重新提交构图",
                    )
                else:
                    target.update_job(
                        job["jobId"],
                        status=job["status"],
                        result=job.get("result"),
                        error=job.get("error"),
                    )
                job_count += 1
    finally:
        target.close()

    if not args.apply:
        print("dry-run：未写入。确认后加 --apply。")
        return 0
    print(
        f"完成：新建图谱 {created}，合并已有图谱 {merged}，"
        f"实体 {entity_count}，关系 {relation_count}，作业 {job_count}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
