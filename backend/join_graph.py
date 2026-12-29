"""Builds the table graph from the database's foreign keys and compares BFS, UCS and A*.
Usage:
    python join_graph.py                      (lists the tables and relationships)
    python join_graph.py customers products   (finds the join path between two tables)
"""
import sys
from config import SCHEMA_NAME
from db import get_admin_conn
from join_search import SAFE_COST, add_relationship, astar, bfs, ucs
FK_QUERY = """
SELECT child.relname,
       parent.relname,
       array_agg(ca.attname::text ORDER BY k.ord),
       array_agg(pa.attname::text ORDER BY k.ord)
FROM pg_constraint c
JOIN pg_class child ON child.oid = c.conrelid
JOIN pg_class parent ON parent.oid = c.confrelid
JOIN pg_namespace n ON n.oid = child.relnamespace
CROSS JOIN LATERAL unnest(c.conkey, c.confkey) WITH ORDINALITY AS k(child_att, parent_att, ord)
JOIN pg_attribute ca ON ca.attrelid = c.conrelid AND ca.attnum = k.child_att
JOIN pg_attribute pa ON pa.attrelid = c.confrelid AND pa.attnum = k.parent_att
WHERE c.contype = 'f' AND n.nspname = %s
GROUP BY c.oid, child.relname, parent.relname
ORDER BY child.relname, parent.relname
"""
def load_graph(schema=SCHEMA_NAME):
    conn = get_admin_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = %s AND table_type = 'BASE TABLE'",
                (schema,),
            )
            graph = {row[0]: [] for row in cur.fetchall()}

            cur.execute(FK_QUERY, (schema,))
            for child, parent, child_cols, parent_cols in cur.fetchall():
                if child == parent:
                    continue  # a self-reference does not connect two different tables
                add_relationship(graph, child, parent, child_cols, parent_cols)
    finally:
        conn.close()
    return graph
def describe(graph):
    for table in sorted(graph):
        for edge in graph[table]:
            kind = "many-to-one, safe" if edge.cost == SAFE_COST else "one-to-many, rows can multiply"
            print(f"  {edge.src} -> {edge.dst}: {edge.on_clause()}   cost {edge.cost}  ({kind})")
def main():
    graph = load_graph()
    if len(sys.argv) < 3:
        print(f"{len(graph)} tables. Relationships:")
        describe(graph)
        print("\nTry: python join_graph.py customers products")
        return
    start, goal = sys.argv[1], sys.argv[2]
    for table in (start, goal):
        if table not in graph:
            print(f"Unknown table: {table}. Known tables: {', '.join(sorted(graph))}")
            return
    print(f"Join path from {start} to {goal}")
    for algorithm in (bfs, ucs, astar):
        result = algorithm(graph, start, goal)
        if result is None:
            print(f"  {algorithm.__name__}: no path")
            continue
        route = " -> ".join([start] + [edge.dst for edge in result.path])
        print(f"  {result.algorithm:<4} cost {result.cost}  expanded {result.expanded:>3}  {route}")
if __name__ == "__main__":
    main()