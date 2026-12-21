# Cypher Query Templates (`query_graph`)

Always call `get_graph_schema(project=..., diagnostics="full")` first when querying unfamiliar properties or edge types. Dialect traps (v0.11.x/v0.12.x) are maintained centrally in `references/guardrails-v0.11.md` (`openCypher Dialect Caveats`).
- **Scope filtering (`--scope`)**: add `AND f.file_path STARTS WITH '<scope>'` in `WHERE`.
- **Pagination**: check `has_more` / `next_cursor` (re-run without `cursor` on `stale_cursor`).
- **Methods**: replace `(f:Function)` with `(f)` + `WHERE (f:Function OR f:Method)` for OOP codebases.

## Quick Index (Load Only Matching Section)
- `audit`: §1 (dead/isolated), §2 (fan-in/out), §3 (long/complex/`fan_in`-tiny/params/loops), §4 (`SIMILAR_TO`), §7 (Feature Envy), §8 (untyped exports)
- `arch`: §2 (hotspots), §4 (`HTTP_CALLS`), §7 (God files/`IMPORTS`/`FILE_CHANGES_WITH`/`change_count`), §8 (duplicate `Interface`/`Type`)
- `test-gap`: §2, §3, §5 (routes & test callers) | `security`: §6 (routes & entries) | `trace`: §4 (`HTTP_CALLS`)

## 1. Dead Code & Isolated Nodes

> Exclude `is_exported = true` (public APIs), `is_test = true`, and `lines = 0` (builtin stubs), and cross-check `IMPORTS`, `OVERRIDE`, `IMPLEMENTS`, `DEFINES_METHOD`, `CONFIGURES`, and `Route` handlers in source before flagging dead code. Always split `NOT EXISTS { ... }` into one single edge-type clause per relation (never `[:A|B|C]`; observed CBM Cypher silently drops edge types after `|`).

```cypher
-- 严格入度为 0 的非入口、非导出、非测试函数（死代码候选，需源码核实 FFI/装饰器/动态派发）
MATCH (f)
WHERE (f:Function OR f:Method)
  AND f.is_entry_point = false
  AND f.is_exported = false
  AND f.is_test = false
  AND f.lines > 0
  -- 可选 scope 过滤：AND f.file_path STARTS WITH '<scope>'
  AND NOT EXISTS { (f)<-[:CALLS]-() }
  AND NOT EXISTS { (f)<-[:USAGE]-() }
  AND NOT EXISTS { (f)<-[:CALL_REFERENCE]-() }
RETURN f.name, f.file_path, f.start_line, f.end_line, f.lines
ORDER BY f.lines DESC
LIMIT 50

-- 完全孤立节点（入度为 0 且出度为 0 的非入口、非导出、非测试函数）
MATCH (f)
WHERE (f:Function OR f:Method)
  AND f.is_entry_point = false
  AND f.is_exported = false
  AND f.is_test = false
  AND f.lines > 0
  AND NOT EXISTS { (f)<-[:CALLS]-() }
  AND NOT EXISTS { (f)<-[:USAGE]-() }
  AND NOT EXISTS { (f)<-[:CALL_REFERENCE]-() }
  AND NOT EXISTS { (f)-[:CALLS]->() }
  AND NOT EXISTS { (f)-[:USAGE]->() }
  AND NOT EXISTS { (f)-[:CALL_REFERENCE]->() }
RETURN f.name, f.file_path, f.start_line, f.end_line, f.lines
ORDER BY f.lines DESC
LIMIT 50
```

## 2. Fan-In / Fan-Out Hotspots

> `fan_in` below counts direct non-test `[:CALLS]` edges; switch to `[:CALLS|USAGE]` (or add `[:CALL_REFERENCE]`) when callback references are equally critical, and lower the `>= 20` threshold on small repositories (`< 50` source files, e.g. `>= 5`). Note: `MATCH` supports `|`, whereas `NOT EXISTS` does not.

```cypher
-- 高扇入核心函数/方法（改动影响半径大）
MATCH (f)<-[:CALLS]-(c)
WHERE (f:Function OR f:Method) AND f.is_test = false AND c.is_test = false
WITH f, count(c) AS fan_in
WHERE fan_in >= 20
RETURN f.name, f.file_path, f.start_line, f.end_line, fan_in
ORDER BY fan_in DESC
LIMIT 20

-- 高扇出编排函数/方法（潜在职责过多或过长）
MATCH (f)-[:CALLS]->(g)
WHERE (f:Function OR f:Method) AND f.is_test = false
WITH f, count(g) AS fan_out
WHERE fan_out >= 20
RETURN f.name, f.file_path, f.start_line, f.end_line, fan_out
ORDER BY fan_out DESC
LIMIT 20
```

## 3. Complexity, Bloated, Tiny & Performance Hotspots

> Callback nesting depth is not stored in graph; pair `cognitive >= 25` + `fan_out` with `get_code_snippet`. See `references/guardrails-v0.11.md` for `alloc_in_loop` / `linear_scan_in_loop` integer counters (`> 0`) and `unguarded_recursion` boolean rules.

```cypher
-- 单函数/方法臃肿（含低圈复杂度但行数过长的线性巨函数）、高圈复杂度与认知复杂度候选
MATCH (f)
WHERE (f:Function OR f:Method)
  AND f.is_test = false
  AND (f.complexity >= 20 OR f.cognitive >= 25 OR f.lines >= 80)
RETURN f.name, f.file_path, f.start_line, f.end_line, f.lines, f.complexity, f.cognitive
ORDER BY f.lines DESC, f.cognitive DESC
LIMIT 30

-- 过碎小函数候选（联查 fan_in：0=死代码候选，1=可内联透传包装候选，2=跨模块复用保留/否则视情况内联，>=3=有价值复用抽象）
-- 注：TS/JS 箭头函数与回调常被标为 is_exported=true，默认已移除 f.is_exported = false；如需排除公开导出请手动加上
MATCH (f)
WHERE (f:Function OR f:Method)
  AND f.lines > 0 AND f.lines <= 3
  AND f.is_entry_point = false AND f.is_test = false
OPTIONAL MATCH (c)-[:CALLS|USAGE|CALL_REFERENCE]->(f)
WITH f, count(c) AS fan_in
RETURN f.name, f.file_path, f.start_line, f.lines, fan_in, f.is_exported
ORDER BY fan_in ASC, f.file_path, f.start_line
LIMIT 50

-- 参数过多（>= 5）与深循环 / 循环内分配或线性扫描 / 无保护递归候选
MATCH (f)
WHERE (f:Function OR f:Method)
  AND f.is_test = false
  AND (f.param_count >= 5 OR f.loop_depth >= 2 OR f.alloc_in_loop > 0 OR f.linear_scan_in_loop > 0 OR f.unguarded_recursion = true)
RETURN f.name, f.file_path, f.start_line, f.param_count, f.loop_depth, f.alloc_in_loop, f.linear_scan_in_loop, f.unguarded_recursion
ORDER BY f.param_count DESC, f.loop_depth DESC
LIMIT 30
```

## 4. Similar Functions & Cross-Service HTTP Edges

```cypher
-- 相似函数簇（先调用 get_graph_schema 确认 SIMILAR_TO 或 SEMANTICALLY_RELATED 边）
MATCH (a:Function)-[r:SIMILAR_TO]->(b:Function)
RETURN a.name, a.file_path, a.start_line, b.name, b.file_path, b.start_line, r.jaccard
LIMIT 30

-- 语义关联补充候选（若图谱包含 SEMANTICALLY_RELATED 边）
MATCH (a:Function)-[r:SEMANTICALLY_RELATED]->(b:Function)
WHERE r.score >= 0.8
RETURN a.name, a.file_path, a.start_line, b.name, b.file_path, b.start_line, r.score
ORDER BY r.score DESC
LIMIT 30

-- 跨服务 HTTP 调用边
MATCH (a)-[r:HTTP_CALLS]->(b)
RETURN a.name, a.file_path, b.name, b.file_path, r.url_path, r.via
LIMIT 20
```

## 5. Test-Gap & Route Candidates

```cypher
-- 高复杂度非测试函数候选（配对 trace_path(include_tests=true) 与下方测试边查询筛选无测试覆盖目标）
MATCH (f)
WHERE (f:Function OR f:Method)
  AND f.is_test = false
  AND f.lines > 0
  AND f.complexity >= 10
OPTIONAL MATCH (t)-[:CALLS|USAGE|CALL_REFERENCE]->(f)
WITH f, count(t) AS total_callers
RETURN f.name, f.file_path, f.start_line, f.end_line, f.complexity, total_callers
ORDER BY f.complexity DESC
LIMIT 30

-- 已被测试节点（is_test = true）直接调用的生产函数清单（LIMIT 仅截断输出；中大型仓库请提高 LIMIT 或按候选集过滤后再做差集）
MATCH (t)-[:CALLS|USAGE|CALL_REFERENCE]->(f)
WHERE t.is_test = true AND (f:Function OR f:Method) AND f.is_test = false
RETURN f.name, f.file_path, count(t) AS test_refs
ORDER BY test_refs DESC
LIMIT 200

-- 路由节点与处理器映射概览
MATCH (r:Route)
RETURN r.name, r.method, r.file_path, r.start_line
ORDER BY r.file_path, r.start_line
LIMIT 50
```

## 6. Security Surface: Route-to-Sink & Boundary Candidates

```cypher
-- 枚举入口路由与其直接下游调用目标（用于配合 trace_path 核对鉴权、限流与参数校验覆盖情况）
MATCH (r:Route)-[:CALLS]->(h)
RETURN r.name, r.method, r.file_path, h.name, h.file_path, h.start_line
ORDER BY r.file_path, r.start_line
LIMIT 100

-- 定位入口路由或公开导出处理器（后续由 search_code + trace_path 做敏感 Sink 差集审计）
MATCH (f)
WHERE (f:Function OR f:Method)
  AND f.is_test = false
  AND (f.is_entry_point = true OR f.is_exported = true)
RETURN f.name, f.file_path, f.start_line, f.end_line
ORDER BY f.file_path, f.start_line
LIMIT 100
```

## 7. File-Level Monoliths, Import Coupling & Co-Change

> See `references/guardrails-v0.11.md` (`:Module.lines=0`, `:File-[:IMPORTS]->:Module`, `count(DISTINCT ...)`). Verify exact file LOC via `wc -l` or `scripts/scan_code_shape.py` (Python).

```cypher
-- 单体巨石文件候选（按函数总行数、符号数与总复杂度聚合；小仓库按需调低阈值）
MATCH (f)
WHERE (f:Function OR f:Method) AND f.is_test = false
WITH f.file_path AS file_path, count(f) AS symbol_count, sum(f.lines) AS total_fn_lines, sum(f.complexity) AS total_complexity
WHERE symbol_count >= 10 OR total_fn_lines >= 300
RETURN file_path, symbol_count, total_fn_lines, total_complexity
ORDER BY total_fn_lines DESC, symbol_count DESC
LIMIT 20

-- 单文件出向耦合（Ce：该文件依赖多少独立模块，附变更频次 change_count）
MATCH (f:File)-[:IMPORTS]->(dep:Module)
WITH f, count(DISTINCT dep) AS dep_modules, count(dep) AS import_edges
WHERE dep_modules >= 10
RETURN f.file_path, f.change_count, dep_modules, import_edges
ORDER BY dep_modules DESC, import_edges DESC
LIMIT 20

-- 单文件入向耦合（Ca：多少独立文件依赖该模块，识别高影响核心枢纽）
MATCH (src:File)-[:IMPORTS]->(m:Module)
WITH m, count(DISTINCT src) AS imported_by_files, count(src) AS import_edges
WHERE imported_by_files >= 10
RETURN m.file_path, imported_by_files, import_edges
ORDER BY imported_by_files DESC
LIMIT 20

-- 隐式时间耦合（无直接导入但高频共同修改的文件对，排查隐藏职责泄漏）
MATCH (a:File)-[r:FILE_CHANGES_WITH]->(b:File)
WHERE r.co_changes >= 3
RETURN a.file_path, b.file_path, r.co_changes, r.coupling_score
ORDER BY r.co_changes DESC, r.coupling_score DESC
LIMIT 20

-- 高频变更热点文件（与上方巨石/耦合排行交叉得出重构 ROI Top 列表）
MATCH (f:File)
WHERE f.change_count >= 3
RETURN f.file_path, f.change_count, f.extension
ORDER BY f.change_count DESC
LIMIT 20

-- Feature Envy 候选（因 CBM Cypher 不支持 WHERE 跨节点比较，先取更大 LIMIT 再剔除 src_file == target_file 与未解析 '-'，最后取 Top N）
MATCH (f)-[:CALLS]->(t)
WHERE (f:Function OR f:Method) AND f.is_test = false
WITH f, f.file_path AS src_file, t.file_path AS target_file, count(t) AS calls
WHERE calls >= 5
RETURN f.name, src_file, target_file, calls
ORDER BY calls DESC
LIMIT 200
```

## 8. Type Convergence & Signature Gaps

> Run `get_graph_schema(diagnostics="full")` first: `:Interface` / `:Type` labels and `return_type` / `param_types` properties appear only for languages that declare them (e.g., TS/JS/Python/Go).

```cypher
-- 同名或跨文件重复定义的 Interface / Type（再按 name 用 search_graph 定位各文件比对合并）
MATCH (t)
WHERE (t:Interface OR t:Type) AND t.is_test = false
WITH t.name AS type_name, count(t) AS defs
WHERE defs >= 2
RETURN type_name, defs
ORDER BY defs DESC
LIMIT 20

-- 缺少返回类型的导出函数/方法（契约收敛候选，仅检查 return_type；param_types 需按需另查，结合 search_code 复核裸 dict/any/as any）
MATCH (f)
WHERE (f:Function OR f:Method)
  AND f.is_test = false AND f.is_exported = true
  AND (f.return_type = '' OR f.return_type IS NULL)
RETURN f.name, f.file_path, f.start_line, f.param_count, f.signature
ORDER BY f.file_path, f.start_line
LIMIT 30
```
